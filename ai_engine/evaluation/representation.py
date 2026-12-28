"""Exploratory feature selection, PCA embedding and clustering on the original pilot."""
from hashlib import sha256
import json
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import adjusted_rand_score, f1_score, silhouette_score
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits

from ai_engine.evaluation.controlled import partition, SOURCE, ROOT_DIR


def run():
    report=json.loads((ROOT_DIR/"results/benchmark/controlled/20261227T180618Z/report.json").read_text())
    if report["sha256"]!=sha256(SOURCE.read_bytes()).hexdigest():
        raise ValueError("Unexpected data")
    df=pd.read_csv(SOURCE)
    x,(train,val,_),_=partition(df)
    if train!=report["train"] or val!=report["validation"]:
        raise ValueError("Unexpected pilot partition")
    scaler=StandardScaler().fit(x.loc[train])
    xt,xv=scaler.transform(x.loc[train]),scaler.transform(x.loc[val])
    y=df.Attack_Family
    pca=PCA(n_components=.95,svd_solver="full").fit(xt)
    embedded=pca.transform(xv)
    grouping=KMeans(n_clusters=6,n_init=10,random_state=42).fit(pca.transform(xt))
    groups=grouping.predict(embedded)
    def score(inputs, validation):
        model=RandomForestClassifier(n_estimators=60,n_jobs=1,random_state=42)
        model.fit(inputs,y.loc[train])
        return model,float(f1_score(y.loc[val],model.predict(validation),average="macro"))
    model,all_f1=score(xt,xv)
    ordered=np.argsort(-model.feature_importances_)[:20]
    _,selected_f1=score(xt[:,ordered],xv[:,ordered])
    return dict(scope="Original pilot train and validation only",train_count=len(train),validation_count=len(val),
                embedding_size=int(pca.n_components_),variance=float(pca.explained_variance_ratio_.sum()),
                adjusted_rand=float(adjusted_rand_score(y.loc[val],groups)),
                silhouette=float(silhouette_score(embedded,groups)),
                family_f1_all=all_f1,family_f1_top20=selected_f1,
                selected=[str(x.columns[i]) for i in ordered])


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(run(),indent=2))
