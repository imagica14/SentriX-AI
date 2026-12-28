"""Single-worker local acceptance workload. Only aggregate evidence is saved."""
import asyncio
import json
import os
from pathlib import Path
import platform
import resource
import tempfile
from time import perf_counter

import pandas as pd


def measure(tmp):
    os.environ["SENTRIX_DB"]=str(tmp/"isolated.db")
    os.environ["SENTRIX_MODE"]="local"
    os.environ.pop("SENTRIX_FEED",None)
    from ai_engine.tests.test_controlled_api import request,SOURCE
    from hashlib import sha256
    data=pd.read_csv(SOURCE).sample(100,random_state=79).drop(columns=["Attack_Label","Attack_Family"])
    rows=[]
    for n in (1,10,100):
        text=data.iloc[:n].to_csv(index=False)
        start=perf_counter()
        code,response=asyncio.run(request("/predict",text))
        if code!=200 or response["total_records"]!=n:
            raise RuntimeError("Batch failed")
        rows.append(dict(size=n,seconds=perf_counter()-start,incidents=response["incidents_created"],
                         review=response["review_required"]))
    peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return dict(scope="local ASGI single worker, sequential, cold then warm",seed=79,
                platform=platform.system(),architecture=platform.machine(),
                source_sha256=sha256(SOURCE.read_bytes()).hexdigest(),
                peak_rss_bytes=int(peak*(1 if platform.system()=="Darwin" else 1024)),batches=rows)


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as folder:
        print(json.dumps(measure(Path(folder)),indent=2))
