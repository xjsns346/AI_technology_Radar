"""Collector 采集器基类

每个信息源实现一个子类，统一接口供 Scheduler 调用。
失败隔离：单源异常不阻塞其他源。
"""

from __future__ import annotations

import hashlib
from abc import ABC, abstractmethod
from typing import Any

from api.app.schemas.contracts import RawArticle


class BaseCollector(ABC):
    source_id: str
    source_name: str
    source_type: str

    @abstractmethod
    async def fetch(self) -> list[RawArticle]:
        """抓取该源的增量内容，返回 RawArticle 列表"""
        ...

    async def collect(self) -> list[RawArticle]:
        """带异常隔离的采集入口"""
        try:
            return await self.fetch()
        except Exception as e:
            self._log_failure(e)
            return []

    def _log_failure(self, exc: Exception) -> None:
        import logging
        logger = logging.getLogger(__name__)
        logger.error("[%s] %s: %s", self.source_name, type(exc).__name__, exc)

    @staticmethod
    def compute_content_hash(title: str, url: str) -> str:
        return hashlib.sha256(f"{title}|{url}".encode()).hexdigest()
