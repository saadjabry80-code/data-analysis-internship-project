"""Initial schema: countries, categories, imports, collections, videos, snapshots, sentiment, logs, reports.

Revision ID: 0001_initial
Revises:
Create Date: 2026-11-28
"""
import sqlalchemy as sa
from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

TS = sa.DateTime(timezone=True)


def upgrade() -> None:
    op.create_table("countries",
                    sa.Column("code", sa.String(2), primary_key=True),
                    sa.Column("name", sa.Text, nullable=False),
                    sa.Column("iso3", sa.String(3)))
    op.create_table("categories",
                    sa.Column("id", sa.Integer, primary_key=True, autoincrement=False),
                    sa.Column("name", sa.Text, nullable=False))
    op.create_table("dataset_imports",
                    sa.Column("id", sa.Integer, primary_key=True),
                    sa.Column("filename", sa.Text, nullable=False),
                    sa.Column("source_type", sa.String(16), nullable=False),
                    sa.Column("file_type", sa.String(16)),
                    sa.Column("encoding", sa.String(32)),
                    sa.Column("country_hint", sa.String(2)),
                    sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
                    sa.Column("original_path", sa.Text), sa.Column("cleaned_path", sa.Text),
                    sa.Column("column_mapping", sa.Text),
                    sa.Column("rows_in", sa.Integer), sa.Column("rows_retained", sa.Integer),
                    sa.Column("rows_removed", sa.Integer), sa.Column("rows_modified", sa.Integer),
                    sa.Column("removed_by_reason", sa.Text), sa.Column("error", sa.Text),
                    sa.Column("created_at", TS, nullable=False), sa.Column("finished_at", TS))
    op.create_table("api_collections",
                    sa.Column("id", sa.Integer, primary_key=True),
                    sa.Column("country", sa.String(2), nullable=False),
                    sa.Column("category_id", sa.Integer),
                    sa.Column("requested_at", TS, nullable=False),
                    sa.Column("status", sa.String(16), nullable=False),
                    sa.Column("items", sa.Integer, server_default="0"),
                    sa.Column("pages", sa.Integer, server_default="0"),
                    sa.Column("quota_units", sa.Integer, server_default="0"),
                    sa.Column("error", sa.Text))
    op.create_table("videos",
                    sa.Column("video_id", sa.String(32), primary_key=True),
                    sa.Column("title", sa.Text, nullable=False),
                    sa.Column("channel_title", sa.Text),
                    sa.Column("category_id", sa.Integer, sa.ForeignKey("categories.id")),
                    sa.Column("description", sa.Text), sa.Column("tags", sa.Text),
                    sa.Column("published_at", TS), sa.Column("thumbnail_url", sa.Text),
                    sa.Column("duration_seconds", sa.Integer), sa.Column("language", sa.String(8)),
                    sa.Column("first_ingested_at", TS, nullable=False), sa.Column("updated_at", TS, nullable=False))
    op.create_index("ix_videos_category_id", "videos", ["category_id"])
    op.create_table("video_snapshots",
                    sa.Column("id", sa.BigInteger, primary_key=True),
                    sa.Column("video_id", sa.String(32), sa.ForeignKey("videos.video_id", ondelete="CASCADE"), nullable=False),
                    sa.Column("country", sa.String(2), sa.ForeignKey("countries.code"), nullable=False),
                    sa.Column("trending_date", sa.Date, nullable=False),
                    sa.Column("collected_at", TS, nullable=False),
                    sa.Column("views", sa.BigInteger, nullable=False),
                    sa.Column("likes", sa.BigInteger), sa.Column("comments", sa.BigInteger),
                    sa.Column("source_type", sa.String(16), nullable=False),
                    sa.Column("import_id", sa.Integer, sa.ForeignKey("dataset_imports.id", ondelete="SET NULL")),
                    sa.Column("collection_id", sa.Integer, sa.ForeignKey("api_collections.id", ondelete="SET NULL")),
                    sa.UniqueConstraint("video_id", "country", "trending_date", "source_type", name="uq_snapshot"))
    op.create_index("ix_snap_country_date", "video_snapshots", ["country", "trending_date"])
    op.create_index("ix_snap_date", "video_snapshots", ["trending_date"])
    op.create_index("ix_snap_video", "video_snapshots", ["video_id"])
    op.create_index("ix_snap_source", "video_snapshots", ["source_type"])
    op.create_table("sentiment_results",
                    sa.Column("id", sa.Integer, primary_key=True),
                    sa.Column("video_id", sa.String(32), sa.ForeignKey("videos.video_id", ondelete="CASCADE"), nullable=False),
                    sa.Column("field", sa.String(16), nullable=False),
                    sa.Column("model", sa.String(128), nullable=False),
                    sa.Column("language", sa.String(8)),
                    sa.Column("label", sa.String(16), nullable=False),
                    sa.Column("score", sa.Float),
                    sa.Column("is_primary", sa.Boolean, nullable=False, server_default=sa.false()),
                    sa.Column("created_at", TS, nullable=False),
                    sa.UniqueConstraint("video_id", "field", "model", name="uq_sentiment"))
    op.create_index("ix_sent_primary", "sentiment_results", ["video_id", "field", "is_primary"])
    op.create_table("processing_logs",
                    sa.Column("id", sa.Integer, primary_key=True),
                    sa.Column("import_id", sa.Integer, sa.ForeignKey("dataset_imports.id", ondelete="CASCADE")),
                    sa.Column("collection_id", sa.Integer, sa.ForeignKey("api_collections.id", ondelete="CASCADE")),
                    sa.Column("step", sa.String(32), nullable=False),
                    sa.Column("level", sa.String(16), nullable=False),
                    sa.Column("message", sa.Text, nullable=False),
                    sa.Column("affected_rows", sa.Integer, server_default="0"),
                    sa.Column("created_at", TS, nullable=False))
    op.create_index("ix_processing_logs_import_id", "processing_logs", ["import_id"])
    op.create_table("report_records",
                    sa.Column("id", sa.Integer, primary_key=True),
                    sa.Column("title", sa.Text, nullable=False),
                    sa.Column("filters", sa.Text),
                    sa.Column("status", sa.String(16), nullable=False),
                    sa.Column("file_path", sa.Text), sa.Column("size_bytes", sa.Integer),
                    sa.Column("error", sa.Text),
                    sa.Column("created_at", TS, nullable=False))


def downgrade() -> None:
    for t in ["report_records", "processing_logs", "sentiment_results", "video_snapshots", "videos",
              "api_collections", "dataset_imports", "categories", "countries"]:
        op.drop_table(t)
