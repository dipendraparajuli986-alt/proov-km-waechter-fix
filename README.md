# The Legacy Fix — a ProoV Guided Project, powered by IBM Bob

This repo is the starting point of [The Legacy Fix](https://goproov.com/explore/experience-legacy-fix), a ProoV
challenge. You are fixing **KM-Wächter**, the service that decides when each of Vossberg
Mobility's 6,000 cars needs a service and prints the nightly fleet-health report. It has
hidden bugs, several tests fail, and the code is written in an old style. Your job is to
fix and modernize it — with IBM Bob (or another AI coding agent; another agent works just
as well) doing the heavy lifting while you direct and audit it.

> **Fictional company disclaimer.** Vossberg Mobility and KM-Wächter are invented for
> teaching and are labelled as such in-app. They are not a real company. Industry figures
> referenced in the accompanying brief come from public sources.

## How to run

You need Python 3.10 or newer to run the project locally. Install the pinned project dependencies, then run the automated tests and acceptance check:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
pytest -q
python verify.py
python analyze.py
```

The repository includes a GitHub Actions workflow that runs the automated test suite, acceptance check, and breakdown-risk analysis on pushes and pull requests to `main`.

## What's in this repo

- **`TASK.md`** — your mission brief. Read this first; it has every step of the task,
  what NOT to change, and how to hand the work back in.
- **`verify.py`** — your own acceptance check. It does not grade you — it tells you,
  mechanically, whether the job is actually done, so "finished" is something you checked
  rather than something your AI agent told you. Run `python verify.py` before you hand in.
- **`km_wachter.py` / `fleet_report.py`** — the two core modules with the hidden bugs.
- **`config_loader.py` / `fleet_utils.py` / `log_util.py`** — 2013-era helper modules: dated
  style, dead code, and at least one more quiet problem no test catches.
- **`settings.cfg`** — the maintenance rules, read at runtime. The values must not change.
- **`test_km_wachter.py` / `test_fleet_report.py`** — automated tests for the maintenance engine.
- **`analyze.py`** — the "make it smarter" capstone: a data-driven breakdown-risk analysis.
- **`fleet_history.csv`** — 120 labelled cars for the analysis step.
- **`NOTES.md`** — write this yourself: what your AI agent got wrong that you caught.

---

This challenge is part of the ProoV project "The Legacy Fix" — https://goproov.com/explore/experience-legacy-fix

## FleetPulse — Fleet Command Center

`FleetPulse` extends the maintenance engine with a lightweight fleet dashboard. It uses the existing KM-Wächter calculations and the sample fleet data; the maintenance interval and warning threshold remain unchanged.

### Run the dashboard

Start the local server from the repository root:

```bash
python3 fleetpulse_server.py
```

Then open **http://127.0.0.1:8000** in your browser. No frontend build step or JavaScript package installation is required.

### Dashboard features

- Live fleet summary and maintenance health indicators. The total, service-required, and healthy summary cards are clickable shortcuts into the matching vehicle list.
- Vehicle search, status filtering, and one-click quick views for service-due, warning-threshold, and unknown-history vehicles, with live result counts.
- Clear-all filtering, a contextual empty state with a reset action, and keyboard shortcuts (`/` search, `R` refresh, `E` export).
- Sortable vehicle columns, with high-wear vehicles easy to prioritize.
- Vehicle detail dialog showing odometer and service history.
- CSV export of the currently filtered and sorted vehicle list.
- Print-friendly fleet reports using the current table filters and sort order.
- Manual refresh, automatic 30-second updates, connection status, and responsive layout.
- Keeps the last successful fleet snapshot visible if a later API refresh fails.

### API endpoints

- `GET /api/health` — server health and engine identity.
- `GET /api/fleet` — dashboard-ready vehicle data, maintenance history, and active maintenance rules.\n- `GET /api/history` — recorded maintenance events.\n- `GET /api/analytics` — historical breakdown-risk ranking from `fleet_history.csv`.\n- `POST /api/vehicles` — add a vehicle to the local demo fleet.\n- `POST /api/vehicles/{id}/maintenance` — record completed maintenance at the vehicle's current odometer reading.

FleetPulse is a local portfolio demo. Vehicle additions and maintenance events are saved in `fleetpulse_data.json` beside the server script; the original sample file and maintenance rules are not modified. The demo does not connect to or write to a live fleet system. Back up or delete `fleetpulse_data.json` to reset local demo changes.\n\nThe analytics panel ranks vehicles in the labelled historical dataset using weighted percentile ranks (service distance 50%, daily usage 30%, load factor 20%). Scores are relative comparisons within that dataset, not calibrated probabilities or predictions for the live sample fleet.
