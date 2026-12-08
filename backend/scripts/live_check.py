"""Command-line check of the whole 'add a patient' path with the REAL trained model, no browser needed.
Creates a demo patient (synthetic vitals), stores 30 hourly rows and runs the model.

Run from backend/:  python -m scripts.live_check
Each run creates a new demo patient (live patients can be ignored afterwards).
"""
import sys


def synthetic_rows(n=30):
    seed = 7

    def noise(amp):
        nonlocal seed
        seed = (seed * 1664525 + 1013904223) % 4294967296
        return (seed / 4294967296 - 0.5) * 2 * amp

    rows = []
    for h in range(n):
        t = h / (n - 1)
        rows.append({"hour": h, "HR": round(80 + 36 * t + noise(3)), "O2Sat": round(97 - 4 * t + noise(0.6)),
                     "Temp": None if h % 3 == 2 else round(36.8 + 1.3 * t + noise(0.1), 1),
                     "SBP": round(122 - 22 * t + noise(3)), "MAP": round(82 - 18 * t + noise(2)),
                     "DBP": round(64 - 14 * t + noise(2)), "Resp": round(16 + 10 * t + noise(1))})
    return rows


def run(db, user_id=None, predictor=None):
    from app.live import intake
    p = intake.create_patient(db, user_id, patient_code=None, age=64, gender=1, icu_unit="MICU",
                              icu_admission_time=None)
    intake.add_observations(db, user_id, p.id, synthetic_rows())
    out = intake.run_predictions(db, user_id, p.id, predictor=predictor)
    return p, out


def main() -> int:
    from fastapi import HTTPException
    from app.database import SessionLocal
    with SessionLocal() as db:
        try:
            p, out = run(db)
        except HTTPException as e:
            print("FAILED:", e.detail)
            return 1
    print(f"patient {p.patient_code} (id {p.id}): {out['observations']} observations, "
          f"{out['new_predictions']} predictions created")
    if out["latest"]:
        l = out["latest"]
        print(f"latest: hour {l['hour']}  risk {l['risk_probability']:.1%}  threshold {l['threshold']}  "
              f"{'ABOVE' if l['above_threshold'] else 'below'} threshold")
    print(out["message"])
    print("\nThe real model loaded and produced predictions. Open the app > Historical replay to see them.")
    return 0


if __name__ == "__main__":
    sys.exit(main())