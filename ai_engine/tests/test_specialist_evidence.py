import asyncio
from io import BytesIO
import pandas as pd
import pytest
from pypdf import PdfReader
from ai_engine.tests.test_controlled_api import request, SOURCE, database, analytics


def test_routed_attributions(tmp_path,monkeypatch):
    monkeypatch.setattr(database,"DATABASE_PATH",tmp_path/"test.db")
    monkeypatch.setattr(analytics,"latest_results",None)
    x=pd.read_csv(SOURCE).groupby("Attack_Label").head(4).reset_index(drop=True)
    code,payload=asyncio.run(request("/predict",x.to_csv(index=False)))
    assert code==200
    seen=set()
    for output in payload["results"]:
        e=output["model_evidence"]
        if e["scope"]!="specialist":
            assert "verified" not in e
            continue
        assert e["verified"] and e["score_error"]<=1e-5
        assert e["features"]==output["top_contributing_features"]
        assert all("value" not in f for f in e["features"])
        assert e["total"]==pytest.approx(e["base"]+e["remainder"]+sum(
            f["contribution"] for f in e["features"]),abs=1e-8)
        if e["family"]=="DDoS":
            assert e["method"]=="FOREST_PATH_DELTA"
            assert e["total"]==pytest.approx(output["stage2_confidence"],abs=.000051)
        else:
            assert e["method"]=="SPECIALIST_TREESHAP"
        if e["family"] not in seen:
            url="/incidents/"+str(output["incident"]["incident_id"])
            assert asyncio.run(request(url+"/report"))[1]["model_evidence"]==e
            pdf=asyncio.run(request(url+"/brief.pdf"))[1]
            assert "Specialist only" in " ".join(p.extract_text() for p in PdfReader(BytesIO(pdf)).pages)
        seen.add(e["family"])
    assert seen=={"DoS","DDoS","Brute Force"}


def test_missing_attribution_does_not_change_decision(tmp_path,monkeypatch):
    from backend.routers import prediction
    monkeypatch.setattr(database,"DATABASE_PATH",tmp_path/"test.db")
    monkeypatch.setattr(analytics,"latest_results",None)
    frame=pd.read_csv(SOURCE).groupby("Attack_Label").head(2)
    def fail(*args):
        raise ArithmeticError("Attribution failed")
    monkeypatch.setattr(prediction,"specialist_evidence",fail)
    code,payload=asyncio.run(request("/predict",frame.to_csv(index=False)))
    assert code==200
    routed=[r for r in payload["results"] if r["model_evidence"]["scope"]=="specialist"]
    assert routed
    for r in routed:
        assert not r["model_evidence"]["verified"] and not r["top_contributing_features"]
        assert r["incident"]["incident_id"] and r["stage2_confidence"] is not None


def test_policy_change_and_cap():
    from backend.routers.casebook import assessment_changes
    def event(i,policy,points):
        return dict(id=i,created_at="2026-01-01",assessment=dict(disposition="context available",
            support=[],links=[],triage=dict(policy=policy,points={"asset":points,"other":95},score=min(100,95+points))))
    history=[event(1,"v1",0),event(2,"v1",16),event(3,"v2",0)]
    first,second=assessment_changes(history)
    assert first["priority_delta"]==5 and "capped" in first["summary"]
    assert second["priority_delta"] is None and not second["factor_changes"]
    assert not assessment_changes([history[0],{"assessment":{"summary":"legacy"}},history[1]])
