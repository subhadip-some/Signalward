from __future__ import annotations

from typing import Any

from .tavily_client import TavilyClient


class RelevanceService:
    """Tier-2 local noise filter + Tier-3 Tavily triage."""

    def __init__(self, research_client: TavilyClient | None = None):
        self.research_client = research_client or TavilyClient()

    # Tier-2: local noise filter
    def tier2_filter(
        self, content: str, keywords: list[str] | None = None
    ) -> dict[str, Any]:
        text = (content or "").lower()
        keywords = keywords or []
        hits = [kw for kw in keywords if kw.lower() in text]
        noise_signals = [
            "cookie",
            "newsletter",
            "subscribe",
            "copyright",
            "powered by",
            "all rights reserved",
        ]
        noise_hits = [ns for ns in noise_signals if ns in text]
        if keywords:
            score = len(hits) / len(keywords)
            relevant = len(hits) > 0
        else:
            score = 0.5
            relevant = True
        return {
            "relevant": relevant,
            "keyword_hits": hits,
            "noise_hits": noise_hits,
            "score": round(min(score, 1.0), 2),
        }

    # Tier-3: Tavily research triage
    async def tier3_triage(self, query: str) -> dict[str, Any]:
        return await self.research_client.research(query, lite=True)
