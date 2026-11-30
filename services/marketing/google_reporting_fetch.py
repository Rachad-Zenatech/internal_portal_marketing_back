"""Fetch independent Google sources with bounded timeouts and safe errors."""
import asyncio
import logging
from datetime import date, datetime, timezone
import httpx
from models.marketing.google_reporting_model import GoogleReportSection
from services.marketing.google_report_readers import read_ads, read_ga4, read_search_console
from services.marketing.google_reporting_accounts import ACCOUNTS
from services.shared.core.google_reader_auth_service import GoogleReaderAuthError

logger = logging.getLogger(__name__)


async def _section(reader, client, account, start, end) -> GoogleReportSection:
    try:
        async with asyncio.timeout(45):
            return await reader(client, account, start, end)
    except GoogleReaderAuthError:
        return GoogleReportSection(status="error", message="Reader sign-in or impersonation failed. Check the backend's ADC and reader permissions.")
    except httpx.HTTPStatusError as exc:
        code = exc.response.status_code
        message = "Google rejected this report. Check this source's account access and API configuration."
        if code == 429:
            message = "Google's request quota was reached. Try again later."
        return GoogleReportSection(status="error", message=f"{message} (HTTP {code})")
    except (httpx.RequestError, TimeoutError):
        return GoogleReportSection(status="error", message="Google could not be reached in time. Try again later.")
    except (ValueError, KeyError, TypeError, IndexError):
        return GoogleReportSection(status="error", message="Google returned an unexpected report format.")
    except Exception as exc:
        logger.error("Google report source failed", extra={"error_type": type(exc).__name__})
        return GoogleReportSection(status="error", message="This source could not be refreshed. Try again later.")


async def fetch_sections(brand: str, start: date, end: date) -> dict[str, GoogleReportSection]:
    account = ACCOUNTS[brand]
    async with httpx.AsyncClient(timeout=30) as client:
        sections = await asyncio.gather(*(
            _section(reader, client, account, start, end)
            for reader in (read_ga4, read_search_console, read_ads)
        ))
    now = datetime.now(timezone.utc)
    for section in sections:
        section.last_attempt_at = now
        if section.status != "error":
            section.fetched_at = now
    return dict(zip(("ga4", "search_console", "ads"), sections))
