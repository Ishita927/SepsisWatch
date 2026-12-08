from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/config.py -> parents[2] is the SepsisWatch root
ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    app_name: str = "SepsisWatch API"
    ml_artifacts_dir: Path = ROOT / "ml_artifacts"
    data_dir: Path = ROOT / "data"

    checkpoint_file: str = "best_sepsis_lstm_trend_aware_extra_layer.pt"
    scaler_file: str = "feature_scaler_with_missingness.pkl"
    medians_file: str = "train_medians_with_missingness.pkl"

    lookback_hours: int = 24
    risk_threshold: float = 0.33     # frozen in notebook as SELECTED_THRESHOLD
    model_version: str = "trend-aware-lstm-v1"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    database_url: str = "postgresql+psycopg2://postgres:ishita%40927@localhost:5432/sepsiswatch"
    gemini_api_key: str = ""
    gemini_model: str = ""
    gemini_max_retries: int = 2
    secret_key: str = "change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.7-flash"
    gemini_max_attempts: int = 3          # 1 try + 2 retries with validation feedback
    gemini_timeout_seconds: int = 90
    gemini_fallback_models: str = "gemini-3.8-flash, gemini-3.7-flash-lite"


settings = Settings()