from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.schemas import OBDBatchPayload, OBDReadingCreate, TripOut, OBDReadingOut
from app.services import crud
from app.services.csv_parser import parse_obd_csv

router = APIRouter(prefix="/obd", tags=["obd"])


@router.post("/vehicles/{vehicle_id}/ingest", response_model=TripOut, status_code=201)
def ingest_obd(vehicle_id: int, payload: OBDBatchPayload, db: Session = Depends(get_db)):
    """
    Accepts a batch of OBD readings for a vehicle, stores them, runs full analysis,
    and returns the resulting Trip with all computed metrics.
    """
    v = crud.get_vehicle(db, vehicle_id)
    if not v:
        raise HTTPException(status_code=404, detail="Vehicle not found")
    if not payload.readings:
        raise HTTPException(status_code=422, detail="readings list must not be empty")
    trip = crud.ingest_obd_batch(db, vehicle_id, payload)
    return trip


@router.get("/trips/{trip_id}", response_model=TripOut)
def get_trip(trip_id: int, db: Session = Depends(get_db)):
    t = crud.get_trip(db, trip_id)
    if not t:
        raise HTTPException(status_code=404, detail="Trip not found")
    return t


@router.get("/trips/{trip_id}/readings", response_model=list[OBDReadingOut])
def get_readings(trip_id: int, db: Session = Depends(get_db)):
    t = crud.get_trip(db, trip_id)
    if not t:
        raise HTTPException(status_code=404, detail="Trip not found")
    return crud.get_trip_readings(db, trip_id)


@router.post("/vehicles/{vehicle_id}/upload-csv", response_model=TripOut, status_code=201)
async def upload_csv(
    vehicle_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """
    Upload an OBD CSV file for a vehicle.  The file is parsed, all readings
    are stored as a new Trip, and the full analysis is run automatically.

    Accepts both wide (comma-delimited) and long/pivoted (semicolon-delimited
    SECONDS;PID;VALUE) formats produced by Torque, HobDrive, and similar apps.
    """
    v = crud.get_vehicle(db, vehicle_id)
    if not v:
        raise HTTPException(status_code=404, detail="Vehicle not found")

    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=422, detail="File must be a .csv")

    content = await file.read()
    if len(content) == 0:
        raise HTTPException(status_code=422, detail="Uploaded file is empty")

    try:
        readings = parse_obd_csv(content)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    if not readings:
        raise HTTPException(status_code=422, detail="No valid OBD readings found in the CSV file")

    payload = OBDBatchPayload(readings=[OBDReadingCreate(**r) for r in readings])
    trip = crud.ingest_obd_batch(db, vehicle_id, payload)
    return trip
