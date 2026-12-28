"""Offline conversion experiment only. Never load user-supplied models."""
import io
import subprocess
import sys
from time import perf_counter
from unittest.mock import patch
import json
import numpy as np
import pandas as pd
from backend.inventory import verify, ROOT


def convert(booster):
    import onnx
    from onnx import helper as h, numpy_helper as nh, TensorProto as T
    spec=booster.dump_model()
    count=spec["num_class"]
    if not spec["objective"].startswith("multiclass ") or spec["average_output"] or count<3:
        raise ValueError("Unsupported objective")
    features,thresholds,weights,targets,roots=[],[],[],[],[]
    children={k:[] for k in ("nodes_trueleafs","nodes_falseleafs","nodes_truenodeids","nodes_falsenodeids")}

    def visit(item,target):
        if "leaf_value" in item:
            weights.append(item["leaf_value"])
            targets.append(target)
            return 1,len(weights)-1
        if item["decision_type"]!="<=" or item["missing_type"]=="Zero":
            raise ValueError("Unsupported split")
        i=len(features)
        features.append(item["split_feature"])
        thresholds.append(item["threshold"])
        for column in children.values():
            column.append(0)
        for side,key in (("left","true"),("right","false")):
            leaf,index=visit(item[side+"_child"],target)
            children["nodes_"+key+"leafs"][i]=leaf
            children["nodes_"+key+"nodeids"][i]=index
        return 0,i

    for i,tree in enumerate(spec["tree_info"]):
        root=tree["tree_structure"]
        if "leaf_value" in root:
            # A constant tree has no branch. ONNX requires an internal root.
            root=dict(left_child=root,right_child=root,decision_type="<=",missing_type="None",
                      threshold=0.,split_feature=0)
        leaf,index=visit(root,i%count)
        if leaf or tree["tree_index"]!=i:
            raise ValueError("Unsupported root")
        roots.append(index)
    op=h.make_node("TreeEnsemble",["X"],["margin"],domain="ai.onnx.ml",
        n_targets=count,tree_roots=roots,nodes_featureids=features,
        nodes_modes=nh.from_array(np.zeros(len(features),dtype=np.uint8)),
        nodes_splits=nh.from_array(np.asarray(thresholds,dtype=np.float64)),
        leaf_targetids=targets,leaf_weights=nh.from_array(np.asarray(weights,dtype=np.float64)),**children)
    graph=h.make_graph([op,h.make_node("Softmax",["margin"],["scores"],axis=1)],"numeric",
        [h.make_tensor_value_info("X",T.DOUBLE,[None,booster.num_feature()])],
        [h.make_tensor_value_info("scores",T.DOUBLE,[None,count])])
    model=h.make_model(graph,ir_version=10,opset_imports=[h.make_opsetid("",18),h.make_opsetid("ai.onnx.ml",5)])
    onnx.checker.check_model(model)
    return model.SerializeToString()


class Candidate:
    def __init__(self,blob):
        import onnxruntime as ort
        options=ort.SessionOptions()
        options.intra_op_num_threads=options.inter_op_num_threads=1
        self.session=ort.InferenceSession(blob,options,providers=["CPUExecutionProvider"])

    def predict_proba(self,x):
        a=np.asarray(x,dtype=np.float64)
        if not np.isfinite(a).all():
            raise ValueError("Requires finite preprocessed flows")
        return self.session.run(None,{"X":a})[0]


ISOLATED="""
import sys,io,importlib.util
import numpy as np
import onnxruntime as ort
if importlib.util.find_spec('lightgbm') is not None:
    raise RuntimeError('Use an isolated PYTHONPATH with no LightGBM')
with np.load(io.BytesIO(sys.stdin.buffer.read()),allow_pickle=False) as data:
    options=ort.SessionOptions()
    options.intra_op_num_threads=options.inter_op_num_threads=1
    sess=ort.InferenceSession(data['model'].tobytes(),options,providers=['CPUExecutionProvider'])
    out=io.BytesIO()
    np.save(out,sess.run(None,{'X':data['x']})[0],allow_pickle=False)
    sys.stdout.buffer.write(out.getvalue())
"""


def evaluate():
    verify()
    import onnx,onnxruntime
    import ai_engine.inference.predict as engine
    from ai_engine.preprocessing.preprocess import preprocess_dataframe
    from sklearn.metrics import f1_score
    data=pd.read_csv(ROOT/"datasets/sample/sentrix_retest_clean.csv")
    x=preprocess_dataframe(data)
    result=dict(rows=len(x),onnx=onnx.__version__,runtime=onnxruntime.__version__,
        scope="Retest sample only. Unknown training overlap. No SHAP equivalence.",models={})
    candidates={}
    for name in ("stage1_model","dos_model"):
        source=getattr(engine,name)
        blob=convert(source.booster_)
        model=candidates[name]=Candidate(blob)
        t=perf_counter()
        expected=source.predict_proba(x)
        native=perf_counter()-t
        t=perf_counter()
        actual=model.predict_proba(x)
        elapsed=perf_counter()-t
        # A fresh interpreter receives numeric features only, never pickles or labels.
        buf=io.BytesIO()
        np.savez(buf,model=np.frombuffer(blob,dtype=np.uint8),x=x.to_numpy(dtype=np.float64))
        child=subprocess.run([sys.executable,"-B","-S","-c",ISOLATED],input=buf.getvalue(),
                             stdout=subprocess.PIPE,check=True,timeout=90)
        np.testing.assert_allclose(np.load(io.BytesIO(child.stdout),allow_pickle=False),actual,atol=1e-12,rtol=0)
        changes=int((actual.argmax(1)!=expected.argmax(1)).sum())
        error=float(np.max(np.abs(expected-actual)))
        result["models"][name]=dict(isolated_replay=True,bytes=len(blob),label_changes=changes,max_abs_error=error,
            native_batch_seconds=native,onnx_batch_seconds=elapsed,trees=source.booster_.num_trees())
        print(name,result["models"][name],flush=True)
    original=engine.sentrix_predict(data)
    with patch.multiple(engine,**candidates):
        trial=engine.sentrix_predict(data)
    result["changed_rows_by_field"]={k:int((~(trial[k].eq(original[k])|(trial[k].isna()&original[k].isna()))).sum())
        for k in original.columns}
    for key,out in (("original",original),("candidate",trial)):
        result[key]={k:float(f1_score(data["Attack_Label" if k=="Attack" else "Attack_Family"],out["Predicted_"+k],average="macro"))
                     for k in ("Family","Attack")}
    result["prediction_parity"]=not any(result["changed_rows_by_field"].values()) and all(
        d["label_changes"]==0 and d["max_abs_error"]<=1e-10 for d in result["models"].values())
    return result


if __name__=="__main__":
    result=evaluate()
    print(result["changed_rows_by_field"],result["candidate"])
    with (ROOT/"results/onnx-parity.json").open("x") as out:
        json.dump(result,out,indent=2,allow_nan=False)
