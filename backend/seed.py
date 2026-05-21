"""
Seed script — inserts sample vehicles and OBD trip data.
Run once after starting the backend: python seed.py
"""
import random
import math
import requests

BASE = "http://localhost:8000/api/v1"

VEHICLES = [
    {"plate": "ABC-1234", "make": "Toyota",  "model": "Camry",   "year": 2021, "owner_name": "Alice Johnson",  "policy_number": "POL-0001"},
    {"plate": "XYZ-5678", "make": "Ford",    "model": "F-150",   "year": 2020, "owner_name": "Bob Williams",   "policy_number": "POL-0002"},
    {"plate": "DEF-9012", "make": "Honda",   "model": "Civic",   "year": 2022, "owner_name": "Carol Davis",    "policy_number": "POL-0003"},
    {"plate": "GHI-3456", "make": "Chevrolet","model":"Malibu",  "year": 2019, "owner_name": "David Martinez", "policy_number": "POL-0004"},
]


def gen_trip(profile: str = "normal", n: int = 600) -> list[dict]:
    """Generate synthetic OBD readings for a trip."""
    readings = []
    speed = 0.0
    rpm   = 800.0

    for i in range(n):
        t = i * 1.0

        # Speed profile
        if profile == "aggressive":
            target = 65 + 20 * math.sin(i / 30) + random.gauss(0, 8)
            accel  = random.gauss(0, 0.25)
        elif profile == "highway":
            target = 65 + random.gauss(0, 3)
            accel  = random.gauss(0, 0.05)
        elif profile == "city":
            phase = (i % 120) / 120
            target = 30 * abs(math.sin(math.pi * phase)) + random.gauss(0, 2)
            accel  = random.gauss(0, 0.12)
        else:  # normal
            target = 45 + 15 * math.sin(i / 60) + random.gauss(0, 5)
            accel  = random.gauss(0, 0.1)

        speed = max(0, min(90, speed + (target - speed) * 0.05 + random.gauss(0, 1)))
        rpm   = max(700, speed * 40 + random.gauss(0, 100))

        readings.append({
            "time_sec":          t,
            "engine_rpm":        round(rpm, 0),
            "vehicle_speed_mph": round(speed, 1),
            "coolant_temp_f":    round(195 + random.gauss(0, 3), 1),
            "engine_load_pct":   round(min(100, speed / 90 * 80 + random.gauss(0, 5)), 1),
            "throttle_pct":      round(min(100, speed / 90 * 70 + random.gauss(0, 5)), 1),
            "fuel_rate_galhr":   round(max(0.2, speed / 90 * 4 + random.gauss(0, 0.3)), 3),
            "intake_air_temp_f": round(70 + random.gauss(0, 2), 1),
            "accel_g":           round(max(-0.8, min(0.8, accel)), 3),
        })

    return readings


def main():
    print("Seeding vehicles...")
    vehicle_ids = []
    for v in VEHICLES:
        r = requests.post(f"{BASE}/vehicles/", json=v)
        if r.status_code == 201:
            vid = r.json()["id"]
            vehicle_ids.append(vid)
            print(f"  Created vehicle id={vid} ({v['plate']})")
        else:
            print(f"  Skipped {v['plate']}: {r.status_code} {r.text[:80]}")
            # Try to get existing
            existing = requests.get(f"{BASE}/vehicles/").json()
            match = next((x for x in existing if x["plate"] == v["plate"]), None)
            if match:
                vehicle_ids.append(match["id"])

    profiles = ["normal", "highway", "city", "aggressive"]

    print("\nSeeding trips...")
    for vid in vehicle_ids:
        for j in range(3):
            profile = profiles[(vid + j) % len(profiles)]
            readings = gen_trip(profile, n=400)
            r = requests.post(f"{BASE}/obd/vehicles/{vid}/ingest", json={"readings": readings})
            if r.status_code == 201:
                trip = r.json()
                print(f"  Vehicle {vid} trip {j+1}: score={trip['driver_score']} grade={trip['driver_grade']} dist={trip['distance_mi']}mi")
            else:
                print(f"  ERROR vehicle {vid} trip {j+1}: {r.status_code} {r.text[:120]}")

    print("\nDone. Open http://localhost:4200 to view the app.")


if __name__ == "__main__":
    main()
