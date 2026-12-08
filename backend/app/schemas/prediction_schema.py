from pydantic import BaseModel, Field


class HourlyObservation(BaseModel):
    hour: int
    HR: float | None = None
    O2Sat: float | None = None
    Temp: float | None = None
    SBP: float | None = None
    MAP: float | None = None
    DBP: float | None = None
    Resp: float | None = None


class PredictRequest(BaseModel):
    patient_id: str = "demo"
    age: float
    gender: int = Field(ge=0, le=1)
    observations: list[HourlyObservation]   # full history, any order