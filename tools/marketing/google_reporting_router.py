"""Permission-protected saved reports, refresh requests and sync history."""
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from models.marketing.google_reporting_model import GoogleMarketingReport, GoogleReportingBrand, GoogleReportSyncRun
from services.marketing.google_reporting_accounts import reporting_brands
from services.marketing.google_reporting_config import default_dates, validate_window, window_key
from services.marketing.google_reporting_repository import history
from services.marketing.google_reporting_service import get_google_report
from services.shared.core.auth_service import require_permission

router = APIRouter(prefix="/marketing/google", dependencies=[Depends(require_permission("INITIATIVES_VIEW"))])


def report_dates(brand, date_from, date_to):
    first, last = default_dates()
    end = date_to or last
    start = date_from or (end - (last - first))
    try:
        validate_window(brand, start, end)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    return start, end


@router.get("/brands", response_model=list[GoogleReportingBrand])
async def get_google_reporting_brands():
    return reporting_brands()


@router.get("/report", response_model=GoogleMarketingReport)
async def google_marketing_report(response: Response, brand: str = "daas", date_from: date | None = None, date_to: date | None = None):
    start, end = report_dates(brand, date_from, date_to)
    response.headers["Cache-Control"] = "no-store"
    try:
        return await get_google_report(brand, start, end)
    except RuntimeError:
        raise HTTPException(503, "Google reporting is busy. Try again shortly.") from None


@router.post("/refresh", response_model=GoogleMarketingReport, status_code=202,
             dependencies=[Depends(require_permission("INITIATIVES_UPDATE"))])
async def refresh_google_report(response: Response, brand: str = "daas", date_from: date | None = None, date_to: date | None = None):
    start, end = report_dates(brand, date_from, date_to)
    response.headers["Cache-Control"] = "no-store"
    try:
        return await get_google_report(brand, start, end, manual=True)
    except RuntimeError:
        raise HTTPException(503, "Google reporting is busy. Try again shortly.") from None


@router.get("/history", response_model=list[GoogleReportSyncRun])
async def google_report_history(response: Response, brand: str = "daas", date_from: date | None = None,
                               date_to: date | None = None, limit: int = Query(10, ge=1, le=100)):
    start, end = report_dates(brand, date_from, date_to)
    response.headers["Cache-Control"] = "no-store"
    return await history(window_key(brand, start, end), limit)
