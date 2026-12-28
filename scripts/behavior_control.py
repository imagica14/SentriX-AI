"""Explicit synthetic novelty test. No estimator of compromise probabilities."""
from pathlib import Path
import json
from tempfile import TemporaryDirectory
from backend.schemas.security_event import SecurityEvent
from backend.services import database
from backend.services.event_memory import investigate, remember


def run():
    output={}
    for i, category in enumerate(("username","hostname","source_ip")):
        def event(n,process):
            entity="192.0.2.1" if category=="source_ip" else "fixture"
            return SecurityEvent(event_id=f"{i}-{n}",source_type="linux",log_source="fixture",
                timestamp=str(1700000000+n*10),process_name=process,event_type="process_creation",
                **{category:entity})
        remember([event(n,"known") for n in range(20)],approved_normal=True)
        matrix=[[0,0],[0,0]]
        # Deliberate collisions: a legitimate update and an unexpected event sharing known fields.
        for n in range(20):
            unexpected=n>=10
            process="update" if n==1 else "unseen" if unexpected and n!=11 else "known"
            ref=remember([event(n+20,process)])[0]
            assessment=investigate(ref)["entities"][0]
            matrix[int(unexpected)][int(assessment["anomalous"])]+=1
        output[category]=dict(matrix=matrix, fpr=matrix[0][1]/10,recall=matrix[1][1]/10)
    return output


if __name__=="__main__":
    with TemporaryDirectory() as folder:
        database.DATABASE_PATH=Path(folder)/"synthetic.db"
        print(json.dumps(dict(scope="Synthetic fixture only",threshold=.5,results=run()),indent=2))
