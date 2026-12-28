import asyncio
import base64
import json
from pathlib import Path
import secrets
import sqlite3

import pandas as pd
import pytest

from ai_engine.tests.test_controlled_api import request, SOURCE
from backend.access import Guard, credentials
from backend.inventory import verify
from backend.main import app
from backend.routers import analytics
from backend.services import database


@pytest.fixture(autouse=True)
def sandbox(tmp_path,monkeypatch):
    monkeypatch.setattr(database,"DATABASE_PATH",tmp_path/"acceptance.db")
    monkeypatch.setattr(analytics,"latest_results",None)
    monkeypatch.delenv("SENTRIX_FEED",raising=False)


def test_upload_to_report(tmp_path):
    data = pd.read_csv(SOURCE).iloc[:1].drop(columns=["Attack_Label","Attack_Family"])
    code, batch=asyncio.run(request("/predict",data.to_csv(index=False)))
    assert code==200 and batch["incidents_created"]==1
    prediction=batch["results"][0]
    case="/incidents/"+str(prediction["incident"]["incident_id"])
    assert prediction["attack_candidates"] and prediction["ai_explanation"]
    logs="".join(f"2026-01-01 10:0{i}:00 | lab | 4625 | demo | 192.0.2.1 | failed\n" for i in range(3))
    code,preview=asyncio.run(request("/evidence/preview/windows?zone=UTC",logs,"../../outside.log"))
    assert code==200 and not (tmp_path/"outside.log").exists()
    assert all(r["log_source"]=="security.log" for r in preview["events"])
    refs=asyncio.run(request("/evidence/",payload=preview["events"]))[1]["references"]
    assert asyncio.run(request(case+"/evidence/"+refs[-1],method="POST"))[1]["linked"]
    before=asyncio.run(request(case+"/report"))[1]
    assert before["triage"]["points"]["correlation"]==15
    assert before["attack_candidates"]==prediction["attack_candidates"]
    assert before["model_evidence"]==prediction["model_evidence"]
    assert asyncio.run(request(case+"/assessment",method="POST"))[0]==200
    assert asyncio.run(request(case+"/status",method="PUT",payload=dict(
        status="FALSE_POSITIVE",analyst_notes="Fixture evidence only")))[0]==200
    assert asyncio.run(request(case+"/answer?question=why"))[1]["answers"][0]["evidence"]==refs
    report=asyncio.run(request(case+"/report"))[1]
    exported=tmp_path/"report.json"
    exported.write_text(json.dumps(report,allow_nan=False))
    restored=json.loads(exported.read_text())
    assert restored["status"]=="FALSE_POSITIVE" and restored["history"][-1]["actor"]=="local"
    assert "raw_event" not in exported.read_text()
    with database.get_connection() as db:
        for sql in ["UPDATE case_history SET notes='edited'","DELETE FROM case_authors"]:
            with pytest.raises(sqlite3.IntegrityError):
                db.execute(sql)


def test_upload_limits():
    for text,status in [("Dst Port,Dst Port\n1,2",422),("Dst Port\n1,2",422),
                        ("Dst Port\n1\0",422),("Dst Port\n"+"1\n"*2001,413)]:
        assert asyncio.run(request("/predict",text))[0]==status
    assert asyncio.run(request("/predict","x",extra=[(b"content-length",b"8388609")]))[0]==413
    assert asyncio.run(request("/predict","x",extra=[(b"content-length",b"1")]))[0]==400
    assert asyncio.run(request("/predict","x",extra=[(b"content-length",b"1")]*2))[0]==400
    assert asyncio.run(request("/predict","x"*8388609))[0]==413
    assert not database.DATABASE_PATH.exists()


def test_real_roles(tmp_path,monkeypatch):
    from backend.services.incident_service import create_incident
    case=create_incident(0,"Bot","Bot",.7,"HIGH","LOW",True)
    accounts=tmp_path/"accounts"
    users={name:dict(role=name,token=secrets.token_urlsafe(36)) for name in ("analyst","viewer")}
    accounts.write_text(json.dumps(users))
    monkeypatch.setenv("SENTRIX_USERS_FILE",str(accounts))
    monkeypatch.setenv("SENTRIX_MODE","staging")
    monkeypatch.setenv("SENTRIX_HOST","stage.test")
    from fastapi import FastAPI
    from backend.routers.casebook import router
    guarded=FastAPI()
    guarded.include_router(router)
    guarded.add_middleware(Guard)
    def call(role,token=None):
        payload=dict(kind="decision",text="test")
        secret=token or users[role]["token"]
        auth=base64.b64encode((role+":"+secret).encode())
        headers=[(b"host",b"stage.test"),(b"authorization",b"Basic "+auth),
                 (b"content-length",str(len(json.dumps(payload))).encode())]
        return asyncio.run(request(f"/incidents/{case}/notes",payload=payload,extra=headers,application=guarded))
    assert call("analyst","incorrect")[0]==401 and call("viewer")[0]==403
    assert call("analyst")[0]==200
    with database.get_connection() as db:
        assert [row[0] for row in db.execute("SELECT actor FROM case_authors")]==["analyst"]
    accounts.write_text(json.dumps({"other":users["analyst"],"analyst":users["analyst"]}))
    with pytest.raises(ValueError):
        credentials()


def test_inventory_refuses_untrusted_bytes(tmp_path):
    root=Path(__file__).resolve().parents[2]
    for filename in json.loads((root/"ops/models.json").read_text()):
        (tmp_path/filename).write_bytes(b"invalid")
    with pytest.raises(RuntimeError,match="Unexpected model bytes"):
        verify(tmp_path)


def test_parent_process():
    data="2026-01-01 01:02:03 | lab | 4688 | user | 192.0.2.2 | ParentProcess=desktop Process=editor"
    result=asyncio.run(request("/evidence/preview/windows?zone=UTC",data))[1]["events"][0]
    assert result["parent_process"]=="desktop" and result["process_name"]=="editor"


def test_entity_history_and_report():
    from backend.services.incident_service import create_incident
    from backend.services.event_memory import remember
    from backend.schemas.security_event import SecurityEvent
    def event(n,kind):
        return SecurityEvent(event_id=str(n),timestamp=str(1700000000+60*n),source_type="linux",
            log_source="demo",event_type=kind,username="alex",hostname="lab",domain="EXAMPLE.TEST.",
            sha256="A"*64,source_ip="192.0.2.10")
    old=create_incident(1,"Brute Force","SSH-Bruteforce",.77,"HIGH","LOW",False)
    new=create_incident(2,"Brute Force","SSH-Bruteforce",.75,"HIGH","LOW",False)
    prior=remember([event(i,"authentication_success") for i in range(11)],approved_normal=True)
    refs=remember([event(i,"authentication_failure") for i in range(11,14)]+[event(14,"authentication_success")])
    def link(case,ref):
        return asyncio.run(request(f"/incidents/{case}/evidence/{ref}",method="POST"))[1]
    link(old,prior[0])
    asyncio.run(request(f"/incidents/{old}/status",method="PUT",payload={"status":"RESOLVED"}))
    for ref in refs[-2:]:
        assert link(new,ref)["linked"]
    report=asyncio.run(request(f"/incidents/{new}/report"))[1]
    assert report["story"]["success_refs"]==[refs[-1]] and len(report["findings"])==1
    assert report["related_cases"][0]["shared_candidates"]==["T1110"]
    assert report["triage"]["points"]["progression"]==5
    assert report["triage"]["points"]["related_review"]==3
    assert {item["kind"] for item in report["indicators"]}=={"ip","domain","sha256"}
    person=next(item for item in report["entities"] if item["category"]=="username" and item["ref"]==refs[-1])
    assert person["event_count"]==15 and person["suspicious_count"]==3
    assert person["first_seen"]<person["last_seen"] and person["deviation"]==0
    assert report["novelty"] and report["report_version"]==2


def test_unrelated_failures_do_not_merge():
    from backend.services.event_memory import remember, investigate
    from backend.schemas.security_event import SecurityEvent
    rows=[SecurityEvent(event_id=str(i),timestamp=str(1700000000+i),source_type="linux",
            log_source="test",event_type="authentication_failure",domain="service.test",username=str(i))
            for i in range(5)]
    assert not investigate(remember(rows)[-1])["findings"]


def test_rehearsal(tmp_path,monkeypatch):
    from ops.backup import snapshot
    from ops.recover import restore
    from backend.services.incident_service import create_incident
    from backend.services.event_memory import remember
    from backend.schemas.security_event import SecurityEvent
    case=create_incident(1,"Bot","Bot",.6,"HIGH","LOW",True)
    ref=remember([SecurityEvent(event_id="1",source_type="linux",log_source="fixture",timestamp="1700000000")])[0]
    asyncio.run(request(f"/incidents/{case}/evidence/{ref}",method="POST"))
    backup=tmp_path/"snap.db"
    snapshot(database.DATABASE_PATH,backup)
    asyncio.run(request(f"/incidents/{case}/status",method="PUT",payload=dict(status="RESOLVED")))
    assert asyncio.run(request(f"/incidents/{case}/report"))[1]["status"]=="RESOLVED"
    target=restore(backup,tmp_path/"fresh")
    with pytest.raises(FileExistsError):
        restore(backup,tmp_path/"fresh")
    monkeypatch.setattr(database,"DATABASE_PATH",target)
    report=asyncio.run(request(f"/incidents/{case}/report"))[1]
    assert report["status"]=="OPEN" and report["linked"]==[ref]
    assert report["history"][0]["actor"]=="local"


def test_probe_failure(monkeypatch):
    from ops import probe
    class Down:
        def open(self,*args,**kwargs):
            raise TimeoutError()
    monkeypatch.setattr(probe,"build_opener",lambda *args: Down())
    assert not probe.probe()


def test_reference_contrast():
    from ai_engine.evaluation.controlled import partition
    frame=pd.read_csv(SOURCE)
    x,parts,_=partition(frame)
    refs=x.loc[parts[0][::40]].to_dict("records")
    def explain(items):
        code,result=asyncio.run(request("/explain/family",payload=items))
        assert code==200
        return result
    report=explain(refs)
    assert report["contrast"]["verified"] and report["contrast"]["different_fields"]>0
    assert report["contrast"]["alternative_family"]!=report["family"]
    assert report["contrast"]==explain([refs[0]]+refs[1:][::-1])["contrast"]
    assert 0<=report["reliability"]["score"]<=1
    constant=explain([refs[0]]*11)
    assert not constant["contrast"]["available"] and constant["reliability"]["score"]==0


def test_synthetic_baselines(tmp_path):
    from scripts.behavior_control import run
    from scripts.approve_baseline import approve
    from backend.services.event_memory import investigate
    result=run()
    for item in result.values():
        assert item["matrix"]==[[9,1],[1,9]]
    target=tmp_path/"baseline.json"
    data=[dict(event_id=str(i),source_type="linux",log_source="fixture",username="normal",
               timestamp=str(1700000000+i),event_type="authentication_success") for i in range(12)]
    target.write_text(json.dumps(data))
    assert investigate(approve(target)[-1])["entities"][0]["baseline_count"]==11
    data[0]["event_type"]="authentication_failure"
    target.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        approve(target)


def test_pdf_export(tmp_path,monkeypatch):
    from io import BytesIO
    from pypdf import PdfReader
    from scripts.replay_console import seed
    monkeypatch.setattr(app.state,"synthetic",False,raising=False)
    seed()
    asyncio.run(request("/incidents/3/status",method="PUT",payload=dict(
        status="FALSE_POSITIVE", analyst_notes="Owner confirmed <demo> & approved.")))
    code,data=asyncio.run(request("/incidents/3/brief.pdf"))
    assert code==200 and data.startswith(b"%PDF")
    pages=PdfReader(BytesIO(data)).pages
    text=" ".join(p.extract_text() for p in pages)
    for expected in ("SYNTHETIC REPLAY","FALSE_POSITIVE","T1110","Owner confirmed <demo> & approved.","authentication_success"):
        assert expected in text
    assert "raw_event" not in text
    assert asyncio.run(request("/incidents/999/brief.pdf"))[0]==404


def test_defensive_outlook():
    from backend.services.incident_service import create_incident
    from backend.services.event_memory import remember
    from backend.services.outlook import outlook
    from backend.schemas.security_event import SecurityEvent
    def row(i,user="one"):
        return SecurityEvent(event_id=str(i),timestamp=str(1700000000+i*10),source_type="linux",
                             log_source="fixture",username=user,event_type="login" if i%2==0 else "logout")
    refs=remember([row(i) for i in range(30)])
    assert not outlook(refs[18])["available"]
    assert not outlook(remember([row(50,"other")])[0])["available"]
    summary=outlook(refs[20])
    assert summary["observations"]==10 and summary["frequencies"]=={"logout":1.0}
    assert all(r in refs[:20] for pair in summary["support"] for r in pair)
    case=create_incident(3,"Bot","Bot",.9,"HIGH","LOW",False)
    url=f"/incidents/{case}"
    assert asyncio.run(request(url+"/answer?question=outlook"))[1]["insufficient_evidence"]
    asyncio.run(request(url+"/evidence/"+refs[20],method="POST"))
    assert "10 historical pairs" in asyncio.run(request(url+"/answer?question=outlook"))[1]["answer"]
    assert asyncio.run(request(url+"/report"))[1]["outlook"]==summary
    for name in ["history","indicators"]:
        assert asyncio.run(request(url+"/answer?question="+name))[0]==200


def test_firewall_categories():
    from backend.ingestion.ingestion_service import ingest_file
    events=ingest_file(str(SOURCE.parent/"firewall/firewall.log"))
    assert {"brute force","ddos","port scan"} <= {e.category for e in events}


def test_dns_preview():
    raw=("#fields\tts\tuid\tid.orig_h\tid.resp_h\tquery\tqtype_name\trcode_name\n"
         "1700000000\tdemo\t192.0.2.1\t192.0.2.2\tEXAMPLE.TEST.\tA\tNXDOMAIN\n")
    code,view=asyncio.run(request("/evidence/preview/zeek",raw,"dns.log"))
    assert code==200
    e=view["events"][0]
    assert (e["event_type"],e["domain"],e["category"],e["status"])==("dns_query","example.test","A","NXDOMAIN")
    ref=asyncio.run(request("/evidence/",payload=[e]))[1]["references"][0]
    detail=asyncio.run(request("/evidence/"+ref))[1]
    assert any(item["identity"]=="example.test" for item in detail["entities"])
