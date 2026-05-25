"""phase2_columns

Revision ID: 719fa6c2ae1b
Revises: 36f2a96ef86f
Create Date: 2026-05-25 16:17:38.137040

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = '719fa6c2ae1b'
down_revision: Union[str, Sequence[str], None] = '36f2a96ef86f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('articles', sa.Column('rough_score', sa.Integer(), nullable=True, comment='0-100 粗评分'))
    op.add_column('articles', sa.Column('summary', sa.Text(), nullable=True, server_default=sa.text("''"), comment='RSS/列表摘要'))
    op.add_column('articles', sa.Column('content', sa.Text(), nullable=True, server_default=sa.text("''"), comment='抓取后的正文'))
    op.add_column('articles', sa.Column('content_type', sa.String(length=30), nullable=True, server_default=sa.text("''"), comment='paper_abstract | model_card | news_article | repo_readme | link_post'))
    op.add_column('articles', sa.Column('rss_tags', postgresql.JSONB(astext_type=sa.Text()), nullable=True, server_default=sa.text("'[]'::jsonb"), comment="RSS <category> 原始标签"))
    op.add_column('articles', sa.Column('page_tags', postgresql.JSONB(astext_type=sa.Text()), nullable=True, server_default=sa.text("'[]'::jsonb"), comment='页面 meta 标签'))
    op.add_column('articles', sa.Column('llm_tags', postgresql.JSONB(astext_type=sa.Text()), nullable=True, server_default=sa.text("'[]'::jsonb"), comment='LLM 分类输出标签'))
    op.add_column('articles', sa.Column('final_tags', postgresql.JSONB(astext_type=sa.Text()), nullable=True, server_default=sa.text("'[]'::jsonb"), comment='合并归一后的最终标签'))

    op.execute("UPDATE articles SET summary = '' WHERE summary IS NULL")
    op.execute("UPDATE articles SET content = '' WHERE content IS NULL")
    op.execute("UPDATE articles SET content_type = '' WHERE content_type IS NULL")
    op.execute("UPDATE articles SET rss_tags = '[]'::jsonb WHERE rss_tags IS NULL")
    op.execute("UPDATE articles SET page_tags = '[]'::jsonb WHERE page_tags IS NULL")
    op.execute("UPDATE articles SET llm_tags = '[]'::jsonb WHERE llm_tags IS NULL")
    op.execute("UPDATE articles SET final_tags = '[]'::jsonb WHERE final_tags IS NULL")


def downgrade() -> None:
    op.drop_column('articles', 'final_tags')
    op.drop_column('articles', 'llm_tags')
    op.drop_column('articles', 'page_tags')
    op.drop_column('articles', 'rss_tags')
    op.drop_column('articles', 'content_type')
    op.drop_column('articles', 'content')
    op.drop_column('articles', 'summary')
    op.drop_column('articles', 'rough_score')
