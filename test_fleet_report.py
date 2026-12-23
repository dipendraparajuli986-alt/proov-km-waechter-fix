import pytest

from fleet_report import fleet_summary

SAMPLE = [
    {"id": "VOS-4471", "odometer": 14900, "last_service_km": 0},
    {"id": "VOS-2210", "odometer": 48400, "last_service_km": 45000},
]


def test_summary_counts_due_cars():
    assert fleet_summary(SAMPLE)["due"] == 1


def test_summary_handles_missing_last_service_reading():
    fleet = [{"id": "VOS-7788", "odometer": 92000}]
    summary = fleet_summary(fleet)
    assert summary["count"] == 1
    assert summary["average_wear"] == 0.0


def test_average_wear_keeps_fractional_precision():
    fleet = [
        {"id": "A", "odometer": 14900, "last_service_km": 0},
        {"id": "B", "odometer": 3000, "last_service_km": 0},
    ]
    assert fleet_summary(fleet)["average_wear"] == pytest.approx(59.6666666667)


def test_average_excludes_cars_with_unknown_service_history():
    fleet = [
        {"id": "A", "odometer": 15000, "last_service_km": 0},
        {"id": "B", "odometer": 92000},
    ]
    assert fleet_summary(fleet)["average_wear"] == pytest.approx(100.0)
