"""NewsAPI.org tools for minibot."""

import httpx

NEWSAPI_EVERYTHING_URL = "https://newsapi.org/v2/everything"
NEWSAPI_TOP_HEADLINES_URL = "https://newsapi.org/v2/top-headlines"


async def newsapi_search(api_key: str, query: str, page_size: int = 5) -> str:
    """
    Search news articles via NewsAPI.org (everything endpoint).
    Returns titles, sources, URLs, and descriptions.
    """
    if not (api_key or "").strip():
        return "NewsAPI.org is not configured (missing API key). Set newsapi.api_key in config or NEWSAPI_API_KEY env."
    query = (query or "").strip()
    if not query:
        return "Please provide a search query."
    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            r = await client.get(
                NEWSAPI_EVERYTHING_URL,
                params={
                    "q": query,
                    "apiKey": api_key,
                    "pageSize": min(max(page_size, 1), 20),
                    "sortBy": "publishedAt",
                },
            )
            r.raise_for_status()
            data = r.json()
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 401:
                return "NewsAPI.org API key invalid or unauthorized."
            body = e.response.text
            if "rateLimited" in body or e.response.status_code == 429:
                return "NewsAPI.org rate limit reached (free tier has limits). Try again later."
            return f"NewsAPI.org error: {e}"
        except Exception as e:
            return f"News search error: {e}"
    if data.get("status") != "ok":
        return data.get("message", "NewsAPI returned an error.")
    articles = data.get("articles") or []
    if not articles:
        return f"No articles found for: {query}"
    lines = []
    for i, art in enumerate(articles[:page_size], 1):
        title = (art.get("title") or "").strip() or "(no title)"
        url = art.get("url") or ""
        source = (art.get("source") or {}).get("name") or ""
        desc = (art.get("description") or "").strip()
        published = (art.get("publishedAt") or "")[:10]
        line = f"{i}. {title}"
        if source:
            line += f" ({source})"
        line += f"\n   {url}"
        if published:
            line += f"\n   Published: {published}"
        if desc:
            line += f"\n   {desc}"
        lines.append(line)
    return "\n\n".join(lines)


async def newsapi_top_headlines(
    api_key: str,
    country: str = "us",
    category: str = "",
    page_size: int = 5,
) -> str:
    """
    Get top headlines from NewsAPI.org. country: 2-letter code (e.g. us, gb).
    category: business, entertainment, general, health, science, sports, technology (optional).
    """
    if not (api_key or "").strip():
        return "NewsAPI.org is not configured (missing API key)."
    async with httpx.AsyncClient(timeout=15.0) as client:
        params = {"apiKey": api_key, "pageSize": min(max(page_size, 1), 20)}
        if country:
            params["country"] = country[:2].lower()
        if category:
            params["category"] = category.lower()
        try:
            r = await client.get(NEWSAPI_TOP_HEADLINES_URL, params=params)
            r.raise_for_status()
            data = r.json()
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 401:
                return "NewsAPI.org API key invalid or unauthorized."
            return f"NewsAPI.org error: {e}"
        except Exception as e:
            return f"Headlines error: {e}"
    if data.get("status") != "ok":
        return data.get("message", "NewsAPI returned an error.")
    articles = data.get("articles") or []
    if not articles:
        return "No headlines available."
    lines = []
    for i, art in enumerate(articles[:page_size], 1):
        title = (art.get("title") or "").strip() or "(no title)"
        url = art.get("url") or ""
        source = (art.get("source") or {}).get("name") or ""
        line = f"{i}. {title}"
        if source:
            line += f" ({source})"
        line += f"\n   {url}"
        lines.append(line)
    return "\n\n".join(lines)
