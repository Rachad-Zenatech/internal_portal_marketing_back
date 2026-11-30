"""Persist Google report snapshots and refresh history."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = "a91d2f6e430b"
down_revision = "c4e8a2d6f9b1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table("google_report_windows",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("cache_key", sa.String(64), nullable=False, unique=True),
        sa.Column("brand", sa.Text(), nullable=False), sa.Column("date_from", sa.Date(), nullable=False),
        sa.Column("date_to", sa.Date(), nullable=False), sa.Column("last_requested_at", sa.DateTime(timezone=True)),
        sa.Column("last_attempt_at", sa.DateTime(timezone=True)), sa.Column("last_finished_at", sa.DateTime(timezone=True)),
        sa.Column("last_success_at", sa.DateTime(timezone=True)), sa.Column("last_error", sa.Text()),
        sa.CheckConstraint("date_from <= date_to", name="google_report_window_dates"))
    op.create_table("google_report_snapshots",
        sa.Column("window_id", sa.UUID(), sa.ForeignKey("google_report_windows.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("source", sa.Text(), primary_key=True), sa.Column("payload", JSONB()),
        sa.Column("last_success_at", sa.DateTime(timezone=True)), sa.Column("last_attempt_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_error", sa.Text()),
        sa.CheckConstraint("source IN ('ga4','search_console','ads')", name="google_report_snapshot_source"))
    op.create_table("google_report_sync_runs",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("window_id", sa.UUID(), sa.ForeignKey("google_report_windows.id", ondelete="CASCADE"), nullable=False),
        sa.Column("trigger", sa.Text(), nullable=False), sa.Column("status", sa.Text(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("source_results", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")), sa.Column("error", sa.Text()),
        sa.CheckConstraint("trigger IN ('on_demand','manual','scheduled')", name="google_report_run_trigger"),
        sa.CheckConstraint("status IN ('running','succeeded','partial','failed','interrupted')", name="google_report_run_status"))
    op.create_index("ix_google_report_runs_window_started", "google_report_sync_runs", ["window_id", sa.text("started_at DESC")])


def downgrade() -> None:
    op.drop_table("google_report_sync_runs")
    op.drop_table("google_report_snapshots")
    op.drop_table("google_report_windows")
