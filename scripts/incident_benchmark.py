"""Standalone synthetic progression benchmark. Run as a separate process."""
import json
import tempfile
from pathlib import Path
from backend.schemas.security_event import SecurityEvent
from backend.services import database
from backend.services.event_memory import remember
from backend.services.incident_service import create_incident
from backend.routers.casebook import link, report


def event(n, seconds, user="alex", host="lab-a", ip="192.0.2.10", success=False):
    return SecurityEvent(event_id=str(n), source_type="linux", log_source="fixture",
                         username=user, hostname=host, source_ip=ip,
                         event_type="authentication_success" if success else "authentication_failure",
                         timestamp=None if seconds is None else str(1700000000+seconds))


def fixtures():
    f=[event(i,i*30) for i in range(3)]
    s=event(3,90,success=True)
    # All cases link the last event. Truth is assigned by scenario, never by detector output.
    yield "coherent", True, f+[s]
    yield "reordered", True, f[::-1]+[s]
    yield "mixed_accounts", True, f+[event(8,66,"other"),s]
    yield "success_before_failures", False, f+[event(4,-10,success=True)]
    yield "replayed_failure", False, [f[0],f[0],f[1],s]
    yield "stale_history", False, f+[event(3,1200,success=True)]
    yield "tie_at_success", False, f+[event(3,60,success=True)]
    yield "shared_gateway", False, f+[event(3,90,"other",success=True)]
    yield "different_local_accounts", False, f+[event(3,90,host="lab-b",ip="192.0.2.20",success=True)]
    yield "username_only", False, [event(i,30*i,host=None,ip=None) for i in range(3)]+[s]
    yield "different_sources_one_host", True, f+[event(3,90,ip="192.0.2.20",success=True)]
    yield "same_source_new_host", True, f+[event(3,90,host="lab-b",success=True)]
    yield "missing_time", True, f+[event(3,None,success=True)]
    yield "distributed_no_shared_context", True, f+[event(3,90,host="lab-c",ip="192.0.2.30",success=True)]
    yield "owner_corrected_typing", False, f+[s]
    yield "only_failures", False, f


def evaluate():
    prior=database.DATABASE_PATH
    cases=[]
    try:
        with tempfile.TemporaryDirectory() as tmp:
            for name,truth,events in fixtures():
                database.DATABASE_PATH=Path(tmp)/(name+".db")
                refs=remember(events)
                case=create_incident(0,"Brute Force","SSH-Bruteforce",0.7,"HIGH","LOW",True)
                link(case,refs[-1])
                result=report(case)
                matched=refs[-1] in result["story"]["success_refs"]
                cases.append(dict(case=name,suspicious=truth,linked=matched,
                                  unique_events=len(set(refs)),timed=events[-1].timestamp is not None))
    finally:
        database.DATABASE_PATH=prior
    def count(y,p):
        return sum(c["suspicious"]==y and c["linked"]==p for c in cases)
    tp,fp,fn,tn=count(True,True),count(False,True),count(True,False),count(False,False)
    return dict(scope="Synthetic suspicious sign-in progression on pre-existing cases",
                tp=tp,fp=fp,fn=fn,tn=tn,precision=tp/(tp+fp) if tp+fp else None,
                recall=tp/(tp+fn),cases=cases)


if __name__=="__main__":
    print(json.dumps(evaluate(),indent=2))
