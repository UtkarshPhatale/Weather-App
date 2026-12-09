# Weather App (AI Engineer Intern Assessment)

Built by **Utkarsh Phatale** for PM Accelerator's AI Engineer Intern technical assessment.

I completed **both assessments**:

- **Assessment #1 (Frontend):** React weather app.
- **Assessment #2 (Backend):** FastAPI service with SQLite CRUD, validation, data export and extra API integrations.

No API keys are needed. Weather data comes from the free [Open-Meteo](https://open-meteo.com/) APIs.

## What it does

### Frontend (React + Vite)

- Search by **city, town, zip/postal code, landmark, or `lat, lon`** (Open-Meteo geocoding, with OpenStreetMap Nominatim as a fallback for landmarks).
- **Use my location** button (browser geolocation, with a clear message if permission is denied).
- Current weather: temperature, feels-like, humidity, wind, condition, with day/night-aware icons.
- **5-day forecast** (icon, high/low, precipitation).
- **°C / °F toggle.**
- **Error handling:** unknown place, network failure, denied location permission, and backend offline each show a readable message.
- **Responsive layout** using CSS Grid/Flexbox with tablet (<=760px) and phone (<=480px) breakpoints.
- "Saved records" tab: create, edit and delete records and export them (talks to the backend).
- Footer shows my name and a PM Accelerator description.

The weather view calls the public APIs directly from the browser and works without the backend running. Only the "Saved records" tab needs the backend.

### Backend (FastAPI + SQLite)

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/weather?q=...` or `?lat=..&lon=..` | Current weather + 5-day forecast, plus extras (OpenStreetMap link, Wikipedia summary) |
| POST | `/api/records` | **Create** a record: location + date range -> stores avg/min/max temperature |
| GET | `/api/records`, `/api/records/{id}` | **Read** all or one record |
| PUT | `/api/records/{id}` | **Update** location, dates and/or note (temperatures are re-fetched when location or dates change) |
| DELETE | `/api/records/{id}` | **Delete** a record |
| GET | `/api/export?format=json\|csv\|markdown` | **Export** all records |
| GET | `/api/health` | Health check |

Interactive docs are at `http://localhost:8000/docs`.

**Validation and error handling**

- `end_date` must be on or after `start_date`, and a range can span at most 366 days.
- The location must resolve to a real place (otherwise 404). Fuzzy matching comes from the geocoders, so "Eiffel Tower" or a zip code works.
- Dates must be supported by the weather source: any past range, or recent and near-future ranges from the last 92 days to the next 16 days (otherwise a clear 422).
- Upstream failures return 502 with a friendly message instead of a stack trace.

## Run it

Requires Python 3.10+ and Node 18+.

**Backend**

```bash
pip install -r requirements.txt
cd backend
uvicorn app.main:app --reload --port 8000
```

**Frontend** (in a second terminal)

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. To point the frontend at a different backend URL, set `VITE_API_URL` before `npm run dev`.

**Tests** (backend, offline: upstream calls are mocked)

```bash
cd backend
python -m pytest
```

## Configuration

- `frontend/src/config.js`: author name and the PM Accelerator description shown in the footer.
- `WEATHER_DB` env var: SQLite file path (default `backend/weather.db`).
- `CORS_ORIGINS` env var: comma-separated allowed origins (default is the Vite dev server).
- `WEATHER_CONTACT` env var (optional): an email or URL added to the User-Agent header, as Nominatim and Wikipedia ask clients to identify themselves.

## Project layout

```
backend/app/     main.py (routes), weather.py (API client), db.py (SQLite), schemas.py, export.py
backend/tests/   API tests with mocked upstream calls
frontend/src/    App.jsx, RecordsPanel.jsx, api.js, weatherCodes.js, config.js, styles.css
requirements.txt Python packages
```

## Notes and trade-offs

- SQLite keeps setup to zero. The data layer is isolated in `db.py` so it could be swapped for Postgres.
- There is no authentication, since the brief says row-level security is not required.
- Weather icons are emoji mapped from WMO weather codes, which keeps the app free of image assets.
