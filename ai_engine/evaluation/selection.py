"""Publish aggregate evidence only. No serialized model or row-level data."""
from pathlib import Path
import json
import math
from ai_engine.evaluation.controlled import rank

ROOT = Path(__file__).resolve().parents[2]
FOLDERS = ["20261227T180618Z","20261227T182607Z","20261227T182718Z"]


def compare(report):
    candidates = report["candidates"]
    if not candidates:
        raise ValueError("No candidate evidence")
    valid = {k:v for k,v in candidates.items() if all(math.isfinite(x) for x in rank(v["validation"]))}
    if not valid:
        raise ValueError("Nonfinite validation scores")
    choice = max(valid,key=lambda k:rank(valid[k]["validation"]))
    if choice != report["validation_choice"]:
        raise ValueError("Validation decision inconsistent with report")
    rows = {}
    for name,entry in candidates.items():
        val,test = entry["validation"],entry["test"]
        rows[name] = dict(validation_f1=val["attack"]["macro_f1"], test_f1=test["attack"]["macro_f1"],
                          family_f1=test["family"]["macro_f1"], validation_rare_recall=val["rare_recall"],
                          latency_ms=test["ms_per_row"], size_bytes=test["bytes"],
                          confidence_mae=test["confidence_mae"])
    labels=valid[choice]["validation"]["attack"]["labels"]
    blocked = ["Unknown capture-day generalization", "No approved production calibration"]
    if len(labels)<13:
        blocked.append("Incomplete label coverage")
    if min(valid[choice]["validation"]["attack"]["report"][k]["support"] for k in labels)<10:
        blocked.append("Very low validation support")
    detectors={name:dict(threshold=v["threshold"], fpr=v["test"]["fpr"], recall=v["test"]["recall"])
               for name,v in report["anomaly"].items()}
    return dict(validation_choice=choice, rows=rows, labels=len(labels), test_rows=len(report["test"]),
                diagnostics={name:v["attack"]["macro_f1"] for name,v in report["diagnostic"].items()},
                anomaly=detectors, promotion_blockers=blocked)


def build():
    output = dict(serving="Hierarchical classifier", fallback="Analyst review on uncertain routing",
                  experiments={})
    for folder in FOLDERS:
        path = ROOT/"results/benchmark/controlled"/folder/"report.json"
        output["experiments"][folder] = compare(json.loads(path.read_text()))
    return output


if __name__ == "__main__":
    (ROOT/"backend/console/comparison.json").write_text(json.dumps(build(),indent=2,allow_nan=False)+"\n")
