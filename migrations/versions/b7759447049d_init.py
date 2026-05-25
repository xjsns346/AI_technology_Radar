"""init

Revision ID: b7759447049d
Revises:
Create Date: 2026-05-22 14:51:32.989138

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSONB


revision: str = 'b7759447049d'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")

    op.create_table(
        "sources",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(200), unique=True, nullable=False),
        sa.Column("type", sa.String(50), nullable=False),
        sa.Column("config", JSONB, server_default=sa.text("'{}'::jsonb")),
        sa.Column("enabled", sa.Boolean, server_default=sa.text("true")),
        sa.Column("last_fetched_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "articles",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("source_id", UUID(as_uuid=True), sa.ForeignKey("sources.id"), nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("url", sa.Text, nullable=False),
        sa.Column("authors", JSONB, server_default=sa.text("'[]'::jsonb")),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.Column("fetched_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("raw_text", sa.Text, server_default=sa.text("''")),
        sa.Column("cleaned_text", sa.Text, server_default=sa.text("''")),
        sa.Column("language", sa.String(10), server_default=sa.text("'en'")),
        sa.Column("metadata", JSONB, server_default=sa.text("'{}'::jsonb")),
        sa.Column("status", sa.String(30), server_default=sa.text("'raw'")),
        sa.Column("is_duplicate_of", UUID(as_uuid=True)),
    )
    op.create_index("ix_articles_content_hash", "articles", ["content_hash"])
    op.create_index("ix_articles_source_id", "articles", ["source_id"])
    op.create_index("ix_articles_status", "articles", ["status"])
    op.create_index("ix_articles_fetched_at", "articles", ["fetched_at"])

    op.create_table(
        "scheduled_tasks",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("source_id", UUID(as_uuid=True), sa.ForeignKey("sources.id"), nullable=False),
        sa.Column("status", sa.String(20), server_default=sa.text("'running'")),
        sa.Column("items_fetched", sa.Integer, server_default=sa.text("0")),
        sa.Column("items_new", sa.Integer, server_default=sa.text("0")),
        sa.Column("error_log", sa.Text),
        sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
    )

    op.create_table(
        "classifications",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("article_id", UUID(as_uuid=True), sa.ForeignKey("articles.id"), unique=True, nullable=False),
        sa.Column("category", sa.String(50), nullable=False),
        sa.Column("sub_category", sa.String(100)),
        sa.Column("confidence", sa.Float, server_default=sa.text("0")),
        sa.Column("keywords", JSONB, server_default=sa.text("'[]'::jsonb")),
        sa.Column("reasoning", sa.Text, server_default=sa.text("''")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "scores",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("article_id", UUID(as_uuid=True), sa.ForeignKey("articles.id"), unique=True, nullable=False),
        sa.Column("technical_novelty", sa.Float, server_default=sa.text("0")),
        sa.Column("engineering_usability", sa.Float, server_default=sa.text("0")),
        sa.Column("lab_fitness", sa.Float, server_default=sa.text("0")),
        sa.Column("community_activity", sa.Float, server_default=sa.text("0")),
        sa.Column("risk_level", sa.String(20), server_default=sa.text("'medium'")),
        sa.Column("overall_score", sa.Float, server_default=sa.text("0")),
        sa.Column("reasoning", sa.Text, server_default=sa.text("''")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "reports",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("week_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("week_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("type", sa.String(20), server_default=sa.text("'weekly'")),
        sa.Column("title", sa.String(300), server_default=sa.text("''")),
        sa.Column("content_md", sa.Text, server_default=sa.text("''")),
        sa.Column("top_recommendations", JSONB, server_default=sa.text("'[]'::jsonb")),
        sa.Column("article_count", sa.Integer, server_default=sa.text("0")),
        sa.Column("status", sa.String(20), server_default=sa.text("'draft'")),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("scores")
    op.drop_table("classifications")
    op.drop_table("reports")
    op.drop_table("scheduled_tasks")
    op.drop_table("articles")
    op.drop_table("sources")
