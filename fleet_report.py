"""Generate the nightly fleet-health summary."""

from collections.abc import Mapping

from km_wachter import wear_percent, needs_service, SERVICE_INTERVAL_KM
from config_loader import load_settings, get_setting
from log_util import log, flush_log
import fleet_utils


def car_wear(car: Mapping[str, int | str]) -> float | None:
    """Return service wear, or None when service history is unavailable."""
    last_service = car.get("last_service_km")
    if not isinstance(last_service, int):
        return None
    odometer = car["odometer"]
    if not isinstance(odometer, int):
        raise TypeError("Odometer reading must be an integer")
    return wear_percent(odometer - last_service, SERVICE_INTERVAL_KM)


def fleet_summary(fleet: list[Mapping[str, int | str]]) -> dict[str, int | float]:
    """Summarize fleet size, due cars, and average known service wear."""
    wear_readings = [wear for car in fleet if (wear := car_wear(car)) is not None]
    due = sum(needs_service(car) for car in fleet)
    average = sum(wear_readings) / len(wear_readings) if wear_readings else 0.0
    return {"count": len(fleet), "due": due, "average_wear": average}


def print_report(fleet: list[Mapping[str, int | str]]) -> None:
    """Print and log the nightly fleet report."""
    settings = load_settings()
    log(get_setting(settings, "report_title", "Nightly fleet report"))
    summary = fleet_summary(fleet)
    print(f"Fleet: {summary['count']} cars")
    print(f"Due for service: {summary['due']}")
    print(f"Average wear: {summary['average_wear']:.1f}%")
    total_km = sum(int(car["odometer"]) for car in fleet)
    miles = fleet_utils.km_to_miles(total_km)
    print(f"Fleet distance: {fleet_utils.format_number(miles)} miles")
    flush_log(get_setting(settings, "log_file", "km_wachter.log"))
