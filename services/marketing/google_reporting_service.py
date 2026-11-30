"""Serve durable reports while refreshes run independently in the background."""
import asyncio
import json
import logging
from datetime import date, datetime, timezone

from models.marketing.google_reporting_model import GoogleMarketingReport, GoogleReportSection
from services.marketing import google_reporting_repository as repository
from services.marketing.google_reporting_accounts import reporting_brands
from services.marketing.google_reporting_config import SOURCES, cache_minutes, validate_window
from services.marketing.google_reporting_fetch import fetch_sections

logger = logging.getLogger(__name__)
_tasks: dict[str, asyncio.Task] = {}


def age_minutes(value) -> float:
    return (datetime.now(timezone.utc) - value).total_seconds() / 60 if value else float("inf")


def refresh_due(window: dict, minimum_age: int) -> bool:
    attempt, finished = window["last_attempt_at"], window["last_finished_at"]
    incomplete = attempt and (not finished or attempt > finished)
    return age_minutes(attempt) >= (3 if incomplete else minimum_age)


def saved_report(window: dict, snapshots: dict, refreshing=False, message=None) -> GoogleMarketingReport:
    sections = {}
    for source in SOURCES:
        row = snapshots.get(source)
        if not row:
            sections[source] = GoogleReportSection(status="pending", message="No saved report yet. A refresh will populate this source.")
            continue
        payload = row["payload"]
        if isinstance(payload, str):
            payload = json.loads(payload)
        section = GoogleReportSection.model_validate(payload) if payload else GoogleReportSection(status="error")
        section.fetched_at = row["last_success_at"]
        section.last_attempt_at = window["last_attempt_at"] or row["last_attempt_at"]
        section.last_error = row["last_error"] or window["last_error"]
        section.is_stale = bool(payload and (section.last_error or age_minutes(row["last_success_at"]) >= cache_minutes()))
        if not payload:
            section.message = section.last_error or "No successful report has been saved for this source."
        sections[source] = section
    fetched = [s.fetched_at for s in sections.values() if s.fetched_at]
    return GoogleMarketingReport(
        brand=next(b for b in reporting_brands() if b.code == window["brand"]),
        date_from=window["date_from"], date_to=window["date_to"], fetched_at=max(fetched) if fetched else None,
        last_attempt_at=window["last_attempt_at"], refreshing=bool(refreshing), refresh_message=message, **sections,
    )


async def refresh_window(window: dict, trigger="on_demand", minimum_age=None) -> None:
    async with repository.refresh_lock(window["cache_key"]) as conn:
        if conn is None:
            return  # Another worker owns this window; it will write the shared snapshot.
        current = dict(await conn.fetchrow("SELECT * FROM google_report_windows WHERE id=$1", window["id"]))
        threshold = minimum_age if minimum_age is not None else cache_minutes()
        if not refresh_due(current, threshold):
            return
        current, run_id = await repository.start_run(conn, current["id"], trigger)
        try:
            sections = await fetch_sections(current["brand"], current["date_from"], current["date_to"])
            await repository.finish_run(conn, current["id"], run_id, sections)
        except asyncio.CancelledError:
            await repository.interrupt_run(conn, current["id"], run_id, "Refresh interrupted by backend shutdown.")
            raise
        except Exception as exc:
            logger.error("Google report refresh failed", extra={"error_type": type(exc).__name__})
            await repository.interrupt_run(conn, current["id"], run_id, "Refresh could not be completed. Last saved data was retained.")


def _finished(key: str, task: asyncio.Task) -> None:
    _tasks.pop(key, None)
    if not task.cancelled() and task.exception() is not None:
        logger.error("Google background refresh failed", extra={"error_type": type(task.exception()).__name__})


def queue_refresh(window: dict, trigger="on_demand", minimum_age=None) -> None:
    key = window["cache_key"]
    if key in _tasks:
        return
    if len(_tasks) >= 8:
        raise RuntimeError("Google report refresh queue is busy. Try again shortly.")
    task = asyncio.create_task(refresh_window(window, trigger, minimum_age), name="google-report-refresh")
    _tasks[key] = task
    task.add_done_callback(lambda done: _finished(key, done))


async def get_google_report(brand: str, start: date, end: date, manual=False) -> GoogleMarketingReport:
    validate_window(brand, start, end)
    window = await repository.ensure_window(brand, start, end)
    snapshots = await repository.load_snapshots(window["id"])
    incomplete = window["last_attempt_at"] and (not window["last_finished_at"] or window["last_attempt_at"] > window["last_finished_at"])
    running = bool(incomplete and age_minutes(window["last_attempt_at"]) < 3) or window["cache_key"] in _tasks
    threshold = 1 if manual else cache_minutes()
    message = None
    if not running and refresh_due(window, threshold):
        queue_refresh(window, "manual" if manual else "on_demand", threshold)
        running = True
    elif manual and not running:
        message = "A refresh was attempted less than a minute ago. Try again shortly."
    return saved_report(window, snapshots, running, message)


async def stop_refresh_tasks() -> None:
    tasks = list(_tasks.values())
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
