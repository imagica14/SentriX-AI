import os
import json
from pathlib import Path
from fastapi import APIRouter, Request
from fastapi.responses import FileResponse
from backend.routers import analytics
from backend.services.monitor import drift, summarize, trend
from backend.services.database import get_connection, initialize_database
from contextlib import closing

router = APIRouter(tags=["Console"])
ROOT = Path(__file__).resolve().parents[1] / "console"


@router.get("/console", include_in_schema=False)
def console():
    return FileResponse(ROOT / "index.html")


@router.get("/console.js", include_in_schema=False)
def script():
    return FileResponse(ROOT / "console.js", media_type="text/javascript")


@router.get("/console/data")
def overview(request: Request):
    initialize_database()
    with closing(get_connection()) as db:
        cases = [dict(row) for row in db.execute("""
            SELECT id, predicted_attack, risk_level, status, created_at
            FROM incidents ORDER BY id DESC LIMIT 100""")]
    latest = analytics.latest_results
    health = summarize(latest) if latest is not None else None
    return dict(reviewer=getattr(request.app.state,"reviewer",False), replay_only=getattr(request.app.state,"replay_only",False),profile=os.getenv("SENTRIX_PROFILE","native"),comparison=json.loads((ROOT / "comparison.json").read_text()),
                cases=cases, synthetic=getattr(request.app.state, "synthetic", False),
                latest=health, trend=trend(), drift=drift(), role=getattr(request.state, "role", "local"))


@router.get("/console/flow-template.csv")
def flow_template(request: Request):
    """Build from the same ordered schema as the active classifier."""
    import csv
    import io
    from fastapi.responses import Response
    if getattr(request.app.state,'replay_only',False):
        EXPECTED_FEATURES = ['Dst Port', 'Protocol', 'Flow Duration', 'Tot Fwd Pkts', 'Tot Bwd Pkts', 'TotLen Fwd Pkts', 'TotLen Bwd Pkts', 'Fwd Pkt Len Max', 'Fwd Pkt Len Min', 'Fwd Pkt Len Mean', 'Fwd Pkt Len Std', 'Bwd Pkt Len Max', 'Bwd Pkt Len Min', 'Bwd Pkt Len Mean', 'Bwd Pkt Len Std', 'Flow Byts/s', 'Flow Pkts/s', 'Flow IAT Mean', 'Flow IAT Std', 'Flow IAT Max', 'Flow IAT Min', 'Fwd IAT Tot', 'Fwd IAT Mean', 'Fwd IAT Std', 'Fwd IAT Max', 'Fwd IAT Min', 'Bwd IAT Tot', 'Bwd IAT Mean', 'Bwd IAT Std', 'Bwd IAT Max', 'Bwd IAT Min', 'Fwd PSH Flags', 'Bwd PSH Flags', 'Fwd URG Flags', 'Bwd URG Flags', 'Fwd Header Len', 'Bwd Header Len', 'Fwd Pkts/s', 'Bwd Pkts/s', 'Pkt Len Min', 'Pkt Len Max', 'Pkt Len Mean', 'Pkt Len Std', 'Pkt Len Var', 'FIN Flag Cnt', 'SYN Flag Cnt', 'RST Flag Cnt', 'PSH Flag Cnt', 'ACK Flag Cnt', 'URG Flag Cnt', 'CWE Flag Count', 'ECE Flag Cnt', 'Down/Up Ratio', 'Pkt Size Avg', 'Fwd Seg Size Avg', 'Bwd Seg Size Avg', 'Fwd Byts/b Avg', 'Fwd Pkts/b Avg', 'Fwd Blk Rate Avg', 'Bwd Byts/b Avg', 'Bwd Pkts/b Avg', 'Bwd Blk Rate Avg', 'Subflow Fwd Pkts', 'Subflow Fwd Byts', 'Subflow Bwd Pkts', 'Subflow Bwd Byts', 'Init Fwd Win Byts', 'Init Bwd Win Byts', 'Fwd Act Data Pkts', 'Fwd Seg Size Min', 'Active Mean', 'Active Std', 'Active Max', 'Active Min', 'Idle Mean', 'Idle Std', 'Idle Max', 'Idle Min']
    else:
        from ai_engine.preprocessing.preprocess import EXPECTED_FEATURES
    out = io.StringIO()
    row = csv.DictWriter(out, fieldnames=list(EXPECTED_FEATURES))
    row.writeheader()
    sample = {"Dst Port": 443, "Protocol": 6, "Flow Duration": 1000, "Tot Fwd Pkts": 1, "Tot Bwd Pkts": 1}
    row.writerow({f: sample.get(f, 0) for f in EXPECTED_FEATURES})
    return Response(out.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=synthetic-flow.csv"})


@router.get("/console/mark.svg", include_in_schema=False)
def mark():
    from fastapi.responses import Response
    return Response("""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
    <rect width="64" height="64" rx="15" fill="#0d1c35"/>
    <path fill="none" stroke="#58f3eb" stroke-width="7" d="M50 14H25L13 27 39 37 28 50H13"/>
    <path fill="none" stroke="#ba9aff" stroke-width="6" d="M52 20 39 32 52 46M25 18 34 27M25 42 32 35"/>
    <circle cx="39" cy="32" r="5" fill="#fff"/></svg>""",media_type="image/svg+xml")
