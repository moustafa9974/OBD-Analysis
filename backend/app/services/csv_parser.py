"""
CSV parser for OBD data files.

Supports two common formats produced by Torque, HobDrive, and similar loggers:

  Format A (wide, comma-delimited):
      Time (sec), Engine RPM (RPM), Vehicle speed (MPH), ...

  Format B (long/pivoted, semicolon-delimited):
      SECONDS;PID;VALUE

After parsing, unit conversions and column renaming are applied so the output
matches the OBDReadingCreate schema used by the rest of the backend.
"""
from __future__ import annotations

import io
import numpy as np
import pandas as pd

# ──────────────────────────────────────────────────────────────────────────────
# Column aliases:  raw PID / CSV column name → canonical notebook column name
# ──────────────────────────────────────────────────────────────────────────────
_ALIASES: dict[str, str] = {
    # RPM
    "Engine RPM"                                        : "Engine RPM (RPM)",
    "RPM"                                               : "Engine RPM (RPM)",
    "Engine RPM (RPM)"                                  : "Engine RPM (RPM)",
    # Speed
    "Vehicle speed"                                     : "Vehicle speed (MPH)",
    "Speed"                                             : "Vehicle speed (MPH)",
    "Vehicle speed (MPH)"                               : "Vehicle speed (MPH)",
    # Coolant temp
    "Engine coolant temperature"                        : "Engine coolant temperature (°F)",
    "Coolant temperature"                               : "Engine coolant temperature (°F)",
    "Engine coolant temperature (°F)"                  : "Engine coolant temperature (°F)",
    # Engine load
    "Calculated engine load value"                      : "Calculated load value (%)",
    "Engine Load"                                       : "Calculated load value (%)",
    "Calculated load value (%)"                         : "Calculated load value (%)",
    # Throttle
    "Throttle position"                                 : "Absolute throttle position (%)",
    "Absolute throttle position"                        : "Absolute throttle position (%)",
    "Absolute throttle position (%)"                    : "Absolute throttle position (%)",
    # Intake pressure
    "Intake manifold absolute pressure"                 : "Intake manifold absolute pressure (inHg)",
    "Intake manifold absolute pressure (inHg)"          : "Intake manifold absolute pressure (inHg)",
    # Fuel rate
    "Calculated instant fuel rate"                      : "Fuel rate (gal/hr)",
    "Fuel Rate"                                         : "Fuel rate (gal/hr)",
    "Fuel rate (gal/hr)"                                : "Fuel rate (gal/hr)",
    # MAF
    "Engine Fuel Rate"                                  : "Mass air flow rate (lb/min)",
    "Mass Air Flow"                                     : "Mass air flow rate (lb/min)",
    "Mass air flow rate (lb/min)"                       : "Mass air flow rate (lb/min)",
    # O2 voltage
    "Oxygen sensor 2 Bank 1 Voltage"                   : "O2 voltage (Bank 1  Sensor 1) (V)",
    "O2 Voltage"                                        : "O2 voltage (Bank 1  Sensor 1) (V)",
    "O2 voltage (Bank 1  Sensor 1) (V)"                : "O2 voltage (Bank 1  Sensor 1) (V)",
    # Fuel trims
    "Short term fuel % trim - Bank 1"                   : "Short term fuel trim Bank 1 (%)",
    "Short term fuel trim Bank 1 (%)"                   : "Short term fuel trim Bank 1 (%)",
    "Long term fuel % trim - Bank 1"                    : "Long term fuel trim Bank 1 (%)",
    "Long term fuel trim Bank 1 (%)"                    : "Long term fuel trim Bank 1 (%)",
    # Module voltage
    "OBD Module Voltage"                                : "OBD Module Voltage (V)",
    "OBD Module Voltage (V)"                            : "OBD Module Voltage (V)",
    # Intake air temp
    "Intake air temperature"                            : "Intake air temperature (°F)",
    "Intake air temperature (°F)"                       : "Intake air temperature (°F)",
    # Acceleration
    "Vehicle acceleration"                              : "Vehicle acceleration (g)",
    "Vehicle acceleration (g)"                          : "Vehicle acceleration (g)",
    # Baro pressure
    "Barometric pressure"                               : "Barometric pressure (inHg)",
    "Barometric pressure (inHg)"                        : "Barometric pressure (inHg)",
}

# ──────────────────────────────────────────────────────────────────────────────
# Canonical notebook column → OBDReadingCreate field
# ──────────────────────────────────────────────────────────────────────────────
_SCHEMA_MAP: dict[str, str] = {
    "Engine RPM (RPM)"                         : "engine_rpm",
    "Vehicle speed (MPH)"                      : "vehicle_speed_mph",
    "Engine coolant temperature (°F)"          : "coolant_temp_f",
    "Calculated load value (%)"                : "engine_load_pct",
    "Absolute throttle position (%)"           : "throttle_pct",
    "Intake manifold absolute pressure (inHg)" : "intake_pressure_inhg",
    "Fuel rate (gal/hr)"                       : "fuel_rate_galhr",
    "Mass air flow rate (lb/min)"              : "maf_lb_min",
    "O2 voltage (Bank 1  Sensor 1) (V)"       : "o2_voltage",
    "Short term fuel trim Bank 1 (%)"          : "short_fuel_trim_pct",
    "Long term fuel trim Bank 1 (%)"           : "long_fuel_trim_pct",
    "OBD Module Voltage (V)"                   : "module_voltage",
    "Intake air temperature (°F)"              : "intake_air_temp_f",
    "Vehicle acceleration (g)"                 : "accel_g",
    "Barometric pressure (inHg)"               : "baro_pressure_inhg",
}

# Unit-conversion functions (raw sensor → imperial units used by the schema)
def _c2f(s: pd.Series) -> pd.Series:   return s * 9 / 5 + 32
def _kmh2mph(s: pd.Series) -> pd.Series: return s * 0.621371
def _kpa2inhg(s: pd.Series) -> pd.Series: return s * 0.295301
def _lph2galhr(s: pd.Series) -> pd.Series: return s * 0.264172
def _ms2_to_g(s: pd.Series) -> pd.Series: return s / 9.80665

# These conversions are applied BEFORE aliasing when the raw column still
# carries its SI name (Format B long CSV coming straight from the logger).
_SI_CONVERSIONS: dict[str, tuple[str, callable]] = {
    "Engine coolant temperature"        : ("Engine coolant temperature (°F)", _c2f),
    "Intake air temperature"            : ("Intake air temperature (°F)",     _c2f),
    "Vehicle speed"                     : ("Vehicle speed (MPH)",              _kmh2mph),
    "Intake manifold absolute pressure" : ("Intake manifold absolute pressure (inHg)", _kpa2inhg),
    "Calculated instant fuel rate"      : ("Fuel rate (gal/hr)",               _lph2galhr),
    "Vehicle acceleration"              : ("Vehicle acceleration (g)",         _ms2_to_g),
}


# ──────────────────────────────────────────────────────────────────────────────
# Format B  (SECONDS;PID;VALUE) → wide DataFrame
# ──────────────────────────────────────────────────────────────────────────────
def _parse_long_format(raw: pd.DataFrame) -> pd.DataFrame:
    """Pivot long OBD log to wide format and resample to a uniform time grid."""
    raw["PID"]   = raw["PID"].astype(str).str.strip()
    raw["VALUE"] = pd.to_numeric(raw["VALUE"].astype(str).str.strip(), errors="coerce")

    wide = (
        raw.groupby(["SECONDS", "PID"])["VALUE"]
        .mean()
        .unstack("PID")
        .reset_index()
        .rename(columns={"SECONDS": "time_sec_raw"})
    )

    wide["time_sec_int"] = (wide["time_sec_raw"] * 10).round() / 10
    wide = wide.groupby("time_sec_int").mean(numeric_only=True).reset_index()
    wide = wide.rename(columns={"time_sec_int": "Time (sec)"})
    wide = wide.ffill(limit=5).bfill()

    # Resample to uniform grid
    diffs = wide["Time (sec)"].diff().dropna()
    dt = round(float(diffs[diffs > 0].median()), 3)
    dt = max(dt, 0.1)

    t_min = wide["Time (sec)"].min()
    t_max = wide["Time (sec)"].max()
    full_index = pd.DataFrame({
        "Time (sec)": np.round(np.arange(t_min, t_max + dt * 0.5, dt), 3)
    })
    wide = (
        full_index
        .merge(wide, on="Time (sec)", how="left")
        .ffill(limit=3)
        .bfill()
        .fillna(0)
    )
    return wide


# ──────────────────────────────────────────────────────────────────────────────
# Public API
# ──────────────────────────────────────────────────────────────────────────────
def parse_obd_csv(content: bytes) -> list[dict]:
    """
    Parse OBD CSV file bytes into a list of dicts ready for OBDReadingCreate.

    Handles both Format A (wide, comma-delimited) and Format B (long,
    semicolon-delimited with SECONDS/PID/VALUE columns).

    Returns an empty list if the file cannot be parsed.
    Raises ValueError with a descriptive message on unrecoverable errors.
    """
    text = content.decode("utf-8", errors="replace")
    sample = text[:2000]

    # ── Detect format ──────────────────────────────────────────────────────
    is_long_format = (
        "SECONDS" in sample.upper() and
        "PID"     in sample.upper() and
        "VALUE"   in sample.upper() and
        ";" in sample
    )

    try:
        if is_long_format:
            raw = pd.read_csv(
                io.StringIO(text),
                sep=";",
                usecols=lambda c: c.strip().upper() in ("SECONDS", "PID", "VALUE"),
                dtype={"VALUE": str},
            )
            raw.columns = [c.strip().upper() for c in raw.columns]
            raw = raw.rename(columns={"SECONDS": "SECONDS"})  # normalise
            # Rename to expected case
            raw.columns = ["SECONDS" if c == "SECONDS" else
                           "PID"     if c == "PID"     else
                           "VALUE"   for c in raw.columns]
            df = _parse_long_format(raw)
        else:
            # Try comma first, then semicolon
            try:
                df = pd.read_csv(io.StringIO(text))
            except Exception:
                df = pd.read_csv(io.StringIO(text), sep=";")
    except Exception as exc:
        raise ValueError(f"Could not parse CSV file: {exc}") from exc

    if df.empty:
        raise ValueError("CSV file parsed to an empty DataFrame.")

    # ── Apply SI unit conversions (before aliasing) ────────────────────────
    for raw_col, (new_col, fn) in _SI_CONVERSIONS.items():
        if raw_col in df.columns and new_col not in df.columns:
            df[new_col] = fn(df[raw_col])

    # ── Apply column aliases ───────────────────────────────────────────────
    rename = {
        col: _ALIASES[col.strip()]
        for col in df.columns
        if col.strip() in _ALIASES and _ALIASES[col.strip()] not in df.columns
    }
    df.rename(columns=rename, inplace=True)

    # ── Detect the time column ─────────────────────────────────────────────
    time_col = None
    for candidate in ("Time (sec)", "time_sec", "SECONDS", "seconds", "time"):
        if candidate in df.columns:
            time_col = candidate
            break
    if time_col is None:
        # If the first column looks numeric, treat it as time
        first_col = df.columns[0]
        if pd.api.types.is_numeric_dtype(df[first_col]):
            time_col = first_col

    # ── Deduplicate columns ────────────────────────────────────────────────
    df = df.loc[:, ~df.columns.duplicated()]
    df = df.replace([np.inf, -np.inf], np.nan)
    df = df.ffill().bfill().fillna(0)

    # ── Build output records ───────────────────────────────────────────────
    records: list[dict] = []
    for i, row in df.iterrows():
        rec: dict = {}

        # time_sec
        if time_col:
            rec["time_sec"] = float(row[time_col]) if pd.notna(row[time_col]) else float(i)
        else:
            rec["time_sec"] = float(i)

        # map canonical notebook column names → schema field names
        for nb_col, schema_field in _SCHEMA_MAP.items():
            if nb_col in df.columns and pd.notna(row[nb_col]):
                rec[schema_field] = float(row[nb_col])

        records.append(rec)

    return records
