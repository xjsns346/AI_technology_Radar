"""Report routes — 周报查询 / 生成"""

from datetime import datetime
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from api.app.core.database import get_session
from api.app.models.db import Report

router = APIRouter(prefix="/reports", tags=["reports"])


class ReportListItem(BaseModel):
    id: UUID
    title: str
    type: str
    week_start: datetime
    week_end: datetime
    article_count: int
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class ReportListResponse(BaseModel):
    total: int
    items: list[ReportListItem]


class ReportDetailResponse(BaseModel):
    id: UUID
    title: str
    type: str
    week_start: datetime
    week_end: datetime
    article_count: int
    status: str
    content_md: str
    top_recommendations: list
    created_at: datetime

    class Config:
        from_attributes = True


class GenerateReportRequest(BaseModel):
    week_start: Optional[str] = None
    week_end: Optional[str] = None


@router.get("", response_model=ReportListResponse)
async def list_reports(
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_session),
):
    count_q = select(func.count()).select_from(Report)
    total = (await db.execute(count_q)).scalar() or 0

    result = await db.execute(
        select(Report).order_by(desc(Report.created_at)).limit(limit)
    )
    reports = result.scalars().all()

    return ReportListResponse(
        total=total,
        items=[
            ReportListItem(
                id=r.id,
                title=r.title,
                type=r.type,
                week_start=r.week_start,
                week_end=r.week_end,
                article_count=r.article_count,
                status=r.status,
                created_at=r.created_at,
            )
            for r in reports
        ],
    )


@router.get("/{report_id}", response_model=ReportDetailResponse)
async def get_report(report_id: UUID, db: AsyncSession = Depends(get_session)):
    result = await db.execute(select(Report).where(Report.id == report_id))
    report = result.scalar_one_or_none()
    if report is None:
        raise HTTPException(status_code=404, detail="Report not found")

    return ReportDetailResponse(
        id=report.id,
        title=report.title or "",
        type=report.type,
        week_start=report.week_start,
        week_end=report.week_end,
        article_count=report.article_count,
        status=report.status,
        content_md=report.content_md,
        top_recommendations=report.top_recommendations or [],
        created_at=report.created_at,
    )


@router.post("/generate")
async def trigger_generate_report(body: GenerateReportRequest | None = None):
    from scheduler.tasks import generate_weekly_report

    task = generate_weekly_report.delay()
    return {"task_id": task.id, "status": "queued"}
