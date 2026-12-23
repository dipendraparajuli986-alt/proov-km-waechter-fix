"""Decide when a Vossberg Mobility car needs service."""

from collections.abc import Mapping

SERVICE_INTERVAL_KM: int = 15000
WARN_AT_PERCENT: int = 80


def wear_percent(km_since_service: int, interval: int) -> float:
    """Return service-interval usage as a percentage."""
    if interval <= 0:
        raise ValueError("Service interval must be positive")
    if km_since_service < 0:
        raise ValueError("Distance since service cannot be negative")
    return (km_since_service / interval) * 100


def needs_service(car: Mapping[str, int | str]) -> bool:
    """Return whether a car has reached the service warning threshold."""
    last_service = car.get("last_service_km")
    if not isinstance(last_service, int):
        return False
    odometer = car["odometer"]
    if not isinstance(odometer, int):
        raise TypeError("Odometer reading must be an integer")
    return wear_percent(odometer - last_service, SERVICE_INTERVAL_KM) >= WARN_AT_PERCENT


def check_fleet(fleet: list[Mapping[str, int | str]]) -> list[str]:
    """Print and return IDs of cars due for service."""
    flagged = []
    for car in fleet:
        if needs_service(car):
            car_id = str(car["id"])
            flagged.append(car_id)
            print(f"SERVICE DUE: {car_id}")
    return flagged
