"""Weather tools for minobot using Open-Meteo API (free, no key)."""

import httpx

# WMO weather codes (subset) for readable descriptions
WEATHER_CODES = {
    0: "Clear",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Foggy",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Drizzle",
    55: "Dense drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    71: "Slight snow",
    73: "Moderate snow",
    75: "Heavy snow",
    80: "Slight rain showers",
    81: "Rain showers",
    82: "Violent rain showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}


async def get_weather(location: str) -> str:
    """
    Get current weather for a location (city name, e.g. London, New York, Tokyo).
    Uses Open-Meteo for geocoding and forecast; no API key required.
    """
    location = (location or "").strip()
    if not location:
        return "Please provide a location (e.g. city name)."
    async with httpx.AsyncClient(timeout=15.0) as client:
        # Geocode location to lat/lon
        geo_url = "https://geocoding-api.open-meteo.com/v1/search"
        try:
            r = await client.get(geo_url, params={"name": location, "count": 1})
            r.raise_for_status()
            data = r.json()
        except httpx.HTTPError as e:
            return f"Could not find location: {e}"
        except Exception as e:
            return f"Error: {e}"
        results = data.get("results") or []
        if not results:
            return f"No location found for '{location}'. Try a city name (e.g. London, New York)."
        first = results[0]
        lat = first["latitude"]
        lon = first["longitude"]
        name = first.get("name", location)
        admin1 = first.get("admin1")  # state/region
        country = first.get("country", "")
        label = f"{name}"
        if admin1:
            label += f", {admin1}"
        if country:
            label += f", {country}"

        # Fetch current weather
        forecast_url = "https://api.open-meteo.com/v1/forecast"
        try:
            r = await client.get(
                forecast_url,
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "current": "temperature_2m,relative_humidity_2m,weather_code,wind_speed_10m",
                },
            )
            r.raise_for_status()
            data = r.json()
        except httpx.HTTPError as e:
            return f"Weather API error: {e}"
        except Exception as e:
            return f"Error: {e}"
        cur = data.get("current") or {}
        temp = cur.get("temperature_2m")
        unit = data.get("current_units", {}).get("temperature_2m", "°C")
        humidity = cur.get("relative_humidity_2m")
        code = cur.get("weather_code", 0)
        wind = cur.get("wind_speed_10m")
        wind_unit = data.get("current_units", {}).get("wind_speed_10m", "km/h")
        desc = WEATHER_CODES.get(code, f"Code {code}")
        parts = [f"Weather in {label}:", f"{desc}.", f"Temperature: {temp} {unit}."]
        if humidity is not None:
            parts.append(f"Humidity: {humidity}%.")
        if wind is not None:
            parts.append(f"Wind: {wind} {wind_unit}.")
        return " ".join(parts)
