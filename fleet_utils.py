"""Utility functions for fleet measurements and data handling."""

from datetime import datetime
from typing import TypeVar

MILES_PER_KM = 0.621371
T = TypeVar("T")


def km_to_miles(km: float) -> float:
    """Convert kilometres to statute miles."""
    return km * MILES_PER_KM


def format_number(value: float) -> str:
    """Format a number to one decimal place."""
    return f"{value:.1f}"


def format_percent(value: float) -> str:
    """Format a percentage without a decimal place."""
    return f"{int(value)}%"


def mean(values: list[float]) -> float:
    """Return the arithmetic mean, or zero for an empty list."""
    return sum(values) / len(values) if values else 0.0


def is_due(pct: float, threshold: float) -> bool:
    """Return whether wear has reached the warning threshold."""
    return pct >= threshold


def parse_service_date(text: str) -> tuple[int, int, int] | None:
    """Parse a DD.MM.YYYY date, returning (year, month, day)."""
    try:
        parsed = datetime.strptime(text, "%d.%m.%Y")
    except ValueError:
        return None
    return parsed.year, parsed.month, parsed.day


def chunk_list(items: list[T], size: int) -> list[list[T]]:
    """Split items into consecutive chunks of the requested size."""
    if size <= 0:
        raise ValueError("Chunk size must be positive")
    return [items[index:index + size] for index in range(0, len(items), size)]
