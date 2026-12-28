"""Local web server and JSON API for the FleetPulse dashboard.

Run with: python3 fleetpulse_server.py
FleetPulse stores local demo edits in fleetpulse_data.json and keeps the
original KM-Waechter maintenance rules as the single source of truth.
"""

from __future__ import annotations

import csv
import json
import mimetypes
import re
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import RLock
from typing import Any
from urllib.parse import unquote, urlsplit

from fleet_report import car_wear, fleet_summary
from km_wachter import SERVICE_INTERVAL_KM, WARN_AT_PERCENT, needs_service

HOST = "127.0.0.1"
PORT = 8000
DATA_FILE = Path(__file__).with_name("fleet_sample.json")
STORE_FILE = Path(__file__).with_name("fleetpulse_data.json")
HISTORY_FILE = Path(__file__).with_name("fleet_history.csv")
WEB_DIR = Path(__file__).with_name("web")
DATA_LOCK = RLock()
STATIC_FILES = {
    "/": WEB_DIR / "index.html",
    "/styles.css": WEB_DIR / "styles.css",
    "/app.js": WEB_DIR / "app.js",
}


def _read_store() -> dict[str, Any]:
    """Read persisted demo data, falling back to the original sample fleet."""
    if not STORE_FILE.exists():
        with DATA_FILE.open(encoding="utf-8") as fleet_file:
            vehicles = json.load(fleet_file)
        if not isinstance(vehicles, list):
            raise ValueError("fleet_sample.json must contain a JSON list")
        return {"vehicles": vehicles, "history": []}
    with STORE_FILE.open(encoding="utf-8") as store_file:
        store = json.load(store_file)
    if not isinstance(store, dict) or not isinstance(store.get("vehicles"), list):
        raise ValueError("fleetpulse_data.json has an invalid structure")
    if not isinstance(store.get("history", []), list):
        raise ValueError("fleetpulse_data.json history must be a list")
    store.setdefault("history", [])
    return store


def _write_store(store: dict[str, Any]) -> None:
    """Atomically persist local demo data."""
    temporary = STORE_FILE.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(store, indent=2) + "\n", encoding="utf-8")
    temporary.replace(STORE_FILE)


def load_fleet() -> list[dict[str, Any]]:
    """Load the current local demo fleet."""
    with DATA_LOCK:
        return _read_store()["vehicles"]


def validate_vehicle(payload: Any) -> dict[str, Any]:
    """Validate and normalize a new vehicle record."""
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object")
    vehicle_id = str(payload.get("id", "")).strip().upper()
    if not re.fullmatch(r"[A-Z0-9-]{2,24}", vehicle_id):
        raise ValueError("Vehicle ID must be 2–24 letters, numbers, or hyphens")
    odometer = payload.get("odometer")
    last_service = payload.get("last_service_km")
    if isinstance(odometer, bool) or not isinstance(odometer, int) or odometer < 0:
        raise ValueError("Odometer must be a non-negative whole number")
    if last_service is not None and (
        isinstance(last_service, bool)
        or not isinstance(last_service, int)
        or last_service < 0
        or last_service > odometer
    ):
        raise ValueError("Last service reading must be between 0 and the odometer")
    result = {"id": vehicle_id, "odometer": odometer}
    if last_service is not None:
        result["last_service_km"] = last_service
    return result


def add_vehicle(payload: Any) -> dict[str, Any]:
    """Add a vehicle to the local fleet without changing maintenance policy."""
    vehicle = validate_vehicle(payload)
    with DATA_LOCK:
        store = _read_store()
        if any(str(item.get("id", "")).upper() == vehicle["id"] for item in store["vehicles"]):
            raise ValueError("A vehicle with this ID already exists")
        store["vehicles"].append(vehicle)
        _write_store(store)
    return vehicle


def record_maintenance(vehicle_id: str, payload: Any) -> dict[str, Any]:
    """Record completed maintenance at the vehicle's current odometer reading."""
    if payload is not None and not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object")
    note = str((payload or {}).get("note", "")).strip()
    if len(note) > 240:
        raise ValueError("Maintenance note must be 240 characters or fewer")
    with DATA_LOCK:
        store = _read_store()
        vehicle = next(
            (item for item in store["vehicles"] if str(item.get("id", "")).upper() == vehicle_id.upper()),
            None,
        )
        if vehicle is None:
            raise KeyError("Vehicle not found")
        event = {
            "vehicle_id": vehicle["id"],
            "date": date.today().isoformat(),
            "odometer_km": vehicle["odometer"],
            "note": note,
        }
        vehicle["last_service_km"] = vehicle["odometer"]
        store["history"].append(event)
        _write_store(store)
    return event


def fleet_payload() -> dict[str, Any]:
    """Build dashboard-ready vehicle data using the real KM-Waechter logic."""
    with DATA_LOCK:
        store = _read_store()
        fleet = store["vehicles"]
        history = store["history"]
    vehicles = []

    for car in fleet:
        wear = car_wear(car)
        due = needs_service(car)
        last_service = car.get("last_service_km")
        distance_since_service = (
            car["odometer"] - last_service
            if isinstance(last_service, int)
            else None
        )
        remaining = (
            max(0, SERVICE_INTERVAL_KM - distance_since_service)
            if distance_since_service is not None
            else None
        )
        status = "unknown" if wear is None else "due" if due else "healthy"
        vehicles.append({
            "id": str(car["id"]),
            "odometer": car["odometer"],
            "last_service_km": last_service,
            "distance_since_service": distance_since_service,
            "wear_percent": round(wear, 1) if wear is not None else None,
            "remaining_km": remaining,
            "service_due": due,
            "status": status,
        })

    return {
        "vehicles": vehicles,
        "summary": fleet_summary(fleet),
        "history": history,
        "rules": {
            "service_interval_km": SERVICE_INTERVAL_KM,
            "warn_at_percent": WARN_AT_PERCENT,
        },
    }


def analytics_payload() -> dict[str, Any]:
    """Return transparent relative risk rankings from the labelled history dataset."""
    with HISTORY_FILE.open(encoding="utf-8", newline="") as history_file:
        rows = list(csv.DictReader(history_file))
    required = {"car_id", "km_since_service", "avg_daily_km", "load_factor", "broke_down"}
    if not rows or not required.issubset(rows[0]):
        raise ValueError("fleet_history.csv is missing required analytics columns")

    factors = ("km_since_service", "avg_daily_km", "load_factor")
    numeric_rows = []
    for row in rows:
        try:
            numeric_rows.append({
                "car_id": row["car_id"],
                **{factor: float(row[factor]) for factor in factors},
                "broke_down": int(row["broke_down"]),
            })
        except (TypeError, ValueError) as error:
            raise ValueError("fleet_history.csv contains invalid analytics values") from error

    ranked_values: dict[str, list[float]] = {}
    for factor in factors:
        values = sorted(item[factor] for item in numeric_rows)
        count = len(values)
        ranked_values[factor] = [
            (sum(value < current for value in values)
             + (sum(value == current for value in values) + 1) / 2) / count
            for current in [item[factor] for item in numeric_rows]
        ]

    ranked = []
    for index, item in enumerate(numeric_rows):
        score = (
            0.50 * ranked_values["km_since_service"][index]
            + 0.30 * ranked_values["avg_daily_km"][index]
            + 0.20 * ranked_values["load_factor"][index]
        ) * 100
        ranked.append({
            "vehicle_id": item["car_id"],
            "risk_score": round(score, 1),
            "km_since_service": round(item["km_since_service"]),
            "avg_daily_km": round(item["avg_daily_km"]),
            "load_factor": round(item["load_factor"], 2),
            "historical_breakdown": bool(item["broke_down"]),
        })

    ranked.sort(key=lambda item: item["risk_score"], reverse=True)
    return {
        "sample_size": len(ranked),
        "historical_breakdowns": sum(item["historical_breakdown"] for item in ranked),
        "method": "Weighted percentile rank: service distance 50%, daily usage 30%, load factor 20%.",
        "interpretation": "Relative ranking within the historical sample, not a calibrated probability or a prediction for live vehicles.",
        "highest_risk": ranked[:8],
    }


class FleetPulseHandler(BaseHTTPRequestHandler):
    """Serve the FleetPulse dashboard and its local JSON API."""

    def send_json(self, payload: dict[str, Any], status: int = 200) -> None:
        body = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_json(self) -> Any:
        """Read a bounded JSON request body."""
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0 or length > 16_384:
            raise ValueError("Request body is empty or too large")
        try:
            return json.loads(self.rfile.read(length))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ValueError("Request body must contain valid JSON") from error

    def send_static_file(self, file_path: Path) -> None:
        try:
            body = file_path.read_bytes()
        except OSError:
            self.send_json({"error": "Dashboard asset could not be read"}, status=500)
            return
        content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
        if content_type.startswith("text/") or content_type in {"application/javascript", "application/json"}:
            content_type += "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        request_path = urlsplit(self.path).path
        if request_path == "/api/health":
            self.send_json({"status": "ok", "service": "FleetPulse", "engine": "KM-Waechter"})
        elif request_path == "/api/fleet":
            try:
                self.send_json(fleet_payload())
            except (OSError, ValueError, KeyError, TypeError) as error:
                self.send_json({"error": str(error)}, status=500)
        elif request_path == "/api/analytics":
            try:
                self.send_json(analytics_payload())
            except (OSError, ValueError, KeyError, TypeError) as error:
                self.send_json({"error": str(error)}, status=500)\n        elif request_path == "/api/history":
            try:
                self.send_json({"history": fleet_payload()["history"]})
            except (OSError, ValueError, KeyError, TypeError) as error:
                self.send_json({"error": str(error)}, status=500)
        elif request_path in STATIC_FILES:
            self.send_static_file(STATIC_FILES[request_path])
        else:
            self.send_json({"error": "Endpoint not found"}, status=404)

    def do_POST(self) -> None:
        request_path = urlsplit(self.path).path
        try:
            payload = self.read_json()
            if request_path == "/api/vehicles":
                vehicle = add_vehicle(payload)
                self.send_json({"vehicle": vehicle}, status=201)
                return
            match = re.fullmatch(r"/api/vehicles/([^/]+)/maintenance", request_path)
            if match:
                event = record_maintenance(unquote(match.group(1)), payload)
                self.send_json({"event": event}, status=201)
                return
            self.send_json({"error": "Endpoint not found"}, status=404)
        except KeyError as error:
            self.send_json({"error": str(error.args[0])}, status=404)
        except ValueError as error:
            self.send_json({"error": str(error)}, status=400)
        except (OSError, TypeError) as error:
            self.send_json({"error": str(error)}, status=500)

    def log_message(self, format_string: str, *args: Any) -> None:
        print(f"[FleetPulse] {self.address_string()} - {format_string % args}")


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), FleetPulseHandler)
    print(f"FleetPulse dashboard running at http://{HOST}:{PORT}")
    print("API available at http://127.0.0.1:8000/api/fleet")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping FleetPulse...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
