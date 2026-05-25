"""Collector registry — legacy, kept for compatibility during transition"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from collector.base import BaseCollector
from collector.sources.huggingface import HuggingFaceCollector
from collector.sources.github import GitHubTrendingCollector

REGISTRY: dict[str, type[BaseCollector]] = {
    "huggingface-models": HuggingFaceCollector,
    "huggingface-papers": HuggingFaceCollector,
    "github-trending-ai": GitHubTrendingCollector,
}


def get_collector(source_id: UUID, name: str, type_: str, config: dict[str, Any]) -> BaseCollector | None:
    cls = REGISTRY.get(name)
    if cls is None:
        return None
    return cls(source_id=source_id, source_name=name, config=config)
