# from sqlalchemy import inspect
# from app.database import SessionLocal
# from app.models import ModelVersion

# cols = {c.key for c in inspect(ModelVersion).mapper.column_attrs}
# print("ModelVersion columns:", sorted(cols))

# candidates = {
#     "name": "SepsisLSTM_TrendAware",
#     "model_name": "SepsisLSTM_TrendAware",
#     "version": "v1",
#     "model_version": "v1",
#     "threshold": 0.33,
#     "checkpoint_file": "best_sepsis_lstm_trend_aware_extra_layer.pt",
#     "notes": "24h lookback, 21 dynamic + 2 static features",
# }
# data = {k: v for k, v in candidates.items() if k in cols}

# db = SessionLocal()
# try:
#     if db.query(ModelVersion).first():
#         print("Model version already exists, nothing to do.")
#     else:
#         db.add(ModelVersion(**data))
#         db.commit()
#         print("Seeded:", data)
# finally:
#     db.close()

from app.database import SessionLocal
from app.models import ModelVersion

db = SessionLocal()
try:
    if db.query(ModelVersion).first():
        print("Model version already exists, nothing to do.")
    else:
        db.add(ModelVersion(
            version_name="SepsisLSTM_TrendAware_v1",
            checkpoint_file="best_sepsis_lstm_trend_aware_extra_layer.pt",
            threshold=0.33,
            lookback_hours=24,
            description="Trend-aware LSTM, 24h lookback, 21 dynamic + 2 static features",
            is_active=True,
        ))
        db.commit()
        print("Model version seeded.")
finally:
    db.close()