"""Run from backend/:  python -m scripts.phase5_check"""
from sqlalchemy import text

from app.database import engine

COUNTS = {
    "patients": "SELECT count(*) FROM patients",
    "patients that have predictions": "SELECT count(DISTINCT patient_id) FROM predictions",
    "predictions": "SELECT count(*) FROM predictions",
    "predictions missing true_label": "SELECT count(*) FROM predictions WHERE true_label IS NULL",
    "SHAP rows": "SELECT count(*) FROM shap_explanations",
    "predictions that have SHAP": "SELECT count(DISTINCT prediction_id) FROM shap_explanations",
    "patients with gaps in prediction hours": """
        SELECT count(*) FROM (
          SELECT patient_id FROM predictions GROUP BY patient_id
          HAVING max(prediction_hour) - min(prediction_hour) + 1 <> count(*)) t""",
    "rows where label != (prob >= threshold)":
        "SELECT count(*) FROM predictions WHERE predicted_label <> (risk_probability >= threshold)::int",
}

with engine.connect() as c:
    for name, q in COUNTS.items():
        print(f"{name:45s} {c.execute(text(q)).scalar()}")

    print("\nmodel versions (id, name, active, predictions):")
    for r in c.execute(text("""
        SELECT mv.id, mv.version_name, mv.is_active, count(p.id)
        FROM model_versions mv LEFT JOIN predictions p ON p.model_version_id = mv.id
        GROUP BY mv.id ORDER BY mv.id""")):
        print("  ", tuple(r))

    print("\nconfusion counts (predicted_label, true_label, n):")
    for r in c.execute(text("""
        SELECT predicted_label, true_label, count(*) FROM predictions
        GROUP BY 1, 2 ORDER BY 1, 2""")):
        print("  ", tuple(r))