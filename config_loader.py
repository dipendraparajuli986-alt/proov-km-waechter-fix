"""Load the small set of supported fleet settings."""

from pathlib import Path

SETTINGS_FILE = "settings.cfg"
KNOWN_KEYS = {
    "service_interval_km",
    "warn_at_percent",
    "report_title",
    "history_file",
    "log_file",
    "mileage_unit",
}


def load_settings(path: str | Path | None = None) -> dict[str, str]:
    """Read known key/value settings from a configuration file."""
    settings_path = Path(path) if path is not None else Path(SETTINGS_FILE)
    settings: dict[str, str] = {}
    with settings_path.open(encoding="utf-8") as settings_file:
        for raw_line in settings_file:
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", maxsplit=1)
            key = key.strip()
            if key in KNOWN_KEYS:
                settings[key] = value.strip()
    return settings


def get_int(settings: dict[str, str], key: str, fallback: int) -> int:
    """Return a setting as an integer, or its fallback if invalid."""
    try:
        return int(settings[key])
    except (KeyError, ValueError):
        return fallback


def get_setting(settings: dict[str, str], key: str, fallback: str = "") -> str:
    """Return a setting or its fallback."""
    return settings.get(key, fallback)
