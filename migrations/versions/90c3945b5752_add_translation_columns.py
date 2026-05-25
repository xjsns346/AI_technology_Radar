"""add_translation_columns

Revision ID: 90c3945b5752
Revises: 719fa6c2ae1b
Create Date: 2026-05-25 16:56:12.050816

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = '90c3945b5752'
down_revision: Union[str, Sequence[str], None] = '719fa6c2ae1b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('articles', sa.Column('title_zh', sa.Text(), nullable=True, server_default=sa.text("''"), comment='中文标题'))
    op.add_column('articles', sa.Column('summary_zh', sa.Text(), nullable=True, server_default=sa.text("''"), comment='中文摘要'))
    op.add_column('articles', sa.Column('content_zh', sa.Text(), nullable=True, server_default=sa.text("''"), comment='中文正文'))

    op.execute("UPDATE articles SET title_zh = '' WHERE title_zh IS NULL")
    op.execute("UPDATE articles SET summary_zh = '' WHERE summary_zh IS NULL")
    op.execute("UPDATE articles SET content_zh = '' WHERE content_zh IS NULL")


def downgrade() -> None:
    op.drop_column('articles', 'content_zh')
    op.drop_column('articles', 'summary_zh')
    op.drop_column('articles', 'title_zh')
