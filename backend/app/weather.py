"""Thin client for the free, key-less Open-Meteo APIs (plus Nominatim and Wikipedia).

Every function raises WeatherError with a user-friendly message on upstream failure,
so the API layer can turn it into a clean HTTP error instead of a stack trace.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import date, timedelta

import httpx

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
WIKI_URL = "https://en.wikipedia.org/api/rest_v1/page/summary/"

# Nominatim and Wikipedia ask clients to identify themselves. Optionally set
# WEATHER_CONTACT (an email or URL) in your environment to be a polite API citizen.
_contact = os.environ.get("WEATHER_CONTACT", "")
HEADERS = {"User-Agent": f"weather-assessment-app/1.0 {('(' + _contact + ')') if _contact else ''}".strip()}
TIMEOUT = httpx.Timeout(10.0)
COORD_RE = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*[,;\s]\s*(-?\d+(?:\.\d+)?)\s*$")


class WeatherError(Exception):
    """Upstream problem (network error, bad response)."""


class LocationNotFound(Exception):
    """The place could not be resolved to coordinates."""


@dataclass
class Place:
    name: str
    latitude: float
    longitude: float


def _get(url: str, params: dict | None = None) -> dict | list:
    try:
        r = httpx.get(url, params=params, headers=HEADERS, timeout=TIMEOUT)
        r.raise_for_status()
        return r.json()
    except httpx.HTTPStatusError as e:
        raise WeatherError(f"Weather service returned {e.response.status_code}.") from e
    except httpx.HTTPError as e:
        raise WeatherError("Could not reach the weather service. Try again shortly.") from e
    except ValueError as e:
        raise WeatherError("Weather service sent an unreadable response.") from e


def geocode(query: str) -> Place:
    """Resolve a city, town, zip/postal code, landmark or 'lat,lon' to a Place."""
    query = (query or "").strip()
    if not query:
        raise LocationNotFound("Please enter a location.")

    m = COORD_RE.match(query)
    if m:
        lat, lon = float(m.group(1)), float(m.group(2))
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise LocationNotFound("Coordinates are out of range.")
        return Place(f"{lat:.4f}, {lon:.4f}", lat, lon)

    data = _get(GEOCODE_URL, {"name": query, "count": 1, "language": "en", "format": "json"})
    results = data.get("results") if isinstance(data, dict) else None
    if results:
        r = results[0]
        parts = [r.get("name"), r.get("admin1"), r.get("country")]
        return Place(", ".join(p for p in parts if p), r["latitude"], r["longitude"])

    # Fallback for landmarks and fuzzy matches (e.g. "Eiffel Tower").
    data = _get(NOMINATIM_URL, {"q": query, "format": "json", "limit": 1})
    if isinstance(data, list) and data:
        r = data[0]
        return Place(r.get("display_name", query), float(r["lat"]), float(r["lon"]))

    raise LocationNotFound(f"Could not find a place matching '{query}'.")


def current_and_forecast(place: Place) -> dict:
    data = _get(
        FORECAST_URL,
        {
            "latitude": place.latitude,
            "longitude": place.longitude,
            "current": "temperature_2m,apparent_temperature,relative_humidity_2m,"
            "wind_speed_10m,weather_code,is_day",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum",
            "forecast_days": 5,
            "timezone": "auto",
        },
    )
    if not isinstance(data, dict) or "current" not in data or "daily" not in data:
        raise WeatherError("Weather service sent an unexpected response.")
    return {"current": data["current"], "daily": data["daily"], "units": data.get("current_units", {})}


def range_temperatures(place: Place, start: date, end: date) -> dict:
    """Mean/min/max temperature (deg C) for a date range.

    Past dates (older than ~5 days) come from the archive API; recent and near-future
    dates come from the forecast API (last 92 days to next 16 days).
    """
    today = date.today()
    if end > today + timedelta(days=16):
        raise ValueError("End date can be at most 16 days in the future.")

    if end <= today - timedelta(days=5):
        url = ARCHIVE_URL
    else:
        if start < today - timedelta(days=92):
            raise ValueError(
                "Ranges that include the last 5 days must start within the past 92 days."
            )
        url = FORECAST_URL

    data = _get(
        url,
        {
            "latitude": place.latitude,
            "longitude": place.longitude,
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "daily": "temperature_2m_max,temperature_2m_min,temperature_2m_mean",
            "timezone": "auto",
        },
    )
    daily = data.get("daily") if isinstance(data, dict) else None
    if not daily:
        raise WeatherError("No temperature data returned for that range.")

    def clean(values):
        return [v for v in values if v is not None]

    means, maxes, mins = (clean(daily.get(k, [])) for k in (
        "temperature_2m_mean", "temperature_2m_max", "temperature_2m_min"))
    if not means:
        raise WeatherError("No temperature data available for that range yet.")
    return {
        "avg_temp_c": round(sum(means) / len(means), 1),
        "max_temp_c": round(max(maxes), 1),
        "min_temp_c": round(min(mins), 1),
    }


def extras(place: Place) -> dict:
    """Optional extra integrations: an OpenStreetMap link and a Wikipedia summary."""
    out = {
        "map_url": f"https://www.openstreetmap.org/?mlat={place.latitude}&mlon={place.longitude}"
        f"#map=11/{place.latitude}/{place.longitude}",
        "wikipedia": None,
    }
    title = place.name.split(",")[0].strip().replace(" ", "_")
    try:
        data = _get(WIKI_URL + title)
        if isinstance(data, dict) and data.get("extract"):
            out["wikipedia"] = {
                "title": data.get("title"),
                "extract": data["extract"][:400],
                "url": data.get("content_urls", {}).get("desktop", {}).get("page"),
            }
    except WeatherError:
        pass  # extras are best-effort
    return out
