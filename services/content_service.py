from __future__ import annotations

from typing import Any

from utils.hashing import sha256_hash
from utils.normalization import normalize_markdown
from .tavily_client import TavilyClient


class ContentService:
    """Fetches, normalizes, and hashes page Markdown."""

    def __init__(self, contents_client: TavilyClient | None = None):
        self.contents_client = contents_client or TavilyClient()

    async def fetch(self, url: str) -> dict[str, Any]:
        if hasattr(self.contents_client, "extract"):
            raw = await self.contents_client.extract(url)
        else:
            raw = await self.contents_client.contents(url)
        markdown = raw.get("markdown", "") or ""
        normalized = normalize_markdown(markdown)
        return {
            "url": url,
            "title": raw.get("title", ""),
            "markdown": normalized,
            "hash": sha256_hash(normalized),
            "raw": raw,
        }
