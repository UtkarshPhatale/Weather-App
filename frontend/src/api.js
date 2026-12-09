import { API_URL } from "./config.js";

const COORD_RE = /^\s*(-?\d+(?:\.\d+)?)\s*[,;\s]\s*(-?\d+(?:\.\d+)?)\s*$/;

async function getJson(url) {
  let res;
  try {
    res = await fetch(url);
  } catch {
    throw new Error("Network error: could not reach the service. Check your connection.");
  }
  if (!res.ok) throw new Error(`Service returned an error (${res.status}).`);
  return res.json();
}

/** Resolve city / town / zip / landmark / "lat,lon" to {name, latitude, longitude}. */
export async function geocode(query) {
  const q = query.trim();
  if (!q) throw new Error("Please enter a location.");

  const m = q.match(COORD_RE);
  if (m) {
    const latitude = Number(m[1]);
    const longitude = Number(m[2]);
    if (Math.abs(latitude) > 90 || Math.abs(longitude) > 180) {
      throw new Error("Coordinates are out of range.");
    }
    return { name: `${latitude.toFixed(4)}, ${longitude.toFixed(4)}`, latitude, longitude };
  }

  // 1) Open-Meteo handles cities, towns and postal codes.
  const geo = await getJson(
    `https://geocoding-api.open-meteo.com/v1/search?name=${encodeURIComponent(q)}&count=1&language=en&format=json`
  );
  if (geo.results?.length) {
    const r = geo.results[0];
    return {
      name: [r.name, r.admin1, r.country].filter(Boolean).join(", "),
      latitude: r.latitude,
      longitude: r.longitude,
    };
  }

  // 2) OpenStreetMap Nominatim as a fallback for landmarks and fuzzy names.
  const osm = await getJson(
    `https://nominatim.openstreetmap.org/search?q=${encodeURIComponent(q)}&format=json&limit=1`
  );
  if (osm.length) {
    return { name: osm[0].display_name, latitude: Number(osm[0].lat), longitude: Number(osm[0].lon) };
  }
  throw new Error(`Couldn't find "${q}". Try a city, zip code, landmark or "lat, lon".`);
}

/** Current weather + 5-day forecast from Open-Meteo. unit: "celsius" | "fahrenheit". */
export async function fetchWeather({ latitude, longitude }, unit = "celsius") {
  const params = new URLSearchParams({
    latitude,
    longitude,
    current: "temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,weather_code,is_day",
    daily: "weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum",
    forecast_days: "5",
    timezone: "auto",
    temperature_unit: unit,
  });
  const data = await getJson(`https://api.open-meteo.com/v1/forecast?${params}`);
  if (!data.current || !data.daily) throw new Error("Weather service sent an unexpected response.");
  return data;
}

// ---- Backend (CRUD + export). Optional: the weather view works without it. ----

async function backend(path, options) {
  let res;
  try {
    res = await fetch(`${API_URL}${path}`, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
  } catch {
    throw new Error(`Backend not reachable at ${API_URL}. Start it with: uvicorn app.main:app`);
  }
  if (res.status === 204) return null;
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const d = body.detail;
    const msg = Array.isArray(d) ? d.map((e) => e.msg).join("; ") : d;
    throw new Error(msg || `Request failed (${res.status}).`);
  }
  return body;
}

export const listRecords = () => backend("/api/records");
export const createRecord = (data) => backend("/api/records", { method: "POST", body: JSON.stringify(data) });
export const updateRecord = (id, data) =>
  backend(`/api/records/${id}`, { method: "PUT", body: JSON.stringify(data) });
export const deleteRecord = (id) => backend(`/api/records/${id}`, { method: "DELETE" });
export const exportUrl = (format) => `${API_URL}/api/export?format=${format}`;
