"""Audit benchmark independence using only published AIT-ADS interval metadata."""
from collections import Counter, defaultdict
from pathlib import Path
import csv
import hashlib
import io
import json
import math

ROOT=Path(__file__).resolve().parents[2]
SHA="633e09b42772eabbbe5b48598220860eead60b7352efb01973fc45a5034290c0"


def audit(raw):
    groups=defaultdict(list)
    for row in csv.DictReader(io.StringIO(raw.decode("utf8"))):
        start,end=float(row["start"]),float(row["end"])
        if not all(map(math.isfinite,(start,end))) or end<start or not row["scenario"] or not row["attack"]:
            raise ValueError("Invalid interval")
        groups[row["scenario"]].append((start,end,row["attack"]))
    if not groups:
        raise ValueError("No scenarios")
    patterns=Counter()
    overlap=ties=zero=0
    for group in groups.values():
        ordered=sorted(group)
        zero+=sum(a==b for a,b,_ in ordered)
        ties+=len(group)-len(set(a for a,_,_ in ordered))
        overlap+=sum(max(a,c)<min(b,d) for i,(a,b,_) in enumerate(ordered) for c,d,_ in ordered[i+1:])
        patterns[tuple(label for _,_,label in ordered)]+=1
    return dict(scenarios=len(groups),intervals=sum(map(len,groups.values())),
                zero_duration=zero,tied_starts=ties,overlapping_pairs=overlap,
                ordered_label_template_sizes=sorted(patterns.values(),reverse=True),
                scenarios_sharing_template=sum(n for n in patterns.values() if n>1))


if __name__=="__main__":
    raw=(ROOT/"datasets/raw/AIT-ADS/labels.csv").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=SHA:
        raise ValueError("Unexpected benchmark version")
    result=dict(source="https://zenodo.org/records/8263181/files/labels.csv",sha256=SHA,
                scope="Synthetic scenario labels only. No operational incident or technique truth.",**audit(raw))
    with (ROOT/"results/ait-labels.json").open("x") as f:
        json.dump(result,f,indent=2)
    print(result)
