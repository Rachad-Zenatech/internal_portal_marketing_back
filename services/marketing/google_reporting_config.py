"""Google reporting refresh policy and resource-aware persistent cache keys."""
import hashlib
import json
import os
from dataclasses import asdict
from datetime import date, datetime, timedelta, timezone

from services.marketing.google_reporting_accounts import ACCOUNTS
from services.shared.core.google_reader_auth_service import DEFAULT_READER

SOURCES = ("ga4", "search_console", "ads")


def minutes(name: str, default: int) -> int:
    try:
        return max(1, int(os.getenv(name, str(default))))
    except ValueError:
        return default


def cache_minutes() -> int:
    return minutes("GOOGLE_REPORTS_CACHE_MINUTES", 60)


def sync_minutes() -> int:
    return max(5, minutes("GOOGLE_REPORTS_SYNC_INTERVAL_MINUTES", 1440))


def default_dates() -> tuple[date, date]:
    end = datetime.now(timezone.utc).date() - timedelta(days=4)
    days = min(366, minutes("GOOGLE_REPORTS_LOOKBACK_DAYS", 7))
    return end - timedelta(days=days - 1), end


def validate_window(brand: str, start: date, end: date) -> None:
    today = datetime.now(timezone.utc).date()
    if brand not in ACCOUNTS:
        raise ValueError("Choose a configured Google reporting brand.")
    if start > end or (end - start).days > 365 or end >= today:
        raise ValueError("Choose a past date range of at most 366 days, with start on or before end.")


def window_key(brand: str, start: date, end: date) -> str:
    # The version identifies the country exclusions/report definitions. Increment
    # when their meaning changes so unlike reports cannot share saved snapshots.
    resource = {"version": 2, "brand": brand, "account": asdict(ACCOUNTS[brand]),
                "reader": os.getenv("GOOGLE_READER_SERVICE_ACCOUNT", "").strip() or DEFAULT_READER,
                "from": start.isoformat(), "to": end.isoformat()}
    return hashlib.sha256(json.dumps(resource, sort_keys=True).encode()).hexdigest()
