"""Local JSON API for the FleetPulse dashboard.

Run with: python3 fleetpulse_server.py
The server uses the existing KM-Waechter service rules and fleet sample data.
"""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from fleet_report import car_wear, fleet_summary
from km_wachter import SERVICE_INTERVAL_KM, WARN_AT_PERCENT, needs_service

HOST = "127.0.0.1"
PORT = 8000
DATA_FILE = Path(__file__).with_name("fleet_sample.json")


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
    """Serve read-only FleetPulse JSON endpoints."""

    def send_json(self, payload: dict[str, Any], status: int = 200) -> None:
        body = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/api/health":
            self.send_json(
                {
                    "status": "ok",
                    "service": "FleetPulse",
                    "engine": "KM-Waechter",
                }
            )
            return

        if self.path == "/api/fleet":
            try:
                self.send_json(fleet_payload())
            except (OSError, ValueError, KeyError, TypeError) as error:
                self.send_json({"error": str(error)}, status=500)
            return

        self.send_json(
            {
                "service": "FleetPulse",
                "message": "Available endpoints: /api/health and /api/fleet",
            },
            status=404,
        )

    def log_message(self, format_string: str, *args: Any) -> None:
        print(f"[FleetPulse] {self.address_string()} - {format_string % args}")


def main() -> None:
    server = ThreadingHTTPServer((HOST, PORT), FleetPulseHandler)
    print(f"FleetPulse API running at http://{HOST}:{PORT}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping FleetPulse...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
