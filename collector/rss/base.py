"""RSS Fetcher base class"""

from __future__ import annotations

import hashlib
from abc import ABC, abstractmethod
from typing import Any

from api.app.schemas.contracts import RssItem


class BaseRssFetcher(ABC):
    source_name: str

    def __init__(self, config: dict[str, Any]):
        self.config = config

    @abstractmethod
    async def fetch(self) -> list[RssItem]:
        ...

    async def collect(self) -> list[RssItem]:
        try:
            return await self.fetch()
        except Exception as e:
            import logging
            logging.getLogger(__name__).error("[%s] %s: %s", self.source_name, type(e).__name__, e)
            return []

    @staticmethod
    def compute_hash(title: str, url: str) -> str:
        return hashlib.sha256(f"{title}|{url}".encode()).hexdigest()
