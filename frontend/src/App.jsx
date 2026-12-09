import { useState } from "react";
import { AUTHOR, PMA_DESCRIPTION } from "./config.js";
import { fetchWeather, geocode } from "./api.js";
import { describe } from "./weatherCodes.js";
import RecordsPanel from "./RecordsPanel.jsx";

const dayName = (iso) =>
  new Date(iso + "T12:00:00").toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" });

export default function App() {
  const [query, setQuery] = useState("");
  const [unit, setUnit] = useState("celsius");
  const [place, setPlace] = useState(null);
  const [weather, setWeather] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [tab, setTab] = useState("weather");

  const symbol = unit === "celsius" ? "°C" : "°F";

  async function load(p, u = unit) {
    setLoading(true);
    setError("");
    try {
      const w = await fetchWeather(p, u);
      setPlace(p);
      setWeather(w);
    } catch (e) {
      setError(e.message);
      setWeather(null);
    } finally {
      setLoading(false);
    }
  }

  async function onSearch(e) {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      await load(await geocode(query));
    } catch (err) {
      setError(err.message);
      setWeather(null);
      setLoading(false);
    }
  }

  function useMyLocation() {
    if (!navigator.geolocation) {
      setError("Your browser does not support location access. Please type a location instead.");
      return;
    }
    setLoading(true);
    setError("");
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const { latitude, longitude } = pos.coords;
        load({ name: "Your location", latitude, longitude });
      },
      (err) => {
        setLoading(false);
        setError(
          err.code === err.PERMISSION_DENIED
            ? "Location permission was denied. Type a location instead."
            : "Could not determine your location. Type a location instead."
        );
      },
      { timeout: 10000 }
    );
  }

  function changeUnit(u) {
    setUnit(u);
    if (place) load(place, u);
  }

  const cur = weather?.current;
  const now = cur ? describe(cur.weather_code, cur.is_day) : null;

  return (
    <div className="app">
      <header>
        <h1>Weather App</h1>
        <p className="by">by {AUTHOR}</p>
        <nav>
          <button className={tab === "weather" ? "tab on" : "tab"} onClick={() => setTab("weather")}>
            Weather
          </button>
          <button className={tab === "records" ? "tab on" : "tab"} onClick={() => setTab("records")}>
            Saved records
          </button>
        </nav>
      </header>

      {tab === "weather" && (
        <main>
          <form className="search" onSubmit={onSearch}>
            <input
              aria-label="Location"
              placeholder="City, zip code, landmark or lat, lon"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
            <button type="submit" disabled={loading}>Search</button>
            <button type="button" className="secondary" onClick={useMyLocation} disabled={loading}>
              📍 Use my location
            </button>
            <div className="units" role="group" aria-label="Units">
              <button type="button" className={unit === "celsius" ? "on" : ""} onClick={() => changeUnit("celsius")}>°C</button>
              <button type="button" className={unit === "fahrenheit" ? "on" : ""} onClick={() => changeUnit("fahrenheit")}>°F</button>
            </div>
          </form>

          {loading && <p className="status">Loading…</p>}
          {error && <p className="error" role="alert">{error}</p>}

          {!weather && !loading && !error && (
            <p className="status">Search for a place or use your location to see the weather.</p>
          )}

          {weather && !loading && (
            <>
              <section className="card current">
                <h2>{place.name}</h2>
                <div className="now">
                  <span className="big-icon" aria-hidden="true">{now.icon}</span>
                  <div>
                    <div className="temp">{Math.round(cur.temperature_2m)}{symbol}</div>
                    <div>{now.label}</div>
                  </div>
                </div>
                <ul className="details">
                  <li>Feels like <b>{Math.round(cur.apparent_temperature)}{symbol}</b></li>
                  <li>Humidity <b>{cur.relative_humidity_2m}%</b></li>
                  <li>Wind <b>{cur.wind_speed_10m} km/h</b></li>
                </ul>
              </section>

              <section>
                <h2>5-day forecast</h2>
                <div className="forecast">
                  {weather.daily.time.map((d, i) => {
                    const w = describe(weather.daily.weather_code[i]);
                    return (
                      <div className="card day" key={d}>
                        <div className="dname">{dayName(d)}</div>
                        <div className="icon" aria-hidden="true">{w.icon}</div>
                        <div className="label">{w.label}</div>
                        <div>
                          <b>{Math.round(weather.daily.temperature_2m_max[i])}°</b>{" "}
                          <span className="lo">{Math.round(weather.daily.temperature_2m_min[i])}°</span>
                        </div>
                        <div className="rain">💧 {weather.daily.precipitation_sum[i]} mm</div>
                      </div>
                    );
                  })}
                </div>
              </section>
            </>
          )}
        </main>
      )}

      {tab === "records" && <RecordsPanel />}

      <footer>
        <p><b>{AUTHOR}</b></p>
        <p className="about"><b>About PM Accelerator:</b> {PMA_DESCRIPTION}</p>
      </footer>
    </div>
  );
}
