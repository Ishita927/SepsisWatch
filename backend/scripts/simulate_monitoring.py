import argparse
import getpass
import random
import time

import requests

p = argparse.ArgumentParser()
p.add_argument("--api", default="http://localhost:8000/api/v1")
p.add_argument("--interval", type=float, default=3.0, help="seconds between simulated hours")
p.add_argument("--hours", type=int, default=20, help="deteriorating hours after the 24h baseline")
args = p.parse_args()

email = input("Email: ").strip()
password = getpass.getpass("Password: ")
r = requests.post(f"{args.api}/auth/login", data={"username": email, "password": password})
r.raise_for_status()
H = {"Authorization": f"Bearer {r.json()['access_token']}"}

code = f"SIM-{int(time.time()) % 100000}"
r = requests.post(f"{args.api}/patients", json={"patient_code": code, "age": 65, "gender": 1}, headers=H)
r.raise_for_status()
pid = r.json()["id"]
print(f"Created synthetic patient {code} (id {pid})")

BASE = dict(heart_rate=78, oxygen_saturation=97, temperature=36.8,
            systolic_bp=120, mean_arterial_pressure=82, diastolic_bp=70, respiratory_rate=16)
TARGET = dict(heart_rate=130, oxygen_saturation=90, temperature=38.6,
              systolic_bp=95, mean_arterial_pressure=62, diastolic_bp=55, respiratory_rate=28)
NOISE = dict(heart_rate=3, oxygen_saturation=0.6, temperature=0.1,
             systolic_bp=4, mean_arterial_pressure=3, diastolic_bp=3, respiratory_rate=1)


def vitals(progress):
    """progress 0 = baseline, 1 = fully deteriorated."""
    return {k: round(BASE[k] + (TARGET[k] - BASE[k]) * progress + random.gauss(0, NOISE[k]), 1)
            for k in BASE}


def post_hour(hour, progress):
    body = {"patient_id": pid, "observation_hour": hour, **vitals(progress)}
    r = requests.post(f"{args.api}/observations", json=body, headers=H)
    r.raise_for_status()


print("Sending 24 baseline hours...")
for h in range(1, 25):
    post_hour(h, 0.0)

print("Streaming deterioration (Ctrl+C to stop)...")
for i in range(1, args.hours + 1):
    hour = 24 + i
    post_hour(hour, i / args.hours)
    r = requests.post(f"{args.api}/predictions/run/{pid}", headers=H)
    if r.status_code == 200 or r.status_code == 201:
        print(f"hour {hour}: {r.json()}")
    else:
        print(f"hour {hour}: observation saved, prediction endpoint returned {r.status_code}")
    time.sleep(args.interval)