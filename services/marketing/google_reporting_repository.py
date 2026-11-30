"""PostgreSQL report persistence; a failed attempt never replaces a successful payload."""
import hashlib
import json
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from uuid import uuid4

from postgresql_db.database import get_pool
from services.shared.core.cache_service import CACHE_CHANNEL
from services.marketing.google_reporting_config import SOURCES, window_key


def lock_key(key: str) -> int:
    return int.from_bytes(hashlib.sha256(("google-report:" + key).encode()).digest()[:8], "big", signed=True)


async def ensure_windows(targets, requested=True) -> list[dict]:
    records = {}
    for brand, start, end in targets:
        key = window_key(brand, start, end)
        records[key] = {"id": str(uuid4()), "cache_key": key, "brand": brand,
                        "date_from": start.isoformat(), "date_to": end.isoformat()}
    if not records:
        return []
    pool = get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch(
            "INSERT INTO google_report_windows (id,cache_key,brand,date_from,date_to,last_requested_at) "
            "SELECT r.id,r.cache_key,r.brand,r.date_from,r.date_to,CASE WHEN $2 THEN now() ELSE NULL END "
            "FROM jsonb_to_recordset($1::jsonb) AS r(id uuid,cache_key text,brand text,date_from date,date_to date) "
            "ON CONFLICT (cache_key) DO UPDATE SET last_requested_at=CASE WHEN $2 THEN now() "
            "ELSE google_report_windows.last_requested_at END RETURNING *", json.dumps(list(records.values())), requested,
        )
    return [dict(row) for row in rows]


async def ensure_window(brand, start, end, requested=True) -> dict:
    return (await ensure_windows([(brand, start, end)], requested))[0]


async def load_snapshots(window_id, conn=None) -> dict:
    if conn is None:
        pool = get_pool()
        async with pool.acquire() as connection:
            return await load_snapshots(window_id, connection)
    rows = await conn.fetch("SELECT * FROM google_report_snapshots WHERE window_id=$1", window_id)
    return {r["source"]: dict(r) for r in rows}


@asynccontextmanager
async def refresh_lock(key: str):
    pool = get_pool()
    async with pool.acquire() as conn:
        acquired = await conn.fetchval("SELECT pg_try_advisory_lock($1)", lock_key(key))
        try:
            yield conn if acquired else None
        finally:
            if acquired:
                await conn.execute("SELECT pg_advisory_unlock($1)", lock_key(key))


async def start_run(conn, window_id, trigger) -> tuple[dict, object]:
    run_id = uuid4()
    async with conn.transaction():
        # Holding the window lock proves any leftover running attempt lost its worker.
        await conn.execute("UPDATE google_report_sync_runs SET status='interrupted',finished_at=clock_timestamp(), "
                           "error='Worker stopped before the refresh completed.' WHERE window_id=$1 AND status='running'", window_id)
        window = await conn.fetchrow("UPDATE google_report_windows SET last_attempt_at=clock_timestamp(),last_error=NULL "
                                     "WHERE id=$1 RETURNING *", window_id)
        await conn.execute("INSERT INTO google_report_sync_runs (id,window_id,trigger,status,started_at) VALUES ($1,$2,$3,'running',$4)",
                           run_id, window_id, trigger, window["last_attempt_at"])
    return dict(window), run_id


async def finish_run(conn, window_id, run_id, sections) -> None:
    now = datetime.now(timezone.utc)
    payloads, summary = [], {}
    for source in SOURCES:
        section = sections[source]
        success = section.status != "error"
        payloads.append({"source": source, "payload": section.model_dump(mode="json") if success else None,
                         "success_at": now.isoformat() if success else None, "attempt_at": now.isoformat(),
                         "error": section.message if not success else None})
        summary[source] = {"status": section.status, "rows": len(section.rows), "error": section.message if not success else None}
    errors = sum(s.status == "error" for s in sections.values())
    successes = sum(s.status in ("ok", "empty") for s in sections.values())
    status = "succeeded" if errors == 0 else "partial" if successes else "failed"
    async with conn.transaction():
        await conn.execute(
            "INSERT INTO google_report_snapshots (window_id,source,payload,last_success_at,last_attempt_at,last_error) "
            "SELECT $1,r.source,r.payload,r.success_at,r.attempt_at,r.error FROM jsonb_to_recordset($2::jsonb) "
            "AS r(source text,payload jsonb,success_at timestamptz,attempt_at timestamptz,error text) "
            "ON CONFLICT (window_id,source) DO UPDATE SET "
            "payload=COALESCE(EXCLUDED.payload,google_report_snapshots.payload), "
            "last_success_at=COALESCE(EXCLUDED.last_success_at,google_report_snapshots.last_success_at), "
            "last_attempt_at=EXCLUDED.last_attempt_at,last_error=EXCLUDED.last_error", window_id, json.dumps(payloads),
        )
        await conn.execute("UPDATE google_report_windows SET last_finished_at=$2,last_success_at=CASE WHEN $3 "
                           "THEN $2 ELSE last_success_at END,last_error=NULL WHERE id=$1", window_id, now, errors == 0)
        await conn.execute("UPDATE google_report_sync_runs SET status=$2,finished_at=$3,source_results=$4::jsonb WHERE id=$1",
                           run_id, status, now, json.dumps(summary))
        await conn.execute("SELECT pg_notify($1,$2)", CACHE_CHANNEL, json.dumps({"scope": "google_reports", "key": str(window_id)}))


async def interrupt_run(conn, window_id, run_id, message) -> None:
    async with conn.transaction():
        await conn.execute("UPDATE google_report_sync_runs SET status='interrupted',finished_at=clock_timestamp(),error=$2 WHERE id=$1", run_id, message)
        await conn.execute("UPDATE google_report_windows SET last_finished_at=clock_timestamp(),last_error=$2 WHERE id=$1", window_id, message)


async def recent_windows() -> list[dict]:
    pool = get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT brand,date_from,date_to FROM google_report_windows "
                                "WHERE last_requested_at > now()-interval '30 days' ORDER BY last_requested_at DESC LIMIT 32")
    return [dict(r) for r in rows]


async def history(key: str, limit: int) -> list[dict]:
    pool = get_pool()
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT r.id,r.trigger,r.status,r.started_at,r.finished_at,r.source_results,r.error "
                                "FROM google_report_sync_runs r JOIN google_report_windows w ON w.id=r.window_id "
                                "WHERE w.cache_key=$1 ORDER BY r.started_at DESC LIMIT $2", key, limit)
    result = []
    for row in rows:
        item = dict(row)
        if isinstance(item["source_results"], str):
            item["source_results"] = json.loads(item["source_results"])
        result.append(item)
    return result
