"""Reconstruct routed specialist scores. Never infer contributions from global weights."""
import numpy as np
from ai_engine.inference import predict as engine
from ai_engine.preprocessing.preprocess import preprocess_dataframe


def forest_paths(model,frame,targets):
    # Sum changes in predicted-class probability on the realized path of each tree.
    matrix=frame.to_numpy(dtype=np.float32)
    out=np.zeros((len(matrix),matrix.shape[1]+1))
    for estimator in model.estimators_:
        tree=estimator.tree_
        probabilities=tree.value[:,0,:]
        probabilities=probabilities/probabilities.sum(axis=1,keepdims=True)
        out[:,-1]+=probabilities[0,targets]
        internal=np.flatnonzero(tree.children_left>=0)
        parent=np.zeros(tree.node_count,dtype=int)
        parent[tree.children_left[internal]]=internal
        parent[tree.children_right[internal]]=internal
        rows,nodes=estimator.decision_path(matrix).nonzero()
        keep=nodes!=0
        rows,nodes=rows[keep],nodes[keep]
        previous=parent[nodes]
        classes=targets[rows]
        delta=probabilities[nodes,classes]-probabilities[previous,classes]
        np.add.at(out,(rows,tree.feature[previous]),delta)
    return out/len(model.estimators_)


def explain(frame,results):
    output={}
    processed=preprocess_dataframe(frame)
    portable=getattr(engine,"PORTABLE_PROFILE",False)
    if portable:
        from backend.services.group_effects import explain_groups
        indices=np.flatnonzero(~results.Stage2_Executed)
        if len(indices):
            subset=results.iloc[indices]
            targets=engine.stage1_encoder.transform(subset.Predicted_Family.to_numpy())
            scores=[p[a] for p,a in zip(subset.Stage1_Probabilities,subset.Predicted_Family)]
            output.update(zip(indices,explain_groups(engine.stage1_model,processed.iloc[indices],targets,scores)))
    for family,prefix in (("DDoS","ddos"),("DoS","dos"),("Brute Force","bruteforce")):
        mask=results.Stage2_Executed & results.Predicted_Family.eq(family)
        indices=np.flatnonzero(mask)
        if not len(indices):
            continue
        model=getattr(engine,prefix+"_model")
        encoder=getattr(engine,prefix+"_encoder")
        columns=list(getattr(engine,prefix+"_features"))
        x=processed.iloc[indices][columns]
        chosen=results.iloc[indices]
        targets=encoder.transform(chosen.Predicted_Attack.to_numpy())
        scores=np.array([p[a] for p,a in zip(chosen.Stage2_Probabilities,chosen.Predicted_Attack)])
        row=np.arange(len(x))
        if family=="DoS" and portable:
            output.update(zip(indices,explain_groups(model,x,targets,scores)))
            continue
        if family=="DDoS":
            parts=forest_paths(model,x,targets)
            method,units="FOREST_PATH_DELTA","probability"
            reconstructed=parts.sum(axis=1)
        else:
            if family=="DoS":
                values=model.booster_.predict(x,pred_contrib=True,num_threads=1)
            else:
                import xgboost as xgb
                values=model.get_booster().predict(xgb.DMatrix(x,nthread=1),pred_contribs=True,strict_shape=True)
            values=values.reshape(len(x),-1,len(columns)+1).astype(float)
            if values.shape[1]!=len(encoder.classes_):
                raise ValueError("Unexpected specialist contribution shape")
            parts=values[row,targets]
            method,units="SPECIALIST_TREESHAP","raw margin"
            logits=values.sum(axis=2)
            exps=np.exp(logits-logits.max(axis=1,keepdims=True))
            reconstructed=exps[row,targets]/exps.sum(axis=1)
        for i,index in enumerate(indices):
            error=abs(reconstructed[i]-scores[i])
            if not np.isfinite(parts[i]).all() or not np.isfinite(error) or error>1e-5:
                output[index]=dict(method="UNVERIFIED",features=[],verified=False)
                continue
            vector=parts[i,:-1]
            top=[int(j) for j in np.argsort(-np.abs(vector))[:5] if abs(vector[j])>1e-9]
            output[index]=dict(method=method,units=units,verified=True,score_error=float(error),
                base=float(parts[i,-1]),total=float(parts[i].sum()),
                remainder=float(vector.sum()-vector[top].sum()),
                features=[dict(feature=str(columns[j]),importance=float(abs(vector[j])),
                               contribution=float(vector[j])) for j in top])
    return output
