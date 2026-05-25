"""Scraper registry"""

from collector.scraper.article_scraper import ArticleScraper
from collector.scraper.arxiv_scraper import ArxivScraper
from collector.scraper.hf_scraper import HuggingFaceScraper


def get_scraper(source_type: str):
    if "arxiv" in source_type:
        return ArxivScraper()
    if "huggingface" in source_type:
        return HuggingFaceScraper()
    return ArticleScraper()
