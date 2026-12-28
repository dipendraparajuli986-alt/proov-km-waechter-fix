"""Tests for FleetPulse's local fleet operations and persistence API."""

import json

import pytest

import fleetpulse_server as server


@pytest.fixture
def isolated_store(tmp_path, monkeypatch):
    sample = tmp_path / "sample.json"
    sample.write_text(
        json.dumps([
            {"id": "VOS-1001", "odometer": 12000, "last_service_km": 0},
            {"id": "VOS-1002", "odometer": 25000},
        ]),
        encoding="utf-8",
    )
    monkeypatch.setattr(server, "DATA_FILE", sample)
    monkeypatch.setattr(server, "STORE_FILE", tmp_path / "fleetpulse_data.json")
    return server.STORE_FILE


def test_fleet_payload_uses_sample_data_and_existing_rules(isolated_store):
    payload = server.fleet_payload()

    assert len(payload["vehicles"]) == 2
    assert payload["rules"]["service_interval_km"] == server.SERVICE_INTERVAL_KM
    assert payload["rules"]["warn_at_percent"] == server.WARN_AT_PERCENT
    assert payload["vehicles"][1]["status"] == "unknown"


def test_add_vehicle_persists_new_vehicle(isolated_store):
    vehicle = server.add_vehicle({"id": "vos-2003", "odometer": 1800})

    assert vehicle == {"id": "VOS-2003", "odometer": 1800}
    assert any(item["id"] == "VOS-2003" for item in server.load_fleet())
    assert isolated_store.exists()


def test_duplicate_vehicle_id_is_rejected(isolated_store):
    with pytest.raises(ValueError, match="already exists"):
        server.add_vehicle({"id": "VOS-1001", "odometer": 100})


@pytest.mark.parametrize(
    "payload",
    [
        {"id": "bad id", "odometer": 10},
        {"id": "VOS-3001", "odometer": -1},
        {"id": "VOS-3001", "odometer": 100, "last_service_km": 101},
        {"id": "VOS-3001", "odometer": True},
        {"id": "VOS-3001", "odometer": 10.5},
    ],
)
def test_invalid_vehicle_data_is_rejected(isolated_store, payload):
    with pytest.raises(ValueError):
        server.add_vehicle(payload)


def test_record_maintenance_updates_service_reading_and_history(isolated_store):
    event = server.record_maintenance("VOS-1002", {"note": "Oil and filter changed"})
    payload = server.fleet_payload()
    vehicle = next(item for item in payload["vehicles"] if item["id"] == "VOS-1002")

    assert event["odometer_km"] == 25000
    assert event["note"] == "Oil and filter changed"
    assert vehicle["last_service_km"] == 25000
    assert vehicle["wear_percent"] == 0
    assert payload["history"] == [event]


def test_maintenance_rejects_unknown_vehicle_and_long_note(isolated_store):
    with pytest.raises(KeyError, match="Vehicle not found"):
        server.record_maintenance("VOS-9999", {})

    with pytest.raises(ValueError, match="240 characters"):
        server.record_maintenance("VOS-1001", {"note": "x" * 241})


def test_store_survives_a_reload(isolated_store):
    server.add_vehicle({"id": "VOS-3003", "odometer": 300})
    reloaded = server.fleet_payload()

    assert any(vehicle["id"] == "VOS-3003" for vehicle in reloaded["vehicles"])



def test_historical_analytics_returns_relative_rankings(isolated_store, tmp_path, monkeypatch):
    history = tmp_path / "history.csv"
    history.write_text(
        "car_id,km_since_service,avg_daily_km,load_factor,broke_down\\n"
        "VOS-A,1000,20,0.2,0\\n"
        "VOS-B,9000,100,0.8,1\\n"
        "VOS-C,5000,60,0.5,0\\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(server, "HISTORY_FILE", history)

    result = server.analytics_payload()

    assert result["sample_size"] == 3
    assert result["historical_breakdowns"] == 1
    assert result["highest_risk"][0]["vehicle_id"] == "VOS-B"
    assert result["highest_risk"][0]["risk_score"] == 100.0
    assert "not a calibrated probability" in result["interpretation"]


def test_historical_analytics_rejects_missing_columns(isolated_store, tmp_path, monkeypatch):
    history = tmp_path / "invalid.csv"
    history.write_text("car_id,km_since_service\\nVOS-A,1000\\n", encoding="utf-8")
    monkeypatch.setattr(server, "HISTORY_FILE", history)

    with pytest.raises(ValueError, match="missing required"):
        server.analytics_payload()


def test_http_api_supports_vehicle_and_maintenance_workflow(isolated_store):
    import threading
    from http.server import ThreadingHTTPServer
    from urllib.request import Request, urlopen

    http_server = ThreadingHTTPServer(("127.0.0.1", 0), server.FleetPulseHandler)
    worker = threading.Thread(target=http_server.serve_forever, daemon=True)
    worker.start()
    base_url = f"http://127.0.0.1:{http_server.server_port}"

    def post(path, payload):
        request = Request(
            base_url + path,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request) as response:
            return response.status, json.load(response)

    try:
        with urlopen(base_url + "/api/health") as response:
            assert json.load(response)["status"] == "ok"

        status, added = post("/api/vehicles", {"id": "VOS-7007", "odometer": 700})
        assert status == 201
        assert added["vehicle"]["id"] == "VOS-7007"

        status, recorded = post(
            "/api/vehicles/VOS-7007/maintenance",
            {"note": "Scheduled inspection"},
        )
        assert status == 201
        assert recorded["event"]["odometer_km"] == 700

        with urlopen(base_url + "/api/fleet") as response:
            fleet = json.load(response)
        vehicle = next(item for item in fleet["vehicles"] if item["id"] == "VOS-7007")
        assert vehicle["wear_percent"] == 0
        assert fleet["history"][0]["note"] == "Scheduled inspection"
    finally:
        http_server.shutdown()
        worker.join(timeout=2)
        http_server.server_close()
