from datetime import datetime, timezone
from sqlalchemy.orm import Session
from app.models.models import Vehicle, OBDReading, Trip
from app.schemas.schemas import VehicleCreate, OBDBatchPayload
from app.services.obd_analyzer import analyze_trip


# ─── Vehicles ──────────────────────────────────────────────

def get_vehicles(db: Session) -> list[Vehicle]:
    return db.query(Vehicle).order_by(Vehicle.id).all()


def get_vehicle(db: Session, vehicle_id: int) -> Vehicle | None:
    return db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()


def create_vehicle(db: Session, data: VehicleCreate) -> Vehicle:
    v = Vehicle(**data.model_dump())
    db.add(v)
    db.commit()
    db.refresh(v)
    return v


def delete_vehicle(db: Session, vehicle_id: int) -> bool:
    v = db.query(Vehicle).filter(Vehicle.id == vehicle_id).first()
    if not v:
        return False
    db.delete(v)
    db.commit()
    return True


# ─── OBD Readings & Trip ingestion ─────────────────────────

def ingest_obd_batch(db: Session, vehicle_id: int, payload: OBDBatchPayload) -> Trip:
    """
    Stores a batch of OBD readings as a new Trip, then runs the full analysis.
    """
    # Create trip record first
    trip = Trip(vehicle_id=vehicle_id, started_at=datetime.now(timezone.utc))
    db.add(trip)
    db.flush()  # get trip.id without committing

    # Persist individual readings
    reading_dicts = []
    for r in payload.readings:
        row = OBDReading(vehicle_id=vehicle_id, trip_id=trip.id, **r.model_dump())
        db.add(row)
        reading_dicts.append(r.model_dump())

    # Run analysis
    analysis = analyze_trip(reading_dicts)
    for key, value in analysis.items():
        if hasattr(trip, key):
            setattr(trip, key, value)

    trip.ended_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(trip)
    return trip


# ─── Trip queries ───────────────────────────────────────────

def get_trips(db: Session, vehicle_id: int, limit: int = 20) -> list[Trip]:
    return (
        db.query(Trip)
        .filter(Trip.vehicle_id == vehicle_id)
        .order_by(Trip.started_at.desc())
        .limit(limit)
        .all()
    )


def get_trip(db: Session, trip_id: int) -> Trip | None:
    return db.query(Trip).filter(Trip.id == trip_id).first()


def get_trip_readings(db: Session, trip_id: int) -> list[OBDReading]:
    return (
        db.query(OBDReading)
        .filter(OBDReading.trip_id == trip_id)
        .order_by(OBDReading.time_sec)
        .all()
    )


# ─── Dashboard / fleet ─────────────────────────────────────

def get_fleet_summary(db: Session) -> dict:
    vehicles = db.query(Vehicle).all()
    all_trips = db.query(Trip).all()

    total_distance = sum(t.distance_mi or 0 for t in all_trips)
    scores = [t.driver_score for t in all_trips if t.driver_score is not None]
    avg_score = round(sum(scores) / len(scores), 1) if scores else None

    alerts: list[str] = []
    for t in all_trips:
        if t.driver_score is not None and t.driver_score < 50:
            v = next((v for v in vehicles if v.id == t.vehicle_id), None)
            plate = v.plate if v else f"vehicle {t.vehicle_id}"
            alerts.append(f"Low driver score ({t.driver_score}) for {plate}")
        if t.max_temp_f is not None and t.max_temp_f > 230:
            v = next((v for v in vehicles if v.id == t.vehicle_id), None)
            plate = v.plate if v else f"vehicle {t.vehicle_id}"
            alerts.append(f"High coolant temp ({t.max_temp_f}°F) for {plate}")

    return {
        "total_vehicles":    len(vehicles),
        "total_trips":       len(all_trips),
        "avg_driver_score":  avg_score,
        "total_distance_mi": round(total_distance, 2),
        "alerts":            alerts[:10],
    }
