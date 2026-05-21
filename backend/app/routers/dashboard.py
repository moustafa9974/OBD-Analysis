from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.schemas import FleetSummary
from app.services import crud

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/fleet", response_model=FleetSummary)
def fleet_summary(db: Session = Depends(get_db)):
    return crud.get_fleet_summary(db)
