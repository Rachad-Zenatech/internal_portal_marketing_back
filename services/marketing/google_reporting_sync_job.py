"""Daily persistent Google refreshes, with PostgreSQL locks shared by all workers."""
import asyncio
import logging
import os
from contextlib import asynccontextmanager

from services.marketing import google_reporting_repository as repository
from services.marketing.google_reporting_accounts import ACCOUNTS
from services.marketing.google_reporting_config import default_dates, sync_minutes, validate_window, window_key
from services.marketing.google_reporting_service import refresh_window, stop_refresh_tasks

logger = logging.getLogger(__name__)


def sync_enabled() -> bool:
    return os.getenv("GOOGLE_REPORTS_SYNC_ENABLED", "false").strip().lower() in {"true", "1", "yes"}


def selected_brands() -> list[str]:
    configured = os.getenv("GOOGLE_REPORTS_SYNC_BRANDS", "").strip()
    brands = list(dict.fromkeys(x.strip() for x in configured.split(",") if x.strip())) if configured else list(ACCOUNTS)
    if any(brand not in ACCOUNTS for brand in brands):
        raise ValueError("GOOGLE_REPORTS_SYNC_BRANDS contains an unknown brand")
    return brands


async def sync_due_reports() -> None:
    start, end = default_dates()
    brands = selected_brands()
    targets = [(brand, start, end) for brand in brands]
    targets.extend((r["brand"], r["date_from"], r["date_to"]) for r in await repository.recent_windows() if r["brand"] in brands)
    unique = {}
    for brand, first, last in targets:
        try:
            validate_window(brand, first, last)
        except ValueError:
            continue
        unique[window_key(brand, first, last)] = (brand, first, last)
    # One refresh per worker at a time; per-window PostgreSQL locks prevent duplicates
    # across workers. Stored attempt times keep restarts from repeating a daily run.
    windows = await repository.ensure_windows(list(unique.values()), requested=False)
    for window in windows:
        await refresh_window(window, "scheduled", sync_minutes())


async def sync_loop() -> None:
    while True:
        try:
            await sync_due_reports()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            logger.error("Scheduled Google reporting refresh failed", extra={"error_type": type(exc).__name__})
        await asyncio.sleep(300)


def with_google_reporting(original_lifespan):
    @asynccontextmanager
    async def combined(app):
        async with original_lifespan(app):
            task = asyncio.create_task(sync_loop(), name="google-reports-scheduler") if sync_enabled() else None
            try:
                yield
            finally:
                if task:
                    task.cancel()
                    await asyncio.gather(task, return_exceptions=True)
                await stop_refresh_tasks()
    return combined
