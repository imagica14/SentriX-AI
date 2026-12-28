from collections import Counter
from pathlib import Path
import pytest
from backend.ingestion.ingestion_service import detect_source, ingest_file, ingest_files, validate_event
from backend.schemas.security_event import SecurityEvent

SAMPLES = Path(__file__).resolve().parents[2]/"datasets/sample"
FILES = {"linux":"linux/auth.log","windows":"windows/security.log","firewall":"firewall/firewall.log",
         "network":"network_logs.csv","zeek":"zeek/conn.log"}


def test_unified():
    paths=[str(SAMPLES/f) for f in FILES.values()]
    assert [detect_source(p) for p in paths] == list(FILES)
    events=ingest_files(paths)
    assert len(events)==25
    assert len({e.event_id for e in events})==25
    assert Counter(e.source_type for e in events)=={name:5 for name in FILES}
    assert all(e.log_source and e.raw_event and validate_event(e) is e for e in events)
    populated={k for e in events for k,v in e.model_dump().items() if v is not None}
    assert set(SecurityEvent.model_fields)-populated <= {"parent_process","domain","sha256"}
    by_source={k:{e.event_type for e in events if e.source_type==k} for k in FILES}
    auth={"authentication_failure","authentication_success"}
    assert by_source["linux"]==auth|{"privilege_execution"}
    assert by_source["windows"]==auth|{"process_creation","privileged_logon"}
    assert by_source["zeek"]=={f"{p}_connection" for p in ("dns","http","ssh","ssl","network")}
    firewall=[e for e in events if e.source_type=="firewall"]
    assert {e.status for e in firewall}=={"ALLOWED","BLOCKED","DENIED","DROPPED"}
    assert sum(e.event_type=="suspicious_firewall_activity" for e in firewall)==3
    assert all(e.source_ip and e.destination_port is not None for e in events if e.source_type=="network")


def test_invalid_logs(tmp_path):
    assert detect_source("unknown.log")=="unknown"
    with pytest.raises(FileNotFoundError):
        ingest_file(str(tmp_path/"auth.log"))
    for name in ("unknown.log","auth.log"):
        path=tmp_path/name
        path.touch()
        if name=="unknown.log":
            with pytest.raises(ValueError):
                ingest_file(str(path))
        else:
            assert ingest_file(str(path))==[]
    for event in [SecurityEvent(source_type="linux"),SecurityEvent(source_type="invalid",event_id="1",log_source="x")]:
        with pytest.raises(ValueError):
            validate_event(event)
