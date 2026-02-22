"""FRED (Federal Reserve Economic Data) API tools for minibot."""

import httpx

FRED_BASE = "https://api.stlouisfed.org/fred"


async def fred_series_observations(api_key: str, series_id: str, limit: int = 10) -> str:
    """
    Get latest observations (data points) for a FRED economic series (e.g. GDP, UNRATE, FEDFUNDS).
    """
    if not (api_key or "").strip():
        return "FRED is not configured (missing API key). Set fred.api_key in config or FRED_API_KEY env."
    series_id = (series_id or "").strip().upper()
    if not series_id:
        return "Please provide a series ID (e.g. GDP, UNRATE, CPIAUCSL). Use fred_series_search to find IDs."
    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            r = await client.get(
                f"{FRED_BASE}/series/observations",
                params={
                    "series_id": series_id,
                    "api_key": api_key,
                    "file_type": "json",
                    "sort_order": "desc",
                    "limit": min(max(limit, 1), 100),
                },
            )
            r.raise_for_status()
            data = r.json()
        except httpx.HTTPStatusError as e:
            return f"FRED API error: {e}"
        except Exception as e:
            return f"FRED error: {e}"
    obs = data.get("observations") or []
    if not obs:
        return f"No observations for series {series_id}. Check the series ID (e.g. use fred_series_search)."
    lines = [f"Series {series_id} (latest {len(obs)} observations):"]
    for o in obs:
        date = o.get("date", "")
        value = o.get("value", "")
        if value == ".":
            continue
        lines.append(f"  {date}: {value}")
    return "\n".join(lines)


async def fred_series_search(api_key: str, search_text: str) -> str:
    """
    Search FRED for economic data series by keyword (e.g. GDP, unemployment, inflation).
    Returns matching series IDs and titles so the user can then request observations.
    """
    if not (api_key or "").strip():
        return "FRED is not configured (missing API key). Set fred.api_key in config or FRED_API_KEY env."
    search_text = (search_text or "").strip()
    if not search_text:
        return "Please provide search keywords (e.g. GDP, unemployment, federal funds rate)."
    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            r = await client.get(
                f"{FRED_BASE}/series/search",
                params={
                    "search_text": search_text,
                    "api_key": api_key,
                    "file_type": "json",
                },
            )
            r.raise_for_status()
            data = r.json()
        except httpx.HTTPStatusError as e:
            return f"FRED API error: {e}"
        except Exception as e:
            return f"FRED search error: {e}"
    err = data.get("error_message")
    if err:
        return f"FRED: {err}"
    series_list = data.get("seriess") or []
    if not series_list:
        return f"No series found for '{search_text}'."
    lines = [f"FRED series matching '{search_text}':"]
    for s in series_list[:15]:
        sid = s.get("id", "")
        title = (s.get("title") or "").strip()
        freq = s.get("frequency", "")
        if sid:
            lines.append(f"  {sid}: {title}" + (f" ({freq})" if freq else ""))
    return "\n".join(lines)
