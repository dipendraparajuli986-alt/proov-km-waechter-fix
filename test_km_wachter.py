import pytest

from km_wachter import needs_service, wear_percent


def test_almost_due_car_is_flagged():
    assert needs_service({"id": "VOS-4471", "odometer": 14900, "last_service_km": 0}) is True


def test_missing_reading_is_not_treated_as_zero():
    assert needs_service({"id": "VOS-7788", "odometer": 92000}) is False


def test_wear_percentage_keeps_fractional_precision():
    assert wear_percent(14900, 15000) == pytest.approx(99.3333333333)


def test_wear_percentage_rejects_nonpositive_interval():
    with pytest.raises(ValueError):
        wear_percent(100, 0)


def test_warning_threshold_remains_80_percent():
    assert needs_service({"id": "A", "odometer": 12000, "last_service_km": 0}) is True
    assert needs_service({"id": "B", "odometer": 11999, "last_service_km": 0}) is False
