# OBD Insurance Tracker

A full-stack prototype web application for insurance companies to track vehicle health and driver behavior using OBD (On-Board Diagnostics) data.

## Stack

| Layer    | Technology                          |
|----------|-------------------------------------|
| Frontend | Angular 18 + Angular Material + Chart.js |
| Backend  | Python 3.11 + FastAPI + SQLAlchemy  |
| Database | SQLite (prototype — swap for Postgres in production) |

## Features

- **Fleet Dashboard** — KPI cards, driver score distribution chart, active alerts
- **Vehicle Management** — register, view, and remove vehicles
- **OBD Data Ingestion** — batch endpoint accepts raw sensor readings and auto-computes:
  - Driver Behavior Score (A–F grade)
  - Hard brake / hard accel / speeding / high-RPM events
  - Fuel economy (MPG, total fuel used, distance)
  - Driving pattern classification (City / Highway / Aggressive / Mixed)
  - Engine / trip stress score
- **Trip Detail** — per-trip breakdown of all metrics and charts

## OBD Signals Tracked

`engine_rpm`, `vehicle_speed_mph`, `coolant_temp_f`, `engine_load_pct`, `throttle_pct`, `intake_pressure_inhg`, `fuel_rate_galhr`, `maf_lb_min`, `o2_voltage`, `short_fuel_trim_pct`, `long_fuel_trim_pct`, `module_voltage`, `intake_air_temp_f`, `accel_g`, `baro_pressure_inhg`

## Quick Start

### 1. Backend

```bash
cd backend

# Create virtual environment
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS/Linux

# Install dependencies
pip install -r requirements.txt

# Start the API server
uvicorn app.main:app --reload --port 8000
```

API docs available at http://localhost:8000/docs

### 2. Seed sample data (optional)

With the backend running, in a separate terminal:

```bash
cd backend
.venv\Scripts\activate
python seed.py
```

### 3. Frontend

```bash
cd frontend
npm install    # if not already done
ng serve       # starts on http://localhost:4200
```

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/vehicles/` | List all vehicles |
| POST | `/api/v1/vehicles/` | Register a vehicle |
| GET | `/api/v1/vehicles/{id}` | Get vehicle |
| DELETE | `/api/v1/vehicles/{id}` | Remove vehicle |
| GET | `/api/v1/vehicles/{id}/trips` | Get vehicle trips |
| POST | `/api/v1/obd/vehicles/{id}/ingest` | Submit OBD batch → runs analysis → returns Trip |
| GET | `/api/v1/obd/trips/{id}` | Get trip detail |
| GET | `/api/v1/obd/trips/{id}/readings` | Get raw readings for a trip |
| GET | `/api/v1/dashboard/fleet` | Fleet-level summary & alerts |

## Project Structure

```
obd-insurance-tracker/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app entry point
│   │   ├── database.py          # SQLAlchemy engine + session
│   │   ├── core/config.py       # Settings
│   │   ├── models/models.py     # ORM models (Vehicle, Trip, OBDReading)
│   │   ├── schemas/schemas.py   # Pydantic request/response models
│   │   ├── routers/             # API route handlers
│   │   └── services/
│   │       ├── obd_analyzer.py  # Analysis logic (adapted from notebook)
│   │       └── crud.py          # Database operations
│   ├── seed.py                  # Sample data generator
│   └── requirements.txt
└── frontend/
    └── src/app/
        ├── components/
        │   ├── dashboard/       # Fleet dashboard
        │   ├── vehicle-list/    # Fleet list
        │   ├── vehicle-detail/  # Per-vehicle page + trip history
        │   ├── vehicle-form/    # Register vehicle form
        │   └── trip-detail/     # Per-trip metrics + charts
        ├── models/models.ts     # TypeScript interfaces
        └── services/api.service.ts  # HTTP client
```
