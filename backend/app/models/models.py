from datetime import datetime
from sqlalchemy import String, DateTime, Integer, Float, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class Vehicle(Base):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    plate: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    make: Mapped[str] = mapped_column(String(50))
    model: Mapped[str] = mapped_column(String(50))
    year: Mapped[int] = mapped_column(Integer)
    owner_name: Mapped[str] = mapped_column(String(100))
    policy_number: Mapped[str] = mapped_column(String(50), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    readings: Mapped[list["OBDReading"]] = relationship(back_populates="vehicle", cascade="all, delete-orphan")
    trips: Mapped[list["Trip"]] = relationship(back_populates="vehicle", cascade="all, delete-orphan")


class OBDReading(Base):
    __tablename__ = "obd_readings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[int] = mapped_column(Integer, ForeignKey("vehicles.id"), index=True)
    trip_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("trips.id"), nullable=True, index=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)
    time_sec: Mapped[float] = mapped_column(Float, default=0.0)

    # Core OBD signals
    engine_rpm: Mapped[float | None] = mapped_column(Float, nullable=True)
    vehicle_speed_mph: Mapped[float | None] = mapped_column(Float, nullable=True)
    coolant_temp_f: Mapped[float | None] = mapped_column(Float, nullable=True)
    engine_load_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    throttle_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    intake_pressure_inhg: Mapped[float | None] = mapped_column(Float, nullable=True)
    fuel_rate_galhr: Mapped[float | None] = mapped_column(Float, nullable=True)
    maf_lb_min: Mapped[float | None] = mapped_column(Float, nullable=True)
    o2_voltage: Mapped[float | None] = mapped_column(Float, nullable=True)
    short_fuel_trim_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    long_fuel_trim_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    module_voltage: Mapped[float | None] = mapped_column(Float, nullable=True)
    intake_air_temp_f: Mapped[float | None] = mapped_column(Float, nullable=True)
    accel_g: Mapped[float | None] = mapped_column(Float, nullable=True)
    baro_pressure_inhg: Mapped[float | None] = mapped_column(Float, nullable=True)

    vehicle: Mapped["Vehicle"] = relationship(back_populates="readings")
    trip: Mapped["Trip | None"] = relationship(back_populates="readings")


class Trip(Base):
    __tablename__ = "trips"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    vehicle_id: Mapped[int] = mapped_column(Integer, ForeignKey("vehicles.id"), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    ended_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    # Trip summary metrics (computed after trip ends)
    duration_sec: Mapped[float | None] = mapped_column(Float, nullable=True)
    distance_mi: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_speed_mph: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_speed_mph: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_rpm: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_rpm: Mapped[float | None] = mapped_column(Float, nullable=True)
    max_temp_f: Mapped[float | None] = mapped_column(Float, nullable=True)
    fuel_used_gal: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_mpg: Mapped[float | None] = mapped_column(Float, nullable=True)
    overall_mpg: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Driver scoring
    driver_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    driver_grade: Mapped[str | None] = mapped_column(String(2), nullable=True)
    hard_brakes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    hard_accels: Mapped[int | None] = mapped_column(Integer, nullable=True)
    high_rpm_events: Mapped[int | None] = mapped_column(Integer, nullable=True)
    speeding_events: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Driving pattern percentages
    city_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    highway_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    aggressive_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    mixed_pct: Mapped[float | None] = mapped_column(Float, nullable=True)

    # Engine health
    trip_stress_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    vehicle: Mapped["Vehicle"] = relationship(back_populates="trips")
    readings: Mapped[list["OBDReading"]] = relationship(back_populates="trip")
