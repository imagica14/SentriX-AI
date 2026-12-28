"""Build a row-addressable acceptance index without deriving a misleading percent complete."""
from collections import defaultdict,Counter
from pathlib import Path
import csv

ROOT=Path(__file__).resolve().parents[1]/"docs"


def groups(numbers):
    spans=[]
    for n in numbers:
        if not spans or n!=spans[-1][1]+1:
            spans.append([n,n])
        else:
            spans[-1][1]=n
    return ", ".join(str(a) if a==b else f"{a}–{b}" for a,b in spans)


def build():
    with (ROOT/"requirements_evidence.csv").open(newline="") as f:
        rows=list(csv.DictReader(f))
    index=defaultdict(list)
    counts=Counter()
    for number,row in enumerate(rows,2):
        status=row["status"]
        if not status or not row["requirement"] or not row["limitation"]:
            raise ValueError(f"Incomplete row {number}")
        if status in ("Verified locally","Sample tested") and not (row["evidence"] and row["implementation"]):
            raise ValueError(f"Missing verification at row {number}")
        counts[status]+=1
        index[status,row["limitation"]].append(number)
    lines=["# Acceptance index","","Row numbers refer to docs/requirements_evidence.csv including its header. "
           "Repeated checklist entries and source narrative are preserved. Counts are traceability rows, not feature totals.",
           "", "## Status counts",""]
    lines += [f"- {status} — {count}" for status,count in sorted(counts.items())]
    for status in ("Data required","External gate","Foundation","Pilot","Synthetic control","Consolidated",
                   "Deferred","Verified locally","Sample tested","Source context","Context"):
        lines.extend(["","## "+status,""])
        for (s,reason),numbers in index.items():
            if s==status:
                lines.append(f"- Rows {groups(numbers)} — {reason}")
    return "\n".join(lines)+"\n"


if __name__=="__main__":
    (ROOT/"acceptance_index.md").write_text(build())
