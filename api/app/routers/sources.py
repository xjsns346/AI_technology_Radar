"""Source routes — 信息源管理"""

from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from api.app.core.database import get_session
from api.app.models.db import Source, ScheduledTask

router = APIRouter(prefix="/sources", tags=["sources"])


class SourceItem(BaseModel):
    id: UUID
    name: str
    type: str
    config: dict
    enabled: bool
    last_fetched_at: Optional[str] = None
    last_task_status: Optional[str] = None
    created_at: Optional[str] = None

    class Config:
        from_attributes = True


class UpdateSourceRequest(BaseModel):
    enabled: Optional[bool] = None
    config: Optional[dict] = None


@router.get("", response_model=list[SourceItem])
async def list_sources(db: AsyncSession = Depends(get_session)):
    result = await db.execute(select(Source).order_by(Source.created_at))
    sources = result.scalars().all()

    items = []
    for s in sources:
        task_result = await db.execute(
            select(ScheduledTask)
            .where(ScheduledTask.source_id == s.id)
            .order_by(ScheduledTask.started_at.desc())
            .limit(1)
        )
        last_task = task_result.scalar_one_or_none()

        items.append(SourceItem(
            id=s.id,
            name=s.name,
            type=s.type,
            config=s.config or {},
            enabled=s.enabled,
            last_fetched_at=s.last_fetched_at.isoformat() if s.last_fetched_at else None,
            last_task_status=last_task.status if last_task else None,
            created_at=s.created_at.isoformat() if s.created_at else None,
        ))

    return items


@router.put("/{source_id}", response_model=SourceItem)
async def update_source(
    source_id: UUID,
    body: UpdateSourceRequest,
    db: AsyncSession = Depends(get_session),
):
    result = await db.execute(select(Source).where(Source.id == source_id))
    source = result.scalar_one_or_none()
    if source is None:
        raise HTTPException(status_code=404, detail="Source not found")

    if body.enabled is not None:
        source.enabled = body.enabled
    if body.config is not None:
        source.config = body.config

    await db.commit()
    await db.refresh(source)

    return SourceItem(
        id=source.id,
        name=source.name,
        type=source.type,
        config=source.config or {},
        enabled=source.enabled,
        last_fetched_at=source.last_fetched_at.isoformat() if source.last_fetched_at else None,
        created_at=source.created_at.isoformat() if source.created_at else None,
    )
