# import logging
# from contextlib import asynccontextmanager

# from fastapi import FastAPI
# from fastapi.middleware.cors import CORSMiddleware

# from app.config import settings
# from app.ml.model_loader import load_bundle
# from app.ml.shap_explainer import ShapService, load_saved_explanations
# from app.routers import explanations, predictions
# from app.routers import explanations, patients, predictions
# from app.routers import (
#     alerts, auth, dashboard, explanations, observations,
#     patients, prediction_history, predictions, replay, reports, ui_data
# )
# from fastapi import Depends
# from app.auth_deps import get_current_user
# from app.services.alert_service import evaluate_prediction

# protected = [Depends(get_current_user)]
# log = logging.getLogger("sepsiswatch")


# @asynccontextmanager
# async def lifespan(app: FastAPI):
#     app.state.ml = load_bundle()
#     app.state.shap = None
#     app.state.saved_shap = {}
#     try:
#         app.state.shap = ShapService(app.state.ml)
#     except Exception:
#         log.exception("SHAP engine failed to start; /explanations/compute disabled")
#     try:
#         app.state.saved_shap = load_saved_explanations()
#     except Exception:
#         log.exception("Saved SHAP explanations could not be loaded")
#     yield


# app = FastAPI(title=settings.app_name, lifespan=lifespan)
# app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins,
#                    allow_methods=["*"], allow_headers=["*"])

# app.include_router(auth.router)                                  # public
# app.include_router(patients.router, dependencies=protected)
# app.include_router(predictions.router, dependencies=protected)
# app.include_router(explanations.router, dependencies=protected)
# app.include_router(reports.router, dependencies=protected)
# app.include_router(replay.router, dependencies=protected)
# for r in (patients, observations, prediction_history, predictions, explanations,
#           reports, alerts, replay, dashboard, ui_data):
#     app.include_router(r.router, dependencies=protected)




# @app.get("/api/v1/health")
# def health():
#     return {"status": "ok"}


import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth_deps import get_current_user
from app.config import settings
from app.ml.model_loader import load_bundle
from app.ml.shap_explainer import ShapService, load_saved_explanations
from app.routers import (
    alerts, auth, dashboard, explanations, observations,
    patients, prediction_history, predictions, replay, reports, ui_data,
)
from app.routers import account, workspace


log = logging.getLogger("sepsiswatch")
protected = [Depends(get_current_user)]


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.ml = load_bundle()
    app.state.shap = None
    app.state.saved_shap = {}
    try:
        app.state.shap = ShapService(app.state.ml)
    except Exception:
        log.exception("SHAP engine failed to start; /explanations/compute disabled")
    try:
        app.state.saved_shap = load_saved_explanations()
    except Exception:
        log.exception("Saved SHAP explanations could not be loaded")
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Public: login must not require a token
app.include_router(auth.router)
app.include_router(reports.router)
app.include_router(workspace.router)
app.include_router(account.router)

# Everything else requires a logged-in user
for module in (
    patients, observations, prediction_history, predictions, explanations,
    reports, alerts, replay, dashboard, ui_data,
):
    app.include_router(module.router, dependencies=protected)


@app.get("/api/v1/health")
def health():
    return {"status": "ok"}