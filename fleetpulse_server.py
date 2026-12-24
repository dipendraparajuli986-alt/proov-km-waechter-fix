"""Local web server and JSON API for the FleetPulse dashboard.

Run with: python3 fleetpulse_server.py
The server uses the existing KM-Waechter service rules and fleet sample data.
"""

from __future__ import annotations

import json
import mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from fleet_report import car_wear, fleet_summary
from km_wachter import SERVICE_INTERVAL_KM, WARN_AT_PERCENT, needs_service

HOST = "127.0.0.1"
PORT = 8000
DATA_FILE = Path(__file__).with_name("fleet_sample.json")
WEB_DIR = Path(__file__).with_name("web")
STATIC_FILES = {
    "/": WEB_DIR / "index.html",
    "/styles.css": WEB_DIR / "styles.css",
    "/app.js": WEB_DIR / "app.js",
}


def load_fleet() -> list[dict[str, Any]]:
    """Load the sample fleet from the repository's JSON data file."""
    with DATA_FILE.open(encoding="utf-8") as fleet_file:
        fleet = json.load(fleet_file)
    if not isinstance(fleet, list):
        raise ValueError("fleet_sample.json must contain a JSON list")
    return fleet


def fleet_payload() -> dict[str, Any]:
    """Build dashboard-ready vehicle data using the real KM-Waechter logic."""
    fleet = load_fleet()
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

        if wear is None:
            status = "unknown"
        elif due:
            status = "due"
        else:
            status = "healthy"

        vehicles.append(
            {
                "id": str(car["id"]),
                "odometer": car["odometer"],
                "last_service_km": last_service,
                "distance_since_service": distance_since_service,
                "wear_percent": round(wear, 1) if wear is not None else None,
                "remaining_km": remaining,
                "service_due": due,
                "status": status,
            }
        )

    return {
        "vehicles": vehicles,
        "summary": fleet_summary(fleet),
        "rules": {
            "service_interval_km": SERVICE_INTERVAL_KM,
            "warn_at_percent": WARN_AT_PERCENT,
        },
    }


class FleetPulseHandler(BaseHTTPRequestHandler):
    """Serve the FleetPulse dashboard and its read-only JSON endpoints."""

    def send_json(self, payload: dict[str, Any], status: int = 200) -> None:
        body = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def send_static_file(self, file_path: Path) -> None:
        try:
            body = file_path.read_bytes()
        except OSError:
            self.send_json({"error": "Dashboard asset could not be read"}, status=500)
            return

        content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
        if content_type.startswith("text/") or content_type in {
            "application/javascript",
            "application/json",
        }:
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
            self.send_json(
                {
                    "status": "ok",
                    "service": "FleetPulse",
                    "engine": "KM-Waechter",
                }
            )
            return

        if request_path == "/api/fleet":
            try:
                self.send_json(fleet_payload())
            except (OSError, ValueError, KeyError, TypeError) as error:
                self.send_json({"error": str(error)}, status=500)
            return

        if request_path in STATIC_FILES:
            self.send_static_file(STATIC_FILES[request_path])
            return

        self.send_json(
            {
                "service": "FleetPulse",
                "message": "Open / for the dashboard, or use /api/health and /api/fleet",
            },
            status=404,
        )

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
