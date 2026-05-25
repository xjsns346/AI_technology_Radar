"""Scraper base class"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from api.app.schemas.contracts import ScrapedContent
from api.app.models.db import Article


class BaseScraper(ABC):

    @abstractmethod
    async def scrape(self, article: Article) -> ScrapedContent | None:
        ...
