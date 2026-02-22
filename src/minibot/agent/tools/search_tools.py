"""Brave Search and News tools for minibot."""

import httpx

BRAVE_WEB_SEARCH_URL = "https://api.search.brave.com/res/v1/web/search"
BRAVE_NEWS_SEARCH_URL = "https://api.search.brave.com/res/v1/news/search"


async def brave_web_search(api_key: str, query: str, count: int = 5) -> str:
    """
    Run a web search using Brave Search API. Returns titles, URLs, and snippets.
    """
    if not (api_key or "").strip():
        return "Brave Search is not configured (missing API key). Set brave_search.api_key in config or BRAVE_SEARCH_API_KEY env."
    query = (query or "").strip()
    if not query:
        return "Please provide a search query."
    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            r = await client.get(
                BRAVE_WEB_SEARCH_URL,
                params={"q": query, "count": min(max(count, 1), 20)},
                headers={"X-Subscription-Token": api_key},
            )
            r.raise_for_status()
            data = r.json()
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 401:
                return "Brave Search API key invalid or unauthorized."
            return f"Brave Search API error: {e}"
        except Exception as e:
            return f"Search error: {e}"
    web = data.get("web") or {}
    results = web.get("results") or []
    if not results:
        return f"No results found for: {query}"
    lines = []
    for i, hit in enumerate(results[:count], 1):
        title = hit.get("title") or "(no title)"
        url = hit.get("url") or ""
        desc = (hit.get("description") or "").strip()
        lines.append(f"{i}. {title}\n   {url}")
        if desc:
            lines.append(f"   {desc}")
    return "\n\n".join(lines)


async def brave_news_search(
    api_key: str,
    query: str,
    count: int = 5,
    freshness: str = "pw",
) -> str:
    """
    Run a news search using Brave News Search API. Returns article titles, URLs, snippets, and age.
    freshness: pd = 24h, pw = 7 days, pm = 31 days, py = year.
    """
    if not (api_key or "").strip():
        return "Brave Search is not configured (missing API key). Set brave_search.api_key in config or BRAVE_SEARCH_API_KEY env."
    query = (query or "").strip()
    if not query:
        return "Please provide a search query."
    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            r = await client.get(
                BRAVE_NEWS_SEARCH_URL,
                params={
                    "q": query,
                    "count": min(max(count, 1), 20),
                    "freshness": freshness,
                },
                headers={"X-Subscription-Token": api_key},
            )
            r.raise_for_status()
            data = r.json()
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 401:
                return "Brave Search API key invalid or unauthorized."
            return f"Brave News API error: {e}"
        except Exception as e:
            return f"News search error: {e}"
    # Response shape: { "news": { "results": [...] } } or { "results": [...] }
    container = data.get("news") or data
    results = container.get("results") or []
    if not results:
        return f"No news found for: {query}"
    lines = []
    for i, hit in enumerate(results[:count], 1):
        title = hit.get("title") or "(no title)"
        url = hit.get("url") or ""
        desc = (hit.get("description") or "").strip()
        age = hit.get("age") or hit.get("published") or ""
        lines.append(f"{i}. {title}\n   {url}")
        if age:
            lines.append(f"   Published: {age}")
        if desc:
            lines.append(f"   {desc}")
    return "\n\n".join(lines)
