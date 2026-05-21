from datetime import datetime
from pydantic import BaseModel, ConfigDict


# ─── Vehicle ───────────────────────────────────────────────

class VehicleCreate(BaseModel):
    plate: str
    make: str
    model: str
    year: int
    owner_name: str
    policy_number: str


class VehicleOut(VehicleCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime


class VehicleSummary(VehicleOut):
    total_trips: int = 0
    latest_score: float | None = None
    latest_grade: str | None = None


# ─── OBD Reading ───────────────────────────────────────────

class OBDReadingCreate(BaseModel):
    time_sec: float = 0.0
    engine_rpm: float | None = None
    vehicle_speed_mph: float | None = None
    coolant_temp_f: float | None = None
    engine_load_pct: float | None = None
    throttle_pct: float | None = None
    intake_pressure_inhg: float | None = None
    fuel_rate_galhr: float | None = None
    maf_lb_min: float | None = None
    o2_voltage: float | None = None
    short_fuel_trim_pct: float | None = None
    long_fuel_trim_pct: float | None = None
    module_voltage: float | None = None
    intake_air_temp_f: float | None = None
    accel_g: float | None = None
    baro_pressure_inhg: float | None = None


class OBDReadingOut(OBDReadingCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    vehicle_id: int
    trip_id: int | None
    recorded_at: datetime


class OBDBatchPayload(BaseModel):
    """Batch of OBD readings from a vehicle for a single trip session."""
    readings: list[OBDReadingCreate]


# ─── Trip ──────────────────────────────────────────────────

class TripOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    vehicle_id: int
    started_at: datetime
    ended_at: datetime | None
    duration_sec: float | None
    distance_mi: float | None
    avg_speed_mph: float | None
    max_speed_mph: float | None
    avg_rpm: float | None
    max_rpm: float | None
    max_temp_f: float | None
    fuel_used_gal: float | None
    avg_mpg: float | None
    overall_mpg: float | None
    driver_score: float | None
    driver_grade: str | None
    hard_brakes: int | None
    hard_accels: int | None
    high_rpm_events: int | None
    speeding_events: int | None
    city_pct: float | None
    highway_pct: float | None
    aggressive_pct: float | None
    mixed_pct: float | None
    trip_stress_score: float | None


# ─── Dashboard ─────────────────────────────────────────────

class FleetSummary(BaseModel):
    total_vehicles: int
    total_trips: int
    avg_driver_score: float | None
    total_distance_mi: float
    alerts: list[str]


class VehicleAnalysis(BaseModel):
    vehicle: VehicleOut
    latest_trip: TripOut | None
    trips: list[TripOut]
    fleet_avg_score: float | None


# ─── AI Analysis ───────────────────────────────────────────

class AIReportIssue(BaseModel):
    title: str
    severity: str
    details: str = ""
    evidence: str = ""


class AIReportAction(BaseModel):
    action: str
    priority: str = "MEDIUM"
    owner: str = "Fleet Manager"
    timeline: str = "Next review cycle"


class AIAnalysisResponse(BaseModel):
    risk_level: str                          # LOW | MEDIUM | HIGH | CRITICAL | UNKNOWN
    risk_score: int | None = None            # 0-100
    summary: str = ""
    urgency_level: str = "MEDIUM"
    confidence_level: str = "MEDIUM"
    confidence_reason: str = ""
    top_issues: list[AIReportIssue] = []
    likely_causes: list[str] = []
    recommended_next_actions: list[AIReportAction] = []
    raw_response: str = ""
