from __future__ import annotations

import asyncio
from typing import Any

import httpx


class TavilyClient:
    def __init__(self, api_key: str | None = None, mock_mode: bool = False):
        self.api_key = api_key
        self.mock_mode = mock_mode if mock_mode is not None else not bool(api_key)
        self.base_url = "https://api.tavily.com"
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=30.0)
        return self._client

    async def close(self) -> None:
        if self._client is not None and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    async def _post(self, path: str, payload: dict[str, Any], retries: int = 2) -> dict[str, Any]:
        payload = {**payload, "api_key": self.api_key}
        client = await self._get_client()
        last_exc: Exception | None = None
        for attempt in range(retries + 1):
            try:
                response = await client.post(
                    f"{self.base_url}/{path.lstrip('/')}",
                    json=payload,
                    headers={"Accept": "application/json", "Content-Type": "application/json"},
                )
                response.raise_for_status()
                return response.json()
            except (httpx.HTTPStatusError, httpx.RequestError) as exc:
                last_exc = exc
                if attempt < retries:
                    await asyncio.sleep(0.5 * (attempt + 1))
        raise last_exc if last_exc else RuntimeError("Tavily request failed")

    async def search(self, query: str, freshness: str | None = None, limit: int = 10) -> dict[str, Any]:
        if self.mock_mode:
            return {
                "query": query,
                "results": [
                    {
                        "title": f"Mock result {i + 1} for '{query}'",
                        "url": f"https://example.com/mock/{i + 1}",
                        "score": round(0.95 - i * 0.05, 2),
                        "content": f"Mock search result content {i + 1} related to {query}.",
                        "highlights": [query],
                    }
                    for i in range(min(limit, 3))
                ],
            }
        response = await self._post(
            "search",
            {"query": query, "max_results": limit, "search_depth": "basic"},
        )
        results = []
        for item in response.get("results", []):
            results.append(
                {
                    "title": item.get("title", ""),
                    "url": item.get("url", ""),
                    "score": item.get("score"),
                    "content": item.get("content", ""),
                    "raw_content": item.get("raw_content"),
                    "highlights": item.get("highlights", []),
                }
            )
        return {"query": query, "answer": response.get("answer"), "results": results}

    async def extract(self, url: str) -> dict[str, Any]:
        if self.mock_mode:
            return {
                "url": url,
                "title": f"Mock Page: {url}",
                "markdown": (
                    f"# Mock Page: {url}\n\n"
                    "This is mock page content fetched via Tavily.\n\n"
                    "## Section A\n\n"
                    "Some stable baseline content for change-detection testing.\n\n"
                    "## Section B\n\n"
                    "More stable content that should not change between polls.\n"
                ),
            }
        response = await self._post("extract", {"urls": [url], "extract_depth": "basic"})
        items = response.get("results", [])
        item = items[0] if items else {}
        markdown = item.get("raw_content") or item.get("content") or ""
        return {"url": item.get("url") or url, "title": item.get("title", ""), "markdown": markdown}

    async def research(self, query: str, lite: bool = True, output_schema: dict[str, Any] | None = None) -> dict[str, Any]:
        if self.mock_mode:
            return {
                "query": query,
                "summary": f"Mock research summary for '{query}'",
                "findings": [
                    {"claim": "Mock finding A: significant signal detected", "severity": "high", "sources": ["https://example.com/mock/a"]},
                    {"claim": "Mock finding B: routine observation", "severity": "medium", "sources": ["https://example.com/mock/b"]},
                ],
            }
        response = await self._post(
            "search",
            {"query": query, "max_results": 5, "search_depth": "advanced" if not lite else "basic"},
        )
        answer = response.get("answer") or ""
        findings = [
            {"claim": item.get("content", ""), "severity": "medium", "sources": [item.get("url", "")]}
            for item in response.get("results", [])[:5]
        ]
        return {"query": query, "summary": answer, "findings": findings}
