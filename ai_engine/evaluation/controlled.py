"""Offline comparison. Saved models have unknown overlap and never enter selection."""
import hashlib
import json
from datetime import datetime, timezone
from time import perf_counter

import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler
from threadpoolctl import threadpool_limits
from xgboost import XGBClassifier

from ai_engine.config.config import MODEL_DIR, ROOT_DIR, SAMPLE_DATASET
from ai_engine.inference.predict import sentrix_predict, stage1_features

SOURCE = SAMPLE_DATASET / "sentrix_retest_clean.csv"
SEED = 42


def partition(df, preserve_pilot=False):
    features = list(stage1_features)
    if len(set(features)) != 78 or "Timestamp" in features:
        raise ValueError("Unexpected model schema")
    x = df[features].astype("float32")
    valid = np.isfinite(x).all(axis=1)
    x = x.loc[valid].replace(-0., 0.)
    keys = pd.util.hash_pandas_object(x, index=False)
    conflict = df.loc[valid, "Attack_Label"].groupby(keys).transform("nunique") > 1
    clean = df.loc[keys.index[~conflict & ~keys.duplicated()]]
    rng = np.random.default_rng(SEED)
    excluded = {}
    parts = [[], [], []]
    groups = list(clean.groupby("Attack_Label"))
    if preserve_pilot:
        groups.sort(key=lambda pair: pair[0] in {"FTP-BruteForce", "DoS attacks-SlowHTTPTest"})
    for label, group in groups:
        n = len(group)
        if n < 3:
            excluded[label] = n
            continue
        k = max(1, round(.2 * n))
        for dest, rows in zip(parts, np.split(rng.permutation(group.index), [n-2*k, n-k])):
            dest.extend(rows.tolist())
    return x, parts, dict(input_rows=len(df), invalid=int((~valid).sum()),
                          conflicting_rows=int(conflict.sum()), excluded=excluded, retained=sum(map(len, parts)))


def metrics(y, pred):
    labels = sorted(set(y) | set(pred))
    report = classification_report(y, pred, labels=labels, output_dict=True, zero_division=0)
    return dict(labels=labels, matrix=confusion_matrix(y, pred, labels=labels).tolist(),
                report=report, accuracy=float(np.mean(np.asarray(y) == pred)),
                macro_f1=float(np.mean([report[k]["f1-score"] for k in sorted(set(y))])))


def rank(row):
    a = row["attack"]
    return (a["macro_f1"], row["rare_recall"] or 0, row["family"]["macro_f1"],
            -row["confidence_mae"], -row["ms_per_row"], -row["bytes"])


def main(df=None, source=SOURCE, provenance=None):
    out = ROOT_DIR / "results/benchmark/controlled" / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out.mkdir(parents=True)
    print(out, flush=True)
    if df is None:
        df = pd.read_csv(source)
    x, (train, val, test), audit = partition(df, bool(provenance and "rare_sha256" in provenance))
    audit.update(provenance or {})
    y = df.Attack_Label
    families = df.Attack_Family
    mapping = dict(zip(y, families))
    if not y.map(mapping).equals(families):
        raise ValueError("Ambiguous family mapping")
    mapping.update({"DDOS attack-LOIC-UDP": "DDoS", "Brute Force -Web": "Brute Force",
                    "Brute Force -XSS": "Brute Force", "SQL Injection": "Unsupported"})
    labels, encoded = np.unique(y.loc[train], return_inverse=True)
    counts = y.loc[train].value_counts()
    rare = counts[counts < .05 * len(train)].index
    result = dict(audit=audit, seed=SEED, sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                  source=source.name, train=train, validation=val, test=test,
                  features=list(x.columns), mapping=mapping, candidates={}, anomaly={}, diagnostic={})
    kwargs = dict(n_estimators=80, random_state=SEED, n_jobs=1)
    models = dict(rf=RandomForestClassifier(**kwargs), xgb=XGBClassifier(**kwargs),
                  lgbm=LGBMClassifier(**kwargs, verbosity=-1))

    def evaluate(model, rows, size, classes=labels):
        data = x.loc[rows]
        start = perf_counter()
        if model is None:
            output = sentrix_predict(data.reset_index(drop=True))
            pred, fam, conf = output.Predicted_Attack, output.Predicted_Family, output.Final_Confidence
        else:
            probabilities = model.predict_proba(data)
            pred = classes[probabilities.argmax(axis=1)]
            fam = np.array([mapping[k] for k in pred])
            conf = probabilities.max(axis=1)
        elapsed = perf_counter() - start
        actual = y.loc[rows].to_numpy()
        attack = metrics(actual, np.asarray(pred))
        return dict(attack=attack, family=metrics(families.loc[rows], np.asarray(fam)),
                    rare_recall=float(np.mean([attack["report"][k]["recall"] for k in rare])) if len(rare) else None,
                    abstentions=int(pd.isna(conf).sum()), mean_confidence=float(np.nanmean(conf)), bytes=size, ms_per_row=1000*elapsed/len(rows),
                    confidence_mae=float(np.nanmean(np.abs(np.asarray(conf) - (actual == np.asarray(pred))))))

    for name, model in models.items():
        start = perf_counter()
        model.fit(x.loc[train], encoded)
        seconds = perf_counter() - start
        path = out / (name + ".joblib")
        joblib.dump((model, labels), path)
        result["candidates"][name] = dict(train_seconds=seconds, validation=evaluate(model, val, path.stat().st_size))
    result["validation_choice"] = max(models, key=lambda n: rank(result["candidates"][n]["validation"]))
    normal = x.loc[train][y.loc[train] == "Benign"]
    scaler = StandardScaler().fit(normal)
    z = scaler.transform(normal)
    for name, detector in [("iforest", IsolationForest(random_state=SEED, n_jobs=1)),
                           ("autoencoder", MLPRegressor(hidden_layer_sizes=(32, 8, 32), max_iter=500, random_state=SEED))]:
        start = perf_counter()
        detector.fit(z, z if name == "autoencoder" else None)
        entry = dict(train_seconds=perf_counter()-start)
        for split, rows in [("validation", val), ("test", test)]:
            start = perf_counter()
            values = scaler.transform(x.loc[rows])
            scores = (-detector.score_samples(values) if name == "iforest" else
                      np.mean((detector.predict(values)-values)**2, axis=1))
            elapsed = perf_counter() - start
            attack = y.loc[rows].to_numpy() != "Benign"
            if split == "validation":
                entry["threshold"] = float(np.quantile(scores[~attack], .95, method="higher"))
            detected = scores > entry["threshold"]
            entry[split] = dict(fpr=float(detected[~attack].mean()), recall=float(detected[attack].mean()),
                                matrix=confusion_matrix(attack, detected).tolist(), ms_per_row=1000*elapsed/len(rows))
        path = out / (name + ".joblib")
        joblib.dump((scaler, detector, entry["threshold"]), path)
        entry["bytes"] = path.stat().st_size
        result["anomaly"][name] = entry
    for name, model in models.items():
        entry = result["candidates"][name]
        entry["test"] = evaluate(model, test, entry["validation"]["bytes"])
    if provenance and "rare_sha256" in provenance:
        from sklearn.base import clone
        family_names, family_ids = np.unique(families.loc[train], return_inverse=True)
        result["family_only"] = {}
        for name, original in models.items():
            model = clone(original)
            start = perf_counter()
            model.fit(x.loc[train], family_ids)
            entry = dict(train_seconds=perf_counter()-start)
            path = out / (name + "_family.joblib")
            joblib.dump((model, family_names), path)
            entry["bytes"] = path.stat().st_size
            for split, rows in (("validation", val), ("test", test)):
                start = perf_counter()
                probabilities = model.predict_proba(x.loc[rows])
                elapsed = perf_counter()-start
                entry[split] = metrics(families.loc[rows], family_names[probabilities.argmax(axis=1)])
                entry[split].update(mean_confidence=float(probabilities.max(axis=1).mean()),
                                    ms_per_row=1000*elapsed/len(rows))
            result["family_only"][name] = entry
    result["diagnostic"]["hierarchy"] = evaluate(None, test, sum(p.stat().st_size for p in MODEL_DIR.glob("*.pkl")))
    old = MODEL_DIR.parent / "old_models"
    for suffix in ("", "_improved"):
        path = old / f"final_xgboost{suffix}.pkl"
        encoder = old / f"label_encoder{suffix}.pkl"
        model = joblib.load(path)
        classes = joblib.load(encoder).classes_
        if list(model.feature_names_in_) != list(x.columns) or not np.array_equal(model.classes_, np.arange(len(classes))):
            raise ValueError("Incompatible legacy model")
        result["diagnostic"][path.stem] = evaluate(model, test, path.stat().st_size+encoder.stat().st_size, classes)
    (out / "report.json").write_text(json.dumps(result, indent=2, allow_nan=False))
    print(audit, result["validation_choice"])


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main()
