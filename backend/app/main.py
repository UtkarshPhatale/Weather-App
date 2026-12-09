"""Weather app backend: location weather lookup plus CRUD over stored date-range records."""
from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from . import db, export, weather
from .schemas import Record, RecordCreate, RecordUpdate

AUTHOR = "Utkarsh Phatale"


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="Weather Records API", version="1.0.0", lifespan=lifespan)

origins = os.environ.get("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"])


def _resolve(location: str) -> weather.Place:
    """Geocode, turning weather-layer errors into proper HTTP errors."""
    try:
        return weather.geocode(location)
    except weather.LocationNotFound as e:
        raise HTTPException(404, str(e))
    except weather.WeatherError as e:
        raise HTTPException(502, str(e))


def _temps(place: weather.Place, start, end) -> dict:
    try:
        return weather.range_temperatures(place, start, end)
    except ValueError as e:
        raise HTTPException(422, str(e))
    except weather.WeatherError as e:
        raise HTTPException(502, str(e))


@app.get("/api/health")
def health():
    return {"status": "ok", "author": AUTHOR}


@app.get("/api/weather")
def get_weather(
    q: str | None = Query(None, description="City, town, zip/postal code, landmark or 'lat,lon'"),
    lat: float | None = Query(None, ge=-90, le=90),
    lon: float | None = Query(None, ge=-180, le=180),
):
    """Current weather and a 5-day forecast, plus a map link and a Wikipedia summary."""
    if lat is not None and lon is not None:
        place = weather.Place(f"{lat:.4f}, {lon:.4f}", lat, lon)
    elif q:
        place = _resolve(q)
    else:
        raise HTTPException(422, "Provide either 'q' or both 'lat' and 'lon'.")

    try:
        data = weather.current_and_forecast(place)
    except weather.WeatherError as e:
        raise HTTPException(502, str(e))

    return {
        "location": {"name": place.name, "latitude": place.latitude, "longitude": place.longitude},
        **data,
        "extras": weather.extras(place),
    }


# ---- CRUD -------------------------------------------------------------------

@app.post("/api/records", response_model=Record, status_code=201)
def create_record(body: RecordCreate):
    place = _resolve(body.location)
    temps = _temps(place, body.start_date, body.end_date)
    return db.create(
        {
            "location": place.name,
            "latitude": place.latitude,
            "longitude": place.longitude,
            "start_date": body.start_date.isoformat(),
            "end_date": body.end_date.isoformat(),
            "note": body.note,
            **temps,
        }
    )


@app.get("/api/records", response_model=list[Record])
def list_records():
    return db.list_all()


@app.get("/api/records/{record_id}", response_model=Record)
def read_record(record_id: int):
    row = db.get(record_id)
    if not row:
        raise HTTPException(404, "Record not found.")
    return row


@app.put("/api/records/{record_id}", response_model=Record)
def update_record(record_id: int, body: RecordUpdate):
    row = db.get(record_id)
    if not row:
        raise HTTPException(404, "Record not found.")

    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(422, "No fields to update.")

    from datetime import date as _date

    start = body.start_date or _date.fromisoformat(row["start_date"])
    end = body.end_date or _date.fromisoformat(row["end_date"])
    if end < start:
        raise HTTPException(422, "end_date must be on or after start_date.")

    fields: dict = {}
    if "note" in changes:
        fields["note"] = body.note

    needs_refetch = any(k in changes for k in ("location", "start_date", "end_date"))
    if needs_refetch:
        if body.location:
            place = _resolve(body.location)
            fields.update(location=place.name, latitude=place.latitude, longitude=place.longitude)
        else:
            place = weather.Place(row["location"], row["latitude"], row["longitude"])
        fields.update(start_date=start.isoformat(), end_date=end.isoformat())
        fields.update(_temps(place, start, end))

    return db.update(record_id, fields)


@app.delete("/api/records/{record_id}", status_code=204)
def delete_record(record_id: int):
    if not db.delete(record_id):
        raise HTTPException(404, "Record not found.")
    return Response(status_code=204)


# ---- Export -----------------------------------------------------------------

@app.get("/api/export")
def export_records(format: str = Query("json", description="json, csv or markdown")):
    fmt = format.lower()
    try:
        body, media_type = export.render(db.list_all(), fmt)
    except ValueError as e:
        raise HTTPException(422, str(e))
    ext = "md" if fmt == "markdown" else fmt
    return Response(
        content=body,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="weather_records.{ext}"'},
    )
