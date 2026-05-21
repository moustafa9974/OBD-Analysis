"""
OBD analysis logic adapted from the notebook.
All functions operate on pandas DataFrames matching the OBD schema.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# ──────────────────────────────────────────────────────────────────────────────
# Constants
# ──────────────────────────────────────────────────────────────────────────────
HARD_BRAKE_G     = 0.35
HARD_ACCEL_G     = 0.35
HIGH_RPM_RPM     = 4300
SPEED_LIMIT_MPH  = 72
HIGHWAY_SPEED_MPH = 55.9

MOVING_SPEED_MPH       = 3.0
PER_BRAKE              = 1.0
PER_ACCEL              = 0.8
PER_RPM                = 0.5
PER_SPEED              = 1.2
BASELINE_SCORE_PENALTY = 3.0
RPM_STRESS_START       = 0.0
TEMP_STRESS_START_F    = 200.0
LOAD_STRESS_START_PCT  = 0.0
HIGHWAY_MAX_BRAKES_PER10 = 2.0

FUEL_RATE_STD_THRESHOLD = 0.01  # gal/hr


# ──────────────────────────────────────────────────────────────────────────────
# Helper: distinct event counter
# ──────────────────────────────────────────────────────────────────────────────
def _infer_dt_sec(df: pd.DataFrame) -> float:
    if "time_sec" in df.columns:
        diffs = pd.to_numeric(df["time_sec"], errors="coerce").diff().dropna()
        positive_diffs = diffs[diffs > 0]
        if not positive_diffs.empty:
            return float(positive_diffs.median())
    return 1.0


def _count_events(series: pd.Series, threshold: float) -> int:
    above = (series > threshold).astype(int)
    return int((above.diff() == 1).sum())


def _compute_trip_ids(df: pd.DataFrame, idle_gap_sec: float = 15) -> pd.Series:
    speed = df.get("vehicle_speed_mph", pd.Series(0, index=df.index)).fillna(0)
    dt_sec = max(_infer_dt_sec(df), 0.01)

    idle_gap_rows = max(1, int(idle_gap_sec / dt_sec))
    in_trip = False
    trip_id = -1
    idle_count = 0
    trip_ids = pd.Series(-1, index=df.index, dtype=int)

    for index, speed_value in speed.items():
        if not in_trip:
            if speed_value > 1.0:
                in_trip = True
                trip_id += 1
                idle_count = 0
        else:
            if speed_value < 1.0:
                idle_count += 1
                if idle_count >= idle_gap_rows:
                    in_trip = False
                    idle_count = 0
            else:
                idle_count = 0

        trip_ids.at[index] = trip_id if (in_trip or trip_id >= 0) else -1

    return trip_ids


def _detect_trip_mask(df: pd.DataFrame, min_trip_sec: float = 120, idle_gap_sec: float = 15) -> pd.Series:
    dt_sec = max(_infer_dt_sec(df), 0.01)
    trip_ids = _compute_trip_ids(df, idle_gap_sec=idle_gap_sec)
    last_trip_id = int(trip_ids.max())

    if last_trip_id < 0:
        return pd.Series(True, index=df.index)

    valid_trip_ids: list[int] = []
    for current_trip_id in range(last_trip_id + 1):
        segment = df[trip_ids == current_trip_id]
        duration_sec = len(segment) * dt_sec
        if duration_sec >= min_trip_sec and segment["vehicle_speed_mph"].mean() >= MOVING_SPEED_MPH:
            valid_trip_ids.append(current_trip_id)

    if not valid_trip_ids:
        return pd.Series(True, index=df.index)

    return trip_ids.isin(valid_trip_ids)


# ──────────────────────────────────────────────────────────────────────────────
# Acceleration computation
# ──────────────────────────────────────────────────────────────────────────────
def compute_acceleration(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if "vehicle_speed_mph" not in df.columns:
        df["accel_g"] = 0.0
        return df

    if "time_sec" in df.columns:
        dt_series = df["time_sec"].diff().fillna(1.0).clip(lower=0.1)
    else:
        dt_series = pd.Series([1.0] * len(df), index=df.index)

    smooth_speed = (
        df["vehicle_speed_mph"]
        .rolling(5, center=True, min_periods=1)
        .mean()
        .bfill()
        .ffill()
    )
    dv_mph = smooth_speed.diff().fillna(0)
    accel_g = (dv_mph / dt_series) * (0.44704 / 9.81)
    df["accel_g"] = accel_g.clip(-0.8, 0.8)
    return df


# ──────────────────────────────────────────────────────────────────────────────
# Driver behaviour scoring
# ──────────────────────────────────────────────────────────────────────────────
def score_driver(df: pd.DataFrame) -> dict:
    if "accel_g" not in df.columns:
        df = compute_acceleration(df)

    accel = df["accel_g"].fillna(0).clip(-0.8, 0.8)
    speed = df.get("vehicle_speed_mph", pd.Series(0, index=df.index)).fillna(0)
    rpm   = df.get("engine_rpm", pd.Series(0, index=df.index)).fillna(0)
    dt_sec = max(_infer_dt_sec(df), 0.1)

    moving_mask = speed > MOVING_SPEED_MPH
    moving_min = max(moving_mask.sum() * dt_sec / 60, 1.0)

    hard_brakes     = _count_events(-accel, HARD_BRAKE_G)
    hard_accels     = _count_events(accel, HARD_ACCEL_G)
    high_rpm_events = _count_events(rpm, HIGH_RPM_RPM)
    speeding_events = _count_events(speed, SPEED_LIMIT_MPH)

    brake_rate = (hard_brakes / moving_min) * 10
    accel_rate = (hard_accels / moving_min) * 10
    rpm_rate   = (high_rpm_events / moving_min) * 10
    speed_rate = (speeding_events / moving_min) * 10

    brake_penalty = min(hard_brakes * PER_BRAKE, 25)
    accel_penalty = min(hard_accels * PER_ACCEL, 20)
    rpm_penalty   = min(high_rpm_events * PER_RPM, 10)
    speed_penalty = min(speeding_events * PER_SPEED, 30)
    total_penalty = (
        BASELINE_SCORE_PENALTY
        + brake_penalty
        + accel_penalty
        + rpm_penalty
        + speed_penalty
    )

    score = float(np.clip(100 - total_penalty, 0, 100))
    grade = (
        "A" if score >= 90 else
        "B" if score >= 78 else
        "C" if score >= 65 else
        "D" if score >= 50 else
        "F"
    )

    return {
        "score":           round(score, 1),
        "grade":           grade,
        "hard_brakes":     hard_brakes,
        "hard_accels":     hard_accels,
        "high_rpm_events": high_rpm_events,
        "speeding_events": speeding_events,
        "moving_min":      round(moving_min, 1),
        "brake_rate_per10": round(brake_rate, 2),
        "accel_rate_per10": round(accel_rate, 2),
        "rpm_rate_per10": round(rpm_rate, 2),
        "speed_rate_per10": round(speed_rate, 2),
    }


# ──────────────────────────────────────────────────────────────────────────────
# Fuel economy
# ──────────────────────────────────────────────────────────────────────────────
def compute_fuel_economy(df: pd.DataFrame) -> dict:
    speed = df.get("vehicle_speed_mph", pd.Series(dtype=float)).fillna(0)
    dt_sec = max(_infer_dt_sec(df), 0.1)

    fuel_raw = df.get("fuel_rate_galhr", pd.Series(dtype=float)).replace(0, np.nan)
    fuel_reliable = fuel_raw.std() >= FUEL_RATE_STD_THRESHOLD if fuel_raw.notna().any() else False

    if not fuel_reliable:
        # MAF fallback
        if "maf_lb_min" in df.columns:
            maf  = df["maf_lb_min"].replace(0, np.nan)
            fuel = (maf * 60 / (14.7 * 6.17)).clip(lower=0)
        elif "engine_rpm" in df.columns and "engine_load_pct" in df.columns:
            rpm   = df["engine_rpm"].clip(lower=0)
            load  = (df["engine_load_pct"] / 100).clip(0, 1)
            power_hp = rpm * load * 0.012 * 1.341
            fuel     = (power_hp * 0.50 / 6.17).clip(lower=0.05)
        else:
            fuel = fuel_raw
    else:
        fuel = fuel_raw

    mpg_instant = pd.Series(np.where(
        (speed > 5) & (fuel > 0.05),
        speed / fuel,
        np.nan
    ), index=df.index)

    moving      = speed > 5
    avg_mpg     = mpg_instant[moving].mean()
    dist_mi     = (speed * (dt_sec / 3600)).sum()
    total_fuel  = (fuel.fillna(0) * (dt_sec / 3600)).sum()
    overall_mpg = (dist_mi / total_fuel) if total_fuel > 0 else float("nan")

    def _fmt(v):
        return round(float(v), 1) if (v is not None and not np.isnan(v)) else None

    return {
        "avg_mpg":       _fmt(avg_mpg),
        "overall_mpg":   _fmt(overall_mpg),
        "total_fuel_gal": round(total_fuel, 3),
        "dist_mi":        round(dist_mi, 2),
        "fuel_reliable":  fuel_reliable,
    }
# ──────────────────────────────────────────────────────────────────────────────
# Driving pattern classification
# ──────────────────────────────────────────────────────────────────────────────
def classify_driving_patterns(df: pd.DataFrame) -> dict:
    if "accel_g" not in df.columns:
        df = compute_acceleration(df)

    speed = df.get("vehicle_speed_mph", pd.Series(0, index=df.index)).fillna(0)
    accel = df.get("accel_g",           pd.Series(0, index=df.index)).fillna(0)

    patterns = pd.Series("Mixed", index=df.index)
    patterns[speed < 30]                                               = "City"
    patterns[accel.abs() > 0.35]                                       = "Aggressive"

    trip_mask = _detect_trip_mask(df)
    trip_ids = _compute_trip_ids(df)
    dt_sec = max(_infer_dt_sec(df), 0.1)

    valid_trip_ids = [trip_id for trip_id in trip_ids[trip_mask].unique().tolist() if trip_id >= 0]
    for trip_id in valid_trip_ids:
        trip_rows = trip_ids == trip_id
        trip_speed = speed[trip_rows]
        trip_accel = accel[trip_rows]
        moving_rows = trip_speed > MOVING_SPEED_MPH
        moving_min = max(moving_rows.sum() * dt_sec / 60, dt_sec / 60)
        hard_brakes = _count_events(-trip_accel, HARD_BRAKE_G)
        brake_rate_per10 = (hard_brakes / moving_min) * 10
        is_highway_trip = (
            trip_speed.mean() >= HIGHWAY_SPEED_MPH
            and brake_rate_per10 <= HIGHWAY_MAX_BRAKES_PER10
        )

        if is_highway_trip:
            highway_rows = trip_rows & (patterns != "Aggressive")
            patterns.loc[highway_rows] = "Highway"
        else:
            city_rows = trip_rows & (patterns != "Aggressive") & (speed < HIGHWAY_SPEED_MPH)
            patterns.loc[city_rows] = "City"

    trip_patterns = patterns[trip_mask]
    total = max(len(trip_patterns), 1)
    return {
        "city_pct":       round((trip_patterns == "City").sum()       / total * 100, 1),
        "highway_pct":    round((trip_patterns == "Highway").sum()    / total * 100, 1),
        "aggressive_pct": round((trip_patterns == "Aggressive").sum() / total * 100, 1),
        "mixed_pct":      round((trip_patterns == "Mixed").sum()      / total * 100, 1),
    }


# ──────────────────────────────────────────────────────────────────────────────
# Engine / trip stress score
# ──────────────────────────────────────────────────────────────────────────────
def compute_trip_stress(df: pd.DataFrame) -> float:
    rpm_stress  = (df.get("engine_rpm", pd.Series(0, index=df.index)).fillna(0) / 6000).clip(0, 1)
    temp_stress = ((df.get("coolant_temp_f", pd.Series(TEMP_STRESS_START_F, index=df.index)).fillna(TEMP_STRESS_START_F) - TEMP_STRESS_START_F) / 30).clip(0, 1)
    load_stress = (df.get("engine_load_pct", pd.Series(0, index=df.index)).fillna(0) / 100).clip(0, 1)

    stress = 0.4 * rpm_stress + 0.3 * temp_stress + 0.3 * load_stress
    health = (100 - stress * 100).clip(0, 100)
    return round(float(health.mean()), 1)


# ──────────────────────────────────────────────────────────────────────────────
# Full trip analysis — runs all of the above
# ──────────────────────────────────────────────────────────────────────────────
def analyze_trip(readings: list[dict]) -> dict:
    """
    Takes a list of OBD reading dicts (matching OBDReadingCreate schema),
    runs all analyses and returns a dict suitable for creating/updating a Trip.
    """
    if not readings:
        return {}

    df = pd.DataFrame(readings)

    # ensure numeric columns
    numeric_cols = [
        "time_sec", "engine_rpm", "vehicle_speed_mph", "coolant_temp_f",
        "engine_load_pct", "throttle_pct", "fuel_rate_galhr", "maf_lb_min",
        "accel_g",
    ]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    df = compute_acceleration(df)

    scoring   = score_driver(df)
    fuel_eco  = compute_fuel_economy(df)
    patterns  = classify_driving_patterns(df)
    stress    = compute_trip_stress(df)

    speed = df.get("vehicle_speed_mph", pd.Series(dtype=float)).fillna(0)
    rpm   = df.get("engine_rpm",        pd.Series(dtype=float)).fillna(0)
    temp  = df.get("coolant_temp_f",    pd.Series(dtype=float)).fillna(0)

    dt_sec = max(_infer_dt_sec(df), 0.1)

    return {
        "duration_sec":     round(len(df) * dt_sec, 1),
        "distance_mi":      fuel_eco["dist_mi"],
        "avg_speed_mph":    round(float(speed.mean()), 1),
        "max_speed_mph":    round(float(speed.max()), 1),
        "avg_rpm":          round(float(rpm.mean()), 0),
        "max_rpm":          round(float(rpm.max()), 0),
        "max_temp_f":       round(float(temp.max()), 1),
        "fuel_used_gal":    fuel_eco["total_fuel_gal"],
        "avg_mpg":          fuel_eco["avg_mpg"],
        "overall_mpg":      fuel_eco["overall_mpg"],
        "driver_score":     scoring["score"],
        "driver_grade":     scoring["grade"],
        "hard_brakes":      scoring["hard_brakes"],
        "hard_accels":      scoring["hard_accels"],
        "high_rpm_events":  scoring["high_rpm_events"],
        "speeding_events":  scoring["speeding_events"],
        "city_pct":         patterns["city_pct"],
        "highway_pct":      patterns["highway_pct"],
        "aggressive_pct":   patterns["aggressive_pct"],
        "mixed_pct":        patterns["mixed_pct"],
        "trip_stress_score": stress,
    }
