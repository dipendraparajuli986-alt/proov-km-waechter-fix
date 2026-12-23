import pytest

from fleet_utils import chunk_list, km_to_miles, parse_service_date


def test_kilometres_convert_to_miles():
    assert km_to_miles(100) == pytest.approx(62.1371)


def test_service_date_rejects_impossible_dates():
    assert parse_service_date("45.19.2024") is None


def test_chunk_list_rejects_nonpositive_size():
    with pytest.raises(ValueError):
        chunk_list([1, 2], 0)
