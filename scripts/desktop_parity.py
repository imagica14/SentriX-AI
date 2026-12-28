"""Optional owner check. Compare both migrated specialists on the same finite probes."""
from pathlib import Path
import os,sys
import numpy as np
import pandas as pd
from backend import portable,desktop

os.environ.update(SENTRIX_PROFILE="onnx",SENTRIX_MODE="local")
rng=np.random.default_rng(152)
for name in ("ddos","bruteforce"):
    os.environ.update(SENTRIX_DESKTOP="0",SENTRIX_ONNX_MODELS=sys.argv[1])
    stem="final_stage2_"+name
    path=Path(stem+"_specialist.pkl")
    cols=portable.load_verified(Path(stem+"_feature_columns.pkl"))
    model=portable.load_verified(path)
    frame=pd.DataFrame(rng.lognormal(4,6,size=(4096,78)).astype(np.float32),columns=cols)
    frame.iloc[::5,::2]=0
    a=model.predict_proba(frame)
    os.environ.update(SENTRIX_DESKTOP="1",SENTRIX_ONNX_MODELS=sys.argv[2])
    b=desktop.load_verified(path).predict_proba(frame)
    np.testing.assert_allclose(a,b,rtol=0,atol=1e-6)
    np.testing.assert_array_equal(a.argmax(axis=1),b.argmax(axis=1))
    print(name,len(frame),"max absolute difference",np.max(np.abs(a-b)))
