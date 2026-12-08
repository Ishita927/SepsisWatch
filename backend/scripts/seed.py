"""Run from backend/:  python -m scripts.seed"""
import os

import bcrypt
from dotenv import load_dotenv
from sqlalchemy import select

from app.config import ROOT, settings
from app.database import SessionLocal
from app.models import ModelVersion, User

load_dotenv(ROOT / ".env")


def main():
    with SessionLocal() as db:
        if db.scalar(select(ModelVersion).where(ModelVersion.version_name == settings.model_version)) is None:
            db.add(ModelVersion(
                version_name=settings.model_version,
                checkpoint_file=settings.checkpoint_file,
                threshold=settings.risk_threshold,
                lookback_hours=settings.lookback_hours,
                description="Trend-aware LSTM, 21 dynamic + 2 static features, 24h lookback",
                is_active=True,
            ))
            print("model version created")

        email, pw = os.getenv("SEED_ADMIN_EMAIL"), os.getenv("SEED_ADMIN_PASSWORD")
        if email and pw and db.scalar(select(User).where(User.email == email)) is None:
            db.add(User(
                email=email, full_name="Admin", role="admin",
                hashed_password=bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode(),
            ))
            print("admin user created")
        db.commit()


if __name__ == "__main__":
    main()