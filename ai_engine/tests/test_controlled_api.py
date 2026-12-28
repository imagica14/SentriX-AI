"""Exercise the real multipart ASGI interface without a listening socket."""
import asyncio
import json


import pandas as pd
import pytest

from ai_engine.evaluation.controlled import SOURCE, partition, rank
from backend.main import app
from backend.services import database
from backend.routers import analytics
from backend.ingestion.ingestion_service import ingest_file
from backend.schemas.security_event import SecurityEvent


async def request(path, csv=None, filename="flows.csv", payload=None, method=None, extra=(), application=app):
    body = b""
    headers = []
    if csv is not None:
        body = (f'--boundary\r\nContent-Disposition: form-data; name="file"; filename="{filename}"'
                f'\r\nContent-Type: text/csv\r\n\r\n{csv}\r\n--boundary--\r\n').encode()
        headers = [(b"content-type", b"multipart/form-data; boundary=boundary")]
    if payload is not None:
        body = json.dumps(payload).encode()
        headers = [(b"content-type", b"application/json")]
    messages = []

    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(message):
        messages.append(message)

    path, _, query = path.partition("?")
    headers.extend(extra)
    await application(dict(type="http", method=method or ("POST" if body else "GET"), path=path,
                   scheme="http", query_string=query.encode(), headers=headers, http_version="1.1"),
              receive, send)
    if path.endswith(".pdf") and messages[0]["status"]==200:
        return 200,b"".join(m.get("body",b"") for m in messages)
    return messages[0]["status"], json.loads(b"".join(m.get("body", b"") for m in messages))


def test_api(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "test.db")
    monkeypatch.setattr(analytics, "latest_results", None)
    df = pd.read_csv(SOURCE)
    pair = df.groupby("Attack_Label").head(1)
    for data in (pair[pair.Attack_Label == "Benign"], pair.iloc[:1], pair,
                 pair.drop(columns="Dst Port").assign(extra=123)):
        status, result = asyncio.run(request("/predict", data.to_csv(index=False)))
        assert status == 200 and result["total_records"] == len(data)
        assert all("ai_explanation" in row and "risk_level" in row for row in result["results"])
    for data in ["bad\n1", "Dst Port\n", "Dst Port\ninvalid"]:
        assert asyncio.run(request("/predict", data))[0] == 422
    assert asyncio.run(request("/predict", "bad", "x.txt"))[0] == 400
    assert asyncio.run(request("/analytics/summary"))[1]["total_records_analyzed"] == len(pair)
    status, result = asyncio.run(request("/predict", df.iloc[[2792]].to_csv(index=False)))
    assert status == 200
    review = result["results"][0]
    assert review["review_required"] and review["final_confidence"] is None
    assert review["stage2_confidence"] is None
    for path in ["/health", "/analytics/threats", "/analytics/review-queue", "/incidents/"]:
        assert asyncio.run(request(path))[0] == 200


def test_split():
    df = pd.read_csv(SOURCE)
    x, parts, audit = partition(df)
    assert parts == partition(df)[1]
    assert len(x.loc[sum(parts, [])].drop_duplicates()) == audit["retained"] == sum(map(len, parts))
    assert "Timestamp" not in x
    assert not set(audit["excluded"]).intersection(df.loc[sum(parts, [])].Attack_Label)


@pytest.mark.parametrize("file", ["network_logs.csv", "linux/auth.log", "windows/security.log",
                                  "firewall/firewall.log", "zeek/conn.log"])
def test_ingest(file):
    events = ingest_file(str(SOURCE.parent / file))
    assert events and all(isinstance(e, SecurityEvent) and e.source_type for e in events)


def test_rank():
    baseline = dict(attack={"macro_f1": .89}, family={"macro_f1": .92}, rare_recall=.6,
                    confidence_mae=.2, ms_per_row=1, bytes=15000)
    assert rank(dict(baseline, rare_recall=.7)) > rank(baseline)
    assert rank(dict(baseline, ms_per_row=2)) < rank(baseline)
    assert rank(dict(baseline, attack={"macro_f1": .90}, bytes=30000)) > rank(baseline)


def test_evidence_api(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "test.db")
    data = [e.model_dump() for e in ingest_file(str(SOURCE.parent / "zeek/conn.log"))]
    code, output = asyncio.run(request("/evidence/", payload=data))
    assert code == 200
    ref = output["references"][-1]
    code, detail = asyncio.run(request("/evidence/" + ref))
    assert code == 200 and detail["time_known"]
    assert detail["evidence"][-1]["ref"] == ref
    assert "raw_event" not in detail
    assert asyncio.run(request("/evidence/", payload=[]))[0] == 422
    assert asyncio.run(request("/evidence/unknown"))[0] == 404


def test_family_audit():
    frame = pd.read_csv(SOURCE)
    x, parts, _ = partition(frame)
    records = x.loc[parts[0][:24] + parts[0][-24:]].to_dict("records")
    code, result = asyncio.run(request("/explain/family", payload=records))
    assert code == 200 and result["local_shap"] and result["reference_mean_abs_shap"]
    assert 0 <= result["top_feature_jaccard"] <= 1
    assert asyncio.run(request("/explain/family", payload=records))[1] == result
    assert asyncio.run(request("/explain/family", payload=[{}]*11))[0] == 422


def test_casebook(tmp_path, monkeypatch):
    from backend.services.incident_service import create_incident
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "cases.db")
    case = create_incident(1, "Brute Force", "SSH-Bruteforce", .77, "HIGH", "LOW", True)
    url = f"/incidents/{case}"
    assert asyncio.run(request(url + "/answer"))[0] == 422
    assert asyncio.run(request(url + "/report"))[1]["findings"] == []
    assert asyncio.run(request(url + "/answer?question=why"))[1]["insufficient_evidence"]
    data = [dict(event_id=str(i), timestamp=str(1700000000+i), source_type="linux",
                 username="demo", event_type="authentication_failure", log_source="auth")
            for i in range(3)]
    refs = asyncio.run(request("/evidence/", payload=data))[1]["references"]
    endpoint = url + "/evidence/" + refs[-1]
    assert asyncio.run(request(endpoint, method="POST"))[1]["linked"]
    assert not asyncio.run(request(endpoint, method="POST"))[1]["linked"]
    assert asyncio.run(request(url + "/notes", payload=dict(kind="alternative", text="Test account")))[0] == 200
    review = dict(status="FALSE_POSITIVE", analyst_notes="Confirmed by owner")
    assert asyncio.run(request(url + "/status", payload=review, method="PUT"))[0] == 200
    code, report = asyncio.run(request(url + "/report"))
    assert code == 200 and report["status"] == "FALSE_POSITIVE"
    assert report["findings"][0]["evidence"] == refs
    assert [r["action"] for r in report["history"]] == ["link", "alternative", "review"]
    assert report["history"][-1]["previous_status"] == "OPEN"
    for question in ["why", "alternatives"]:
        answer = asyncio.run(request(url + "/answer?question=" + question))[1]
        assert answer["answers"][0]["evidence"] == refs
    assert asyncio.run(request(url + "/answer?question=status"))[1]["answer"] == "FALSE_POSITIVE"
    assert "false-positive" in asyncio.run(request(url + "/answer?question=next"))[1]["recommendation"]


def test_distinct_uploads(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "test.db")
    monkeypatch.setattr(analytics, "latest_results", None)
    data = pd.read_csv(SOURCE).iloc[[0]]
    csv = data.to_csv(index=False)
    first, replay, other = [
        asyncio.run(request("/predict", body))[1]["results"][0]["incident"]
        for body in [csv, csv, data.assign(sensor="other").to_csv(index=False)]
    ]
    assert first["created"] and other["created"]
    assert not replay["created"] and replay["incident_id"] == first["incident_id"]
    assert first["incident_id"] != other["incident_id"]


def test_intelligence(tmp_path, monkeypatch):
    from backend.services.context import mapping, prioritize
    from backend.services.incident_service import create_incident
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "test.db")
    feed = tmp_path / "feed.json"
    monkeypatch.setenv("SENTRIX_FEED", str(feed))
    items = [dict(kind=k, value=v, source="fixture", verdict="malicious", expires="2099-01-01T00:00:00Z")
             for k, v in [("ip", "192.0.2.42"), ("domain", "example.test"), ("sha256", "a"*64)]]
    feed.write_text(json.dumps(items))
    for item in items:
        code, output = asyncio.run(request("/intelligence/lookup", payload=item))
        assert code == 200 and output["source"] == "fixture" and output["verdict"] == "malicious"
    assert not mapping("Benign", "Benign") and not mapping("DoS", "REVIEW_REQUIRED")
    assert len(mapping("DDoS", "DDOS attack-HOIC")) == 2
    case = create_incident(0, "Brute Force", "SSH-Bruteforce", .8, "HIGH", "LOW", False)
    event = dict(event_id="e", timestamp="1700000000", source_type="linux",
                 log_source="auth", source_ip="192.0.2.42")
    ref = asyncio.run(request("/evidence/", payload=[event]))[1]["references"][0]
    url = f"/incidents/{case}"
    asyncio.run(request(url + "/evidence/" + ref, method="POST"))
    report = asyncio.run(request(url + "/report?criticality=3"))[1]
    assert report["attack_candidates"][0]["id"] == "T1110"
    assert report["triage"]["points"]["indicator"] == 20 and report["triage"]["score"] == 79
    assert report["triage"]["without"]["indicator"] == "HIGH"
    assert report["triage"]["initial_confidence"] == .8
    feed.write_text(json.dumps([dict(items[0], expires="2001-01-01T00:00:00Z")]))
    assert asyncio.run(request("/intelligence/lookup", payload=items[0]))[1]["state"] == "expired"
    feed.write_text("bad")
    assert asyncio.run(request("/intelligence/lookup", payload=items[0]))[1]["state"] == "unavailable"


def test_console(tmp_path, monkeypatch):
    from scripts.replay_console import seed
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "replay.db")
    monkeypatch.setattr(app.state, "synthetic", False, raising=False)
    monkeypatch.setattr(analytics, "latest_results", None)
    seed()
    code, view = asyncio.run(request("/console/data"))
    assert code == 200 and view["synthetic"] and view["latest"] is None
    case = view["cases"][0]["id"]
    url = f"/incidents/{case}"
    report = asyncio.run(request(url + "/report"))[1]
    assert len(report["timeline"]) == 5 and len(report["findings"]) == 1
    assert asyncio.run(request(url+"/status", method="PUT", payload={"status": "INVESTIGATING"}))[0] == 200
    assert asyncio.run(request("/console/data"))[1]["cases"][0]["status"] == "INVESTIGATING"


def test_guard(tmp_path, monkeypatch):
    from backend.access import Guard
    import base64
    users = tmp_path / "users.json"
    users.write_text(json.dumps({r:dict(role=r,token=r+"x"*40) for r in ["viewer","analyst","admin"]}))
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path/"guard.db")
    monkeypatch.setenv("SENTRIX_MODE","staging")
    monkeypatch.setenv("SENTRIX_HOST","stage.test")
    monkeypatch.setenv("SENTRIX_USERS_FILE",str(users))

    async def accepted(scope, receive, send):
        from starlette.responses import JSONResponse
        await JSONResponse({"role": scope["state"]["role"]})(scope, receive, send)

    guarded = Guard(accepted)

    def call(role, path="/metrics", method="GET", extra=()):
        headers = [(b"host",b"stage.test"),(b"content-length",b"0")]
        if role:
            headers.append((b"authorization", b"Basic "+base64.b64encode((role+":"+role+"x"*40).encode())))
        return asyncio.run(request(path, method=method,extra=headers+list(extra),application=guarded))[0]

    assert call(None) == 401 and call("unknown") == 401
    assert call("admin") == 200 and call("analyst") == 403
    assert call("viewer","/predict","POST") == 403
    assert call("analyst","/predict","POST") == 200
    assert call("admin","/predict","POST",[(b"origin", b"https://other.test")]) == 403
    assert asyncio.run(request("/ready")) == (200, {"ready":True})
    assert asyncio.run(request("/metrics"))[0] == 200


def test_history_and_drift(tmp_path, monkeypatch):
    from backend.services.monitor import observe, drift
    from scripts.replay_console import seed
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "context.db")
    monkeypatch.setattr(app.state, "synthetic", False, raising=False)
    seed()
    url = "/incidents/3"
    assert asyncio.run(request(url + "/assessment", method="POST"))[1]["assessment"]["support"]
    asyncio.run(request(url + "/status", method="PUT", payload={"status":"FALSE_POSITIVE"}))
    asyncio.run(request(url + "/assessment", method="POST"))
    snapshots = [e["assessment"] for e in asyncio.run(request(url + "/report"))[1]["history"]
                 if e["action"] == "assessment"]
    assert [e["disposition"] for e in snapshots] == ["context available", "analyst rejected"]
    assert all(e["triage"]["initial_confidence"] == .88 for e in snapshots)
    changes=asyncio.run(request(url+"/report"))[1]["assessment_changes"]
    assert changes[0]["priority_delta"]==0 and changes[0]["disposition"]=="analyst rejected"
    asyncio.run(request(url+"/assessment?criticality=3",method="POST"))
    change=asyncio.run(request(url+"/report"))[1]["assessment_changes"][-1]
    assert change["factor_changes"]=={"asset":16}
    answer=asyncio.run(request(url+"/answer?question=changes"))[1]
    assert "asset +16" in answer["answer"] and len(answer["entries"])==2
    frame = pd.DataFrame({"Predicted_Family":["Bot","Bot"], "Review_Required":[True,False],
                          "Final_Confidence":[None,.9]})
    observe(frame, "first")
    observe(frame, "first")
    assert drift() is None
    observe(frame.assign(Predicted_Family=["Benign","Bot"]), "second")
    assert drift()["distance"] == .5 and drift()["small_sample"]
    from backend.services.monitor import trend
    assert len(trend())==2 and trend()[0]["review"]==.5
    for i in range(14):
        observe(frame.assign(Final_Confidence=None),str(i))
    history=asyncio.run(request("/console/data"))[1]["trend"]
    assert len(history)==12 and history[-1]["mean"] is None
    assert history[-1]["abstained"]==1 and "fingerprint" not in history[-1]


def test_model_evidence(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "evidence.db")
    monkeypatch.setattr(analytics, "latest_results", None)
    csv = pd.read_csv(SOURCE).iloc[[0]].to_csv(index=False)
    output = asyncio.run(request("/predict", csv))[1]["results"][0]
    url = "/incidents/" + str(output["incident"]["incident_id"])
    evidence = asyncio.run(request(url + "/report"))[1]["model_evidence"]
    assert evidence == output["model_evidence"]
    assert evidence["family"] == output["predicted_family"]
    assert all("value" not in item for item in evidence["features"])
    assert evidence["margin"] >= 0 and evidence["alternative"] != evidence["family"]
    assert evidence["alternative"] in asyncio.run(request(url + "/answer?question=contrast"))[1]["answer"]


@pytest.mark.parametrize("kind,file", [("network","network_logs.csv"),("linux","linux/auth.log"),
    ("windows","windows/security.log"),("firewall","firewall/firewall.log"),("zeek","zeek/conn.log")])
def test_upload_preview(tmp_path, monkeypatch, kind, file):
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path/"never-written.db")
    payload=(SOURCE.parent/file).read_text()
    code, result=asyncio.run(request(f"/evidence/preview/{kind}?zone=UTC&year=2026",payload,"../ignored.log"))
    assert code==200 and len(result["events"])==5
    assert all(e["source_type"]==kind and "raw_event" not in e for e in result["events"])
    if kind!="network":
        assert result["unresolved"]==0
    assert not database.DATABASE_PATH.exists()


def test_time_uncertainty():
    from backend.routers.preview import resolve, ZoneInfo
    zone = ZoneInfo("America/New_York")
    for value in ("2026-11-01 01:30:00","2026-03-08 02:30:00","Aug 23 10:15:01"):
        assert resolve(value,zone,None)==value
    assert resolve("Aug 23 10:15:01",zone,2026)=="2026-08-23T14:15:01+00:00"


def test_selection_summary():
    from ai_engine.evaluation.selection import build, compare, ROOT, FOLDERS
    published = json.loads((ROOT/"backend/console/comparison.json").read_text())
    assert build() == published
    for folder in FOLDERS:
        data=json.loads((ROOT/"results/benchmark/controlled"/folder/"report.json").read_text())
        first=compare(data)
        for entry in data["candidates"].values():
            entry["test"]["attack"]["macro_f1"]=0
        assert compare(data)["validation_choice"] == first["validation_choice"]
        assert first["promotion_blockers"]
