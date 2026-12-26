from __future__ import annotations

from typing import Any

from utils.url_utils import canonicalize_url
from .tavily_client import TavilyClient


class DiscoveryService:
    """Resolves URLs for 'url' vs 'topic' monitors and de-duplicates candidates."""

    def __init__(self, search_client: TavilyClient | None = None):
        self.search_client = search_client or TavilyClient()

    async def resolve_url(self, target: str) -> str:
        """Return a canonical URL for a monitor target.

        If the target is already a URL, canonicalize it. Otherwise treat it as a
        topic and return the top search result URL.
        """
        if target.startswith(("http://", "https://")):
            return canonicalize_url(target)
        results = await self.search_client.search(target, limit=5)
        urls = [
            r.get("url")
            for r in results.get("results", [])
            if r.get("url")
        ]
        if not urls:
            raise ValueError(f"No URL discovered for topic: {target}")
        return canonicalize_url(urls[0])

    async def discover(self, topic: str, limit: int = 5) -> list[dict[str, Any]]:
        """Search for a topic and return raw result candidates."""
        results = await self.search_client.search(topic, limit=limit)
        return results.get("results", [])
