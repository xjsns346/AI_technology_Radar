"""RSS collector registry"""

from collector.rss.arxiv_rss import ArxivRssCollector
from collector.rss.hn_rss import HnRssCollector
from collector.rss.base import BaseRssFetcher

RSS_REGISTRY: dict[str, type[BaseRssFetcher]] = {
    "arxiv-rss": ArxivRssCollector,
    "arxiv-cs-rss": ArxivRssCollector,
    "arxiv-ai-rss": ArxivRssCollector,
    "hn-rss": HnRssCollector,
}


def get_rss_fetcher(name: str, config: dict) -> BaseRssFetcher | None:
    cls = RSS_REGISTRY.get(name)
    if cls is None:
        return None
    config["name"] = name
    return cls(config)
