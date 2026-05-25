"""add_timestamp_source

Revision ID: 36f2a96ef86f
Revises: b7759447049d
Create Date: 2026-05-25 15:56:55.673435

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '36f2a96ef86f'
down_revision: Union[str, Sequence[str], None] = 'b7759447049d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        'articles',
        sa.Column(
            'timestamp_source',
            sa.String(length=30),
            nullable=True,
            server_default=sa.text("'unknown'"),
            comment="rss_pubDate | api_created_at | html_meta_time | unknown",
        ),
    )
    op.execute("UPDATE articles SET timestamp_source = 'unknown' WHERE timestamp_source IS NULL")
    op.alter_column('articles', 'timestamp_source', nullable=False)


def downgrade() -> None:
    op.drop_column('articles', 'timestamp_source')
