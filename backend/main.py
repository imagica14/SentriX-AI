import os
from contextlib import closing
from fastapi import FastAPI, HTTPException
from backend.access import Guard, COUNTS
from backend.services.database import get_connection

from backend.inventory import verify, require_reviewed_runtime

if os.getenv('SENTRIX_MODE') == 'staging':
    require_reviewed_runtime()

verify()

from backend.routers import prediction
from backend.routers import analytics
from backend.routers import incidents, evidence, family_audit, casebook, intelligence, console, preview


app = FastAPI(
    openapi_url=None if os.getenv("SENTRIX_MODE") == "staging" else "/openapi.json",
    title="SentriX-AI API",
    description=(
        "AI-Powered Hierarchical Network "
        "Intrusion Detection System"
    ),
    version="2.0.0"
)


# ================================================
# BASIC SYSTEM ENDPOINTS
# ================================================

app.add_middleware(Guard)


@app.get("/ready")
def ready():
    try:
        with closing(get_connection()) as db:
            db.execute("SELECT 1").fetchone()
        from ai_engine.inference.predict import stage1_features, stage1_model
        if len(stage1_features) != stage1_model.n_features_in_:
            raise ValueError("Feature mismatch")
    except Exception as exc:
        raise HTTPException(503, "Unavailable") from exc
    return {"ready": True}


@app.get("/metrics")
def metrics():
    return dict(COUNTS)


@app.get("/")
def home():
    return {
        "message": "Welcome to SentriX-AI API",
        "status": "running"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "models": "loaded",
        "ai_engine": "ready"
    }


# ================================================
# AI + SECURITY ROUTERS
# ================================================

# Prediction routes
app.include_router(prediction.router)

# Analytics routes
app.include_router(analytics.router)

# Incident management routes
app.include_router(incidents.router)

app.include_router(evidence.router)
app.include_router(family_audit.router)
app.include_router(casebook.router)
app.include_router(intelligence.router)
app.include_router(console.router)
app.include_router(preview.router)
