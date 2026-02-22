"""Alpha Vantage API tools for minibot (stock quotes, symbol search)."""

import httpx

ALPHAVANTAGE_BASE = "https://www.alphavantage.co/query"


async def alphavantage_quote(api_key: str, symbol: str) -> str:
    """
    Get real-time global quote for a stock symbol via Alpha Vantage (price, open, high, low, volume).
    """
    if not (api_key or "").strip():
        return "Alpha Vantage is not configured (missing API key). Set alphavantage.api_key in config or ALPHAVANTAGE_API_KEY env."
    symbol = (symbol or "").strip().upper()
    if not symbol:
        return "Please provide a stock symbol (e.g. AAPL, IBM)."
    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            r = await client.get(
                ALPHAVANTAGE_BASE,
                params={
                    "function": "GLOBAL_QUOTE",
                    "symbol": symbol,
                    "apikey": api_key,
                },
            )
            r.raise_for_status()
            data = r.json()
        except httpx.HTTPStatusError as e:
            return f"Alpha Vantage API error: {e}"
        except Exception as e:
            return f"Quote error: {e}"
    note = data.get("Note") or data.get("Information")
    if note:
        return f"Alpha Vantage: {note}"  # e.g. rate limit message
    gq = data.get("Global Quote") or {}
    if not gq:
        return f"No quote data for {symbol}."
    # Keys are like "01. symbol", "05. price", etc.
    price = gq.get("05. price", "")
    open_ = gq.get("02. open", "")
    high = gq.get("03. high", "")
    low = gq.get("04. low", "")
    volume = gq.get("06. volume", "")
    change = gq.get("09. change", "")
    change_pct = gq.get("10. change percent", "")
    latest_day = gq.get("07. latest trading day", "")
    parts = [f"{symbol}: Price {price}"]
    if open_:
        parts.append(f"Open {open_}")
    if high:
        parts.append(f"High {high}")
    if low:
        parts.append(f"Low {low}")
    if volume:
        parts.append(f"Volume {volume}")
    if change or change_pct:
        parts.append(f"Change {change} ({change_pct})")
    if latest_day:
        parts.append(f"Latest trading day: {latest_day}")
    return ". ".join(parts)


async def alphavantage_symbol_search(api_key: str, keywords: str) -> str:
    """
    Search for stock symbols and company names via Alpha Vantage.
    """
    if not (api_key or "").strip():
        return "Alpha Vantage is not configured (missing API key)."
    keywords = (keywords or "").strip()
    if not keywords:
        return "Please provide search keywords (e.g. company name or ticker)."
    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            r = await client.get(
                ALPHAVANTAGE_BASE,
                params={
                    "function": "SYMBOL_SEARCH",
                    "keywords": keywords,
                    "apikey": api_key,
                },
            )
            r.raise_for_status()
            data = r.json()
        except httpx.HTTPStatusError as e:
            return f"Alpha Vantage API error: {e}"
        except Exception as e:
            return f"Search error: {e}"
    note = data.get("Note") or data.get("Information")
    if note:
        return f"Alpha Vantage: {note}"
    matches = data.get("bestMatches") or []
    if not matches:
        return f"No matches for '{keywords}'."
    lines = []
    for m in matches[:10]:
        sym = m.get("1. symbol", "")
        name = m.get("2. name", "")
        region = m.get("4. region", "")
        if sym:
            lines.append(f"{sym}: {name}" + (f" ({region})" if region else ""))
    return "\n".join(lines)
