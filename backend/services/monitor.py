"""Descriptive drift relative to a prior batch. No raw input retention."""
from contextlib import closing
import json
from backend.services.database import get_connection


def summarize(results):
    scores = results["Final_Confidence"].dropna()
    return dict(rows=len(results), abstained=len(results)-len(scores),
                review=int(results["Review_Required"].sum()),
                mean=float(scores.mean()) if len(scores) else None,
                distribution={str(k):float(v) for k,v in
                              results["Predicted_Family"].value_counts(normalize=True).items()})


def observe(results, fingerprint):
    data = summarize(results)
    with closing(get_connection()) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS batch_metrics(
            id INTEGER PRIMARY KEY, fingerprint TEXT UNIQUE, metrics TEXT NOT NULL,
            created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        db.execute("INSERT OR IGNORE INTO batch_metrics(fingerprint, metrics) VALUES(?,?)",
                   (fingerprint, json.dumps(data, allow_nan=False)))
        db.execute("DELETE FROM batch_metrics WHERE id <= (SELECT MAX(id)-100 FROM batch_metrics)")


def drift():
    with closing(get_connection()) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='batch_metrics'").fetchone():
            return None
        rows = db.execute("SELECT metrics,created FROM batch_metrics ORDER BY id DESC LIMIT 2").fetchall()
    if len(rows) < 2:
        return None
    new, old = [json.loads(r["metrics"]) for r in rows]
    a,b = new["distribution"], old["distribution"]
    return dict(distance=sum(abs(a.get(k,0)-b.get(k,0)) for k in a.keys() | b.keys())/2,
                sizes=[old["rows"], new["rows"]], times=[rows[1]["created"], rows[0]["created"]],
                small_sample=min(old["rows"], new["rows"]) < 100)


def trend():
    """Last twelve unique uploads, with no identifiers or flow contents."""
    with closing(get_connection()) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='batch_metrics'").fetchone():
            return []
        rows=db.execute("SELECT metrics,created FROM batch_metrics ORDER BY id DESC LIMIT 12").fetchall()
    points=[]
    for raw,created in reversed(rows):
        item=json.loads(raw)
        if item["rows"]:
            points.append(dict(time=created,rows=item["rows"],mean=item["mean"],
                review=item["review"]/item["rows"],abstained=item["abstained"]/item["rows"]))
    return points
