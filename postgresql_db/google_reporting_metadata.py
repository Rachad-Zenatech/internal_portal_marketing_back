"""Persistent reporting windows, source snapshots and refresh-attempt history."""
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from postgresql_db.schema_metadata import metadata

google_report_windows = sa.Table(
    "google_report_windows", metadata,
    sa.Column("id", sa.UUID(), primary_key=True),
    sa.Column("cache_key", sa.String(64), nullable=False, unique=True),
    sa.Column("brand", sa.Text(), nullable=False),
    sa.Column("date_from", sa.Date(), nullable=False),
    sa.Column("date_to", sa.Date(), nullable=False),
    sa.Column("last_requested_at", sa.DateTime(timezone=True)),
    sa.Column("last_attempt_at", sa.DateTime(timezone=True)),
    sa.Column("last_finished_at", sa.DateTime(timezone=True)),
    sa.Column("last_success_at", sa.DateTime(timezone=True)),
    sa.Column("last_error", sa.Text()),
    sa.CheckConstraint("date_from <= date_to", name="google_report_window_dates"),
)

google_report_snapshots = sa.Table(
    "google_report_snapshots", metadata,
    sa.Column("window_id", sa.UUID(), sa.ForeignKey("google_report_windows.id", ondelete="CASCADE"), primary_key=True),
    sa.Column("source", sa.Text(), primary_key=True),
    sa.Column("payload", JSONB()),
    sa.Column("last_success_at", sa.DateTime(timezone=True)),
    sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("last_error", sa.Text()),
    sa.CheckConstraint("source IN ('ga4','search_console','ads')", name="google_report_snapshot_source"),
)

google_report_sync_runs = sa.Table(
    "google_report_sync_runs", metadata,
    sa.Column("id", sa.UUID(), primary_key=True),
    sa.Column("window_id", sa.UUID(), sa.ForeignKey("google_report_windows.id", ondelete="CASCADE"), nullable=False),
    sa.Column("trigger", sa.Text(), nullable=False),
    sa.Column("status", sa.Text(), nullable=False),
    sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
    sa.Column("finished_at", sa.DateTime(timezone=True)),
    sa.Column("source_results", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
    sa.Column("error", sa.Text()),
    sa.CheckConstraint("trigger IN ('on_demand','manual','scheduled')", name="google_report_run_trigger"),
    sa.CheckConstraint("status IN ('running','succeeded','partial','failed','interrupted')", name="google_report_run_status"),
    sa.Index("ix_google_report_runs_window_started", "window_id", sa.desc("started_at")),
)
