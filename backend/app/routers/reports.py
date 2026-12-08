# # # # # # from fastapi import APIRouter, Depends, HTTPException
# # # # # # from sqlalchemy.orm import Session

# # # # # # from app.database import get_db
# # # # # # from app.models import AIReport
# # # # # # from app.agent.orchestrator import generate_report

# # # # # # router = APIRouter(prefix="/api/v1", tags=["reports"])


# # # # # # def _serialize(r: AIReport) -> dict:
# # # # # #     return {
# # # # # #         "id": r.id,
# # # # # #         "patient_id": r.patient_id,
# # # # # #         "prediction_id": r.prediction_id,
# # # # # #         "status": r.status,
# # # # # #         "error_message": r.error_message,
# # # # # #         "created_at": r.created_at.isoformat() if r.created_at else None,
# # # # # #         "report": r.report_json,
# # # # # #     }


# # # # # # # plain `def` on purpose: the Gemini call is blocking, so FastAPI runs it in a worker thread
# # # # # # @router.post("/patients/{patient_id}/reports", status_code=201)
# # # # # # def create_report(patient_id: int, prediction_id: int | None = None,
# # # # # #                   db: Session = Depends(get_db)):
# # # # # #     try:
# # # # # #         report = generate_report(db, patient_id, prediction_id)
# # # # # #     except LookupError as e:
# # # # # #         raise HTTPException(status_code=404, detail=str(e))
# # # # # #     return _serialize(report)


# # # # # # @router.get("/patients/{patient_id}/reports")
# # # # # # def list_reports(patient_id: int, db: Session = Depends(get_db)):
# # # # # #     rows = (db.query(AIReport).filter(AIReport.patient_id == patient_id)
# # # # # #               .order_by(AIReport.created_at.desc()).all())
# # # # # #     return [_serialize(r) for r in rows]


# # # # # # @router.get("/reports/{report_id}")
# # # # # # def get_report(report_id: int, db: Session = Depends(get_db)):
# # # # # #     r = db.get(AIReport, report_id)
# # # # # #     if r is None:
# # # # # #         raise HTTPException(status_code=404, detail="Report not found")
# # # # # #     return _serialize(r)

# # # # # # @router.post("/reports/generate/{prediction_id}", status_code=201)
# # # # # # def generate_for_prediction(prediction_id: int, db: Session = Depends(get_db)):
# # # # # #     pred = db.get(Prediction, prediction_id)
# # # # # #     if pred is None:
# # # # # #         raise HTTPException(status_code=404, detail="Prediction not found")
# # # # # #     try:
# # # # # #         report = generate_report(db, pred.patient_id, pred.id)
# # # # # #     except LookupError as e:
# # # # # #         raise HTTPException(status_code=404, detail=str(e))
# # # # # #     return _serialize(report)


# # # # # from fastapi import APIRouter, Depends, HTTPException, Query
# # # # # from sqlalchemy import select
# # # # # from sqlalchemy.orm import Session

# # # # # from app.agent.context_builder import build_context
# # # # # from app.agent.orchestrator import active_model, generate_report, response_for
# # # # # from app.agent.report_tools import AgentTools
# # # # # from app.database import get_db
# # # # # from app.dependencies import get_current_user          # <- use YOUR existing auth dependency
# # # # # from app.models import AIReport, Patient, Prediction
# # # # # from app.schemas.report_schema import GenerateReportRequest

# # # # # router = APIRouter(prefix="/api/v1/reports", tags=["reports"])


# # # # # def resolve_patient(db: Session, patient_id: int | None, dataset_patient_id: int | None) -> int:
# # # # #     """Exactly one id type must be given, so a report can never be made for the wrong patient."""
# # # # #     if (patient_id is None) == (dataset_patient_id is None):
# # # # #         raise HTTPException(422, "Give exactly one of patient_id or dataset_patient_id.")
# # # # #     if patient_id is not None:
# # # # #         found = db.scalar(select(Patient.id).where(Patient.id == patient_id))
# # # # #     else:
# # # # #         found = db.scalar(select(Patient.id).where(Patient.dataset_patient_id == dataset_patient_id))
# # # # #     if found is None:
# # # # #         raise HTTPException(404, "Patient not found.")
# # # # #     return found


# # # # # @router.post("/generate")
# # # # # def generate(body: GenerateReportRequest, db: Session = Depends(get_db), user=Depends(get_current_user)):
# # # # #     pid = resolve_patient(db, body.patient_id, body.dataset_patient_id)
# # # # #     return generate_report(db, user.id, pid, body.prediction_hour, regenerate=body.regenerate)


# # # # # @router.get("/preview-context")
# # # # # def preview_context(prediction_hour: int, patient_id: int | None = None, dataset_patient_id: int | None = None,
# # # # #                     db: Session = Depends(get_db), user=Depends(get_current_user)):
# # # # #     """Debug helper: the exact evidence Gemini would receive. Calls no AI."""
# # # # #     pid = resolve_patient(db, patient_id, dataset_patient_id)
# # # # #     try:
# # # # #         return build_context(AgentTools(db, active_model(db)), pid, prediction_hour, [])
# # # # #     except LookupError as e:
# # # # #         raise HTTPException(404, str(e))


# # # # # @router.get("/by-prediction")
# # # # # def latest_for_prediction(prediction_hour: int, patient_id: int | None = None,
# # # # #                           dataset_patient_id: int | None = None,
# # # # #                           db: Session = Depends(get_db), user=Depends(get_current_user)):
# # # # #     pid = resolve_patient(db, patient_id, dataset_patient_id)
# # # # #     row = db.scalar(
# # # # #         select(AIReport).join(Prediction, Prediction.id == AIReport.prediction_id)
# # # # #         .where(AIReport.patient_id == pid, Prediction.prediction_hour == prediction_hour,
# # # # #                AIReport.status == "completed").order_by(AIReport.id.desc()).limit(1))
# # # # #     if row is None:
# # # # #         raise HTTPException(404, "No report has been generated for this prediction.")
# # # # #     return response_for(row, cached=True)


# # # # # @router.get("")
# # # # # def list_reports(patient_id: int | None = None, dataset_patient_id: int | None = None,
# # # # #                  limit: int = Query(20, le=100), db: Session = Depends(get_db), user=Depends(get_current_user)):
# # # # #     pid = resolve_patient(db, patient_id, dataset_patient_id)
# # # # #     rows = db.execute(
# # # # #         select(AIReport, Prediction.prediction_hour).join(Prediction, Prediction.id == AIReport.prediction_id)
# # # # #         .where(AIReport.patient_id == pid).order_by(AIReport.id.desc()).limit(limit)).all()
# # # # #     return [{"report_id": r.id, "prediction_hour": h, "status": r.status, "risk_trend": r.risk_trend,
# # # # #              "created_at": r.created_at.isoformat() if r.created_at else None, "gemini_model": r.gemini_model}
# # # # #             for r, h in rows]


# # # # # @router.get("/{report_id}")
# # # # # def get_report(report_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
# # # # #     row = db.get(AIReport, report_id)
# # # # #     if row is None:
# # # # #         raise HTTPException(404, "Report not found.")
# # # # #     return response_for(row, cached=True)


# # # # from fastapi import APIRouter, Depends, HTTPException, Query
# # # # from sqlalchemy import select
# # # # from sqlalchemy.orm import Session

# # # # from app.agent.context_builder import build_context
# # # # from app.agent.orchestrator import active_model, generate_report, response_for
# # # # from app.agent.tools import AgentTools
# # # # from app.database import get_db
# # # # from app.dependencies import get_current_user          # <- use YOUR existing auth dependency
# # # # from app.models import AIReport, Patient, Prediction
# # # # from app.schemas.report_schema import GenerateReportRequest

# # # # router = APIRouter(prefix="/api/v1/reports", tags=["reports"])


# # # # def resolve_patient(db: Session, patient_id: int | None, dataset_patient_id: int | None) -> int:
# # # #     """Exactly one id type must be given, so a report can never be made for the wrong patient."""
# # # #     if (patient_id is None) == (dataset_patient_id is None):
# # # #         raise HTTPException(422, "Give exactly one of patient_id or dataset_patient_id.")
# # # #     if patient_id is not None:
# # # #         found = db.scalar(select(Patient.id).where(Patient.id == patient_id))
# # # #     else:
# # # #         found = db.scalar(select(Patient.id).where(Patient.dataset_patient_id == dataset_patient_id))
# # # #     if found is None:
# # # #         raise HTTPException(404, "Patient not found.")
# # # #     return found


# # # # @router.post("/generate")
# # # # def generate(body: GenerateReportRequest, db: Session = Depends(get_db), user=Depends(get_current_user)):
# # # #     pid = resolve_patient(db, body.patient_id, body.dataset_patient_id)
# # # #     return generate_report(db, user.id, pid, body.prediction_hour, regenerate=body.regenerate)


# # # # @router.get("/preview-context")
# # # # def preview_context(prediction_hour: int, patient_id: int | None = None, dataset_patient_id: int | None = None,
# # # #                     db: Session = Depends(get_db), user=Depends(get_current_user)):
# # # #     """Debug helper: the exact evidence Gemini would receive. Calls no AI."""
# # # #     pid = resolve_patient(db, patient_id, dataset_patient_id)
# # # #     try:
# # # #         return build_context(AgentTools(db, active_model(db)), pid, prediction_hour, [])
# # # #     except LookupError as e:
# # # #         raise HTTPException(404, str(e))


# # # # @router.get("/by-prediction")
# # # # def latest_for_prediction(prediction_hour: int, patient_id: int | None = None,
# # # #                           dataset_patient_id: int | None = None,
# # # #                           db: Session = Depends(get_db), user=Depends(get_current_user)):
# # # #     pid = resolve_patient(db, patient_id, dataset_patient_id)
# # # #     row = db.scalar(
# # # #         select(AIReport).join(Prediction, Prediction.id == AIReport.prediction_id)
# # # #         .where(AIReport.patient_id == pid, Prediction.prediction_hour == prediction_hour,
# # # #                AIReport.status == "completed").order_by(AIReport.id.desc()).limit(1))
# # # #     if row is None:
# # # #         raise HTTPException(404, "No report has been generated for this prediction.")
# # # #     return response_for(row, cached=True)


# # # # @router.get("")
# # # # def list_reports(patient_id: int | None = None, dataset_patient_id: int | None = None,
# # # #                  limit: int = Query(20, le=100), db: Session = Depends(get_db), user=Depends(get_current_user)):
# # # #     pid = resolve_patient(db, patient_id, dataset_patient_id)
# # # #     rows = db.execute(
# # # #         select(AIReport, Prediction.prediction_hour).join(Prediction, Prediction.id == AIReport.prediction_id)
# # # #         .where(AIReport.patient_id == pid).order_by(AIReport.id.desc()).limit(limit)).all()
# # # #     return [{"report_id": r.id, "prediction_hour": h, "status": r.status, "risk_trend": r.risk_trend,
# # # #              "created_at": r.created_at.isoformat() if r.created_at else None, "gemini_model": r.gemini_model}
# # # #             for r, h in rows]


# # # # @router.get("/{report_id}")
# # # # def get_report(report_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
# # # #     row = db.get(AIReport, report_id)
# # # #     if row is None:
# # # #         raise HTTPException(404, "Report not found.")
# # # #     return response_for(row, cached=True)


# # # from fastapi import APIRouter, Depends, HTTPException
# # # from sqlalchemy.orm import Session

# # # from app.agent.orchestrator import generate_report
# # # from app.database import get_db
# # # from app.models import AIReport, Prediction

# # # router = APIRouter(prefix="/api/v1", tags=["reports"])


# # # def _serialize(r: AIReport) -> dict:
# # #     return {
# # #         "id": r.id,
# # #         "patient_id": r.patient_id,
# # #         "prediction_id": r.prediction_id,
# # #         "status": r.status,
# # #         "error_message": r.error_message,
# # #         "created_at": r.created_at.isoformat() if r.created_at else None,
# # #         "report": r.report_json,
# # #     }


# # # # Plain `def` on purpose: the Gemini call blocks, so FastAPI runs it in a worker thread.
# # # @router.post("/patients/{patient_id}/reports", status_code=201)
# # # def create_report(patient_id: int, prediction_id: int | None = None,
# # #                   db: Session = Depends(get_db)):
# # #     try:
# # #         report = generate_report(db, patient_id, prediction_id)
# # #     except LookupError as e:
# # #         raise HTTPException(status_code=404, detail=str(e))
# # #     return _serialize(report)


# # # @router.post("/reports/generate/{prediction_id}", status_code=201)
# # # def generate_for_prediction(prediction_id: int, db: Session = Depends(get_db)):
# # #     pred = db.get(Prediction, prediction_id)
# # #     if pred is None:
# # #         raise HTTPException(status_code=404, detail="Prediction not found")
# # #     try:
# # #         report = generate_report(db, pred.patient_id, pred.id)
# # #     except LookupError as e:
# # #         raise HTTPException(status_code=404, detail=str(e))
# # #     return _serialize(report)


# # # @router.get("/patients/{patient_id}/reports")
# # # def list_reports(patient_id: int, db: Session = Depends(get_db)):
# # #     rows = (db.query(AIReport).filter(AIReport.patient_id == patient_id)
# # #               .order_by(AIReport.created_at.desc()).all())
# # #     return [_serialize(r) for r in rows]


# # # @router.get("/reports/{report_id}")
# # # def get_report(report_id: int, db: Session = Depends(get_db)):
# # #     r = db.get(AIReport, report_id)
# # #     if r is None:
# # #         raise HTTPException(status_code=404, detail="Report not found")
# # #     return _serialize(r)


# # import logging

# # from fastapi import APIRouter, Depends, HTTPException
# # from sqlalchemy.orm import Session

# # from app.agent.orchestrator import generate_report
# # from app.database import get_db
# # from app.models import AIReport, Prediction

# # log = logging.getLogger(__name__)
# # router = APIRouter(prefix="/api/v1", tags=["reports"])


# # def _serialize(r: AIReport) -> dict:
# #     return {
# #         "id": r.id,
# #         "patient_id": r.patient_id,
# #         "prediction_id": r.prediction_id,
# #         "status": r.status,
# #         "error_message": r.error_message,
# #         "created_at": r.created_at.isoformat() if r.created_at else None,
# #         "report": r.report_json,
# #     }


# # def _run(db: Session, patient_id: int, prediction_id: int | None):
# #     try:
# #         return generate_report(db, patient_id, prediction_id)
# #     except LookupError as e:
# #         raise HTTPException(status_code=404, detail=str(e))
# #     except Exception as e:
# #         db.rollback()
# #         log.exception("Report generation crashed")
# #         raise HTTPException(status_code=500, detail=f"Report generation crashed: {type(e).__name__}: {e}")


# # # Plain `def` on purpose: the Gemini call blocks, so FastAPI runs it in a worker thread.
# # @router.post("/patients/{patient_id}/reports", status_code=201)
# # def create_report(patient_id: int, prediction_id: int | None = None,
# #                   db: Session = Depends(get_db)):
# #     return _serialize(_run(db, patient_id, prediction_id))


# # @router.post("/reports/generate/{prediction_id}", status_code=201)
# # def generate_for_prediction(prediction_id: int, db: Session = Depends(get_db)):
# #     pred = db.get(Prediction, prediction_id)
# #     if pred is None:
# #         raise HTTPException(status_code=404, detail="Prediction not found")
# #     return _serialize(_run(db, pred.patient_id, pred.id))


# # @router.get("/patients/{patient_id}/reports")
# # def list_reports(patient_id: int, db: Session = Depends(get_db)):
# #     rows = (db.query(AIReport).filter(AIReport.patient_id == patient_id)
# #               .order_by(AIReport.created_at.desc()).all())
# #     return [_serialize(r) for r in rows]


# # @router.get("/reports/{report_id}")
# # def get_report(report_id: int, db: Session = Depends(get_db)):
# #     r = db.get(AIReport, report_id)
# #     if r is None:
# #         raise HTTPException(status_code=404, detail="Report not found")
# #     return _serialize(r)




# import logging

# from fastapi import APIRouter, Depends, HTTPException
# from sqlalchemy.orm import Session

# from app.agent.orchestrator import generate_report
# from app.database import get_db
# from app.models import AIReport, Prediction

# log = logging.getLogger(__name__)
# router = APIRouter(prefix="/api/v1", tags=["reports"])


# def _serialize(r: AIReport) -> dict:
#     return {
#         "id": r.id,
#         "patient_id": r.patient_id,
#         "prediction_id": r.prediction_id,
#         "status": r.status,
#         "error_message": r.error_message,
#         "created_at": r.created_at.isoformat() if r.created_at else None,
#         "report": r.report_json,
#     }


# def _run(db: Session, patient_id: int, prediction_id: int | None):
#     try:
#         return generate_report(db, patient_id, prediction_id)
#     except LookupError as e:
#         raise HTTPException(status_code=404, detail=str(e))
#     except Exception as e:
#         db.rollback()
#         log.exception("Report generation crashed")
#         raise HTTPException(status_code=500,
#                             detail=f"Report generation crashed: {type(e).__name__}: {e}")


# # Plain `def` on purpose: the Gemini call blocks, so FastAPI runs it in a worker thread.
# @router.post("/patients/{patient_id}/reports", status_code=201)
# def create_report(patient_id: int, prediction_id: int | None = None,
#                   db: Session = Depends(get_db)):
#     return _serialize(_run(db, patient_id, prediction_id))


# @router.post("/reports/generate/{prediction_id}", status_code=201)
# def generate_for_prediction(prediction_id: int, db: Session = Depends(get_db)):
#     pred = db.get(Prediction, prediction_id)
#     if pred is None:
#         raise HTTPException(status_code=404, detail="Prediction not found")
#     return _serialize(_run(db, pred.patient_id, pred.id))


# @router.get("/patients/{patient_id}/reports")
# def list_reports(patient_id: int, db: Session = Depends(get_db)):
#     rows = (db.query(AIReport).filter(AIReport.patient_id == patient_id)
#               .order_by(AIReport.created_at.desc()).all())
#     return [_serialize(r) for r in rows]


# @router.get("/reports/{report_id}")
# def get_report(report_id: int, db: Session = Depends(get_db)):
#     r = db.get(AIReport, report_id)
#     if r is None:
#         raise HTTPException(status_code=404, detail="Report not found")
#     return _serialize(r)


import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.agent.gemini_client import GeminiConfigError, GeminiUnavailableError
from app.agent.orchestrator import generate_report
from app.database import get_db
from app.models import AIReport, Prediction

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["reports"])


def _serialize(r: AIReport) -> dict:
    return {
        "id": r.id,
        "patient_id": r.patient_id,
        "prediction_id": r.prediction_id,
        "status": r.status,
        "error_message": r.error_message,
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "report": r.report_json,
    }


def _run(db: Session, patient_id: int, prediction_id: int | None):
    try:
        return generate_report(db, patient_id, prediction_id)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except GeminiUnavailableError as e:
        raise HTTPException(status_code=503, detail=str(e))
    except GeminiConfigError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        db.rollback()
        log.exception("Report generation crashed")
        raise HTTPException(status_code=500,
                            detail=f"Report generation crashed: {type(e).__name__}: {e}")


# Plain `def` on purpose: the Gemini call blocks, so FastAPI runs it in a worker thread.
@router.post("/patients/{patient_id}/reports", status_code=201)
def create_report(patient_id: int, prediction_id: int | None = None,
                  db: Session = Depends(get_db)):
    return _serialize(_run(db, patient_id, prediction_id))


@router.post("/reports/generate/{prediction_id}", status_code=201)
def generate_for_prediction(prediction_id: int, db: Session = Depends(get_db)):
    pred = db.get(Prediction, prediction_id)
    if pred is None:
        raise HTTPException(status_code=404, detail="Prediction not found")
    return _serialize(_run(db, pred.patient_id, pred.id))


@router.get("/patients/{patient_id}/reports")
def list_reports(patient_id: int, db: Session = Depends(get_db)):
    rows = (db.query(AIReport).filter(AIReport.patient_id == patient_id)
              .order_by(AIReport.created_at.desc()).all())
    return [_serialize(r) for r in rows]


@router.get("/reports/{report_id}")
def get_report(report_id: int, db: Session = Depends(get_db)):
    r = db.get(AIReport, report_id)
    if r is None:
        raise HTTPException(status_code=404, detail="Report not found")
    return _serialize(r)