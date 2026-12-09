"""API tests. All upstream weather calls are faked, so these run offline."""
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app import main, weather


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("WEATHER_DB", str(tmp_path / "test.db"))

    places = {"paris": weather.Place("Paris, Ile-de-France, France", 48.85, 2.35),
              "tokyo": weather.Place("Tokyo, Japan", 35.68, 139.69)}

    def fake_geocode(q):
        place = places.get((q or "").strip().lower())
        if not place:
            raise weather.LocationNotFound(f"Could not find a place matching '{q}'.")
        return place

    def fake_range(place, start, end):
        days = (end - start).days + 1
        return {"avg_temp_c": 10.0 + days, "min_temp_c": 5.0, "max_temp_c": 15.0}

    monkeypatch.setattr(main.weather, "geocode", fake_geocode)
    monkeypatch.setattr(main.weather, "range_temperatures", fake_range)
    monkeypatch.setattr(main.weather, "extras", lambda p: {"map_url": "http://map", "wikipedia": None})
    monkeypatch.setattr(
        main.weather, "current_and_forecast",
        lambda p: {"current": {"temperature_2m": 12.3, "weather_code": 1},
                   "daily": {"time": ["2026-12-07"], "weather_code": [1],
                             "temperature_2m_max": [14], "temperature_2m_min": [7],
                             "precipitation_sum": [0.0]},
                   "units": {"temperature_2m": "C"}},
    )
    with TestClient(main.app) as c:
        yield c


def payload(**kw):
    base = {"location": "Paris", "start_date": "2026-01-01", "end_date": "2026-01-03", "note": "trip"}
    base.update(kw)
    return base


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_weather_by_query_and_coords(client):
    r = client.get("/api/weather", params={"q": "Paris"})
    assert r.status_code == 200
    body = r.json()
    assert body["location"]["name"].startswith("Paris")
    assert body["current"]["temperature_2m"] == 12.3
    assert body["extras"]["map_url"]
    assert client.get("/api/weather", params={"lat": 1, "lon": 2}).status_code == 200


def test_weather_needs_input_and_unknown_city(client):
    assert client.get("/api/weather").status_code == 422
    assert client.get("/api/weather", params={"q": "Atlantis"}).status_code == 404


def test_create_read_list(client):
    r = client.post("/api/records", json=payload())
    assert r.status_code == 201
    rec = r.json()
    assert rec["location"] == "Paris, Ile-de-France, France"
    assert rec["avg_temp_c"] == 13.0  # fake: 10 + 3 days
    assert client.get(f"/api/records/{rec['id']}").json()["note"] == "trip"
    assert len(client.get("/api/records").json()) == 1


def test_create_validation(client):
    assert client.post("/api/records", json=payload(end_date="2025-12-31")).status_code == 422
    assert client.post("/api/records", json=payload(start_date="2020-01-01", end_date="2025-01-01")).status_code == 422
    assert client.post("/api/records", json=payload(location="")).status_code == 422
    assert client.post("/api/records", json=payload(location="Atlantis")).status_code == 404


def test_update_note_only_does_not_refetch(client, monkeypatch):
    rec = client.post("/api/records", json=payload()).json()
    monkeypatch.setattr(main.weather, "range_temperatures",
                        lambda *a: (_ for _ in ()).throw(AssertionError("should not refetch")))
    r = client.put(f"/api/records/{rec['id']}", json={"note": "updated"})
    assert r.status_code == 200 and r.json()["note"] == "updated"


def test_update_dates_refetches_temperature(client):
    rec = client.post("/api/records", json=payload()).json()
    r = client.put(f"/api/records/{rec['id']}", json={"end_date": "2026-01-10"})
    assert r.status_code == 200
    assert r.json()["avg_temp_c"] == 20.0  # 10 days


def test_update_location_and_bad_inputs(client):
    rec = client.post("/api/records", json=payload()).json()
    r = client.put(f"/api/records/{rec['id']}", json={"location": "Tokyo"})
    assert r.json()["location"] == "Tokyo, Japan"
    assert client.put(f"/api/records/{rec['id']}", json={}).status_code == 422
    assert client.put(f"/api/records/{rec['id']}", json={"end_date": "2025-01-01"}).status_code == 422
    assert client.put("/api/records/999", json={"note": "x"}).status_code == 404


def test_delete(client):
    rec = client.post("/api/records", json=payload()).json()
    assert client.delete(f"/api/records/{rec['id']}").status_code == 204
    assert client.get(f"/api/records/{rec['id']}").status_code == 404
    assert client.delete(f"/api/records/{rec['id']}").status_code == 404


def test_export_formats(client):
    client.post("/api/records", json=payload(note="a|b"))
    j = client.get("/api/export", params={"format": "json"})
    assert j.headers["content-type"].startswith("application/json")
    assert j.json()[0]["location"].startswith("Paris")
    c = client.get("/api/export", params={"format": "csv"})
    assert c.text.splitlines()[0].startswith("id,location")
    m = client.get("/api/export", params={"format": "markdown"})
    assert "a\\|b" in m.text and m.text.startswith("| id |")
    assert "weather_records.md" in m.headers["content-disposition"]
    assert client.get("/api/export", params={"format": "xml"}).status_code == 422


def test_range_rules_in_weather_module():
    place = weather.Place("X", 0, 0)
    far = date.today() + timedelta(days=40)
    with pytest.raises(ValueError):
        weather.range_temperatures(place, far, far)
    recent_start = date.today() - timedelta(days=200)
    with pytest.raises(ValueError):
        weather.range_temperatures(place, recent_start, date.today())


def test_coordinate_input_parsing():
    p = weather.geocode("34.05, -118.24")
    assert (p.latitude, p.longitude) == (34.05, -118.24)
    with pytest.raises(weather.LocationNotFound):
        weather.geocode("95, 10")
