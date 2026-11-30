"""Saved Google reporting responses and safe sync history."""
from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class GoogleReportingBrand(BaseModel):
    code: str
    name: str
    has_ads: bool


class GoogleAdsCampaign(BaseModel):
    campaign_id: str
    campaign_name: str
    status: str
    channel: str
    spend: float = 0
    clicks: int = 0
    impressions: int = 0
    conversions: float = 0
    ctr: float | None = None
    cpc: float | None = None
    cost_per_conversion: float | None = None


class GoogleReportSection(BaseModel):
    status: Literal["ok", "empty", "unavailable", "error", "pending"]
    rows: list[dict[str, str | int | float]] = Field(default_factory=list)
    totals: dict[str, int | float] = Field(default_factory=dict)
    message: str | None = None
    time_zone: str | None = None
    currency: str | None = None
    campaigns: list[GoogleAdsCampaign] = Field(default_factory=list)
    fetched_at: datetime | None = None
    last_attempt_at: datetime | None = None
    last_error: str | None = None
    is_stale: bool = False


class GoogleMarketingReport(BaseModel):
    brand: GoogleReportingBrand
    date_from: date
    date_to: date
    fetched_at: datetime | None = None
    last_attempt_at: datetime | None = None
    refreshing: bool = False
    refresh_message: str | None = None
    ga4: GoogleReportSection
    search_console: GoogleReportSection
    ads: GoogleReportSection


class GoogleReportSyncRun(BaseModel):
    id: UUID
    trigger: Literal["on_demand", "manual", "scheduled"]
    status: Literal["running", "succeeded", "partial", "failed", "interrupted"]
    started_at: datetime
    finished_at: datetime | None = None
    source_results: dict = Field(default_factory=dict)
    error: str | None = None
