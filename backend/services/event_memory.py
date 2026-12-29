"""SQLite evidence ledger. Explicitly approved normal observations form baselines."""
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
import json

from backend.ingestion.ingestion_service import validate_event
from backend.services.database import get_connection
from backend.services.context import normalize


def timestamp(value):
    if not value:
        return None
    try:
        if value.replace(".", "", 1).isdigit():
            return datetime.fromtimestamp(float(value), timezone.utc).timestamp()
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is not None:
            return parsed.timestamp()
    except (ValueError, OverflowError, OSError):
        pass
    # Never invent a year or a timezone for an ambiguous source.
    return None


def setup(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS observations(
            ref TEXT PRIMARY KEY, observed REAL, source TEXT NOT NULL,
            kind TEXT, outcome TEXT, process TEXT, port INTEGER,
            protocol TEXT, approved INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS observation_entities(
            category TEXT, identity TEXT, ref TEXT REFERENCES observations(ref),
            PRIMARY KEY(category,identity,ref)
        );
        CREATE INDEX IF NOT EXISTS observation_time ON observations(observed);
        CREATE INDEX IF NOT EXISTS entities_by_ref ON observation_entities(ref);
    """)


def remember(events, *, approved_normal=False):
    refs = []
    with closing(get_connection()) as db, db:
        setup(db)
        for event in events:
            validate_event(event)
            payload = event.model_dump(exclude={"raw_event"})
            for key in ("domain","sha256"):
                if payload.get(key) is None:
                    payload.pop(key,None)
                else:
                    payload[key] = normalize(key,payload[key])
            ref = sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
            refs.append(ref)
            db.execute("""INSERT OR IGNORE INTO observations
                VALUES(?,?,?,?,?,?,?,?,?)""",
                (ref, timestamp(event.timestamp), event.source_type, event.event_type,
                 event.status, event.process_name, event.destination_port,
                 event.protocol, int(approved_normal)))
            for category in ("hostname", "username", "source_ip", "destination_ip","domain","sha256"):
                identity = payload.get(category)
                if identity and identity.strip() not in {"-", "unknown"}:
                    db.execute("INSERT OR IGNORE INTO observation_entities VALUES(?,?,?)",
                               (category, identity.strip(), ref))
    return refs


def history(db, category, identity, start, end, normal=False):
    return db.execute("""SELECT o.* FROM observations o JOIN observation_entities e USING(ref)
        WHERE e.category=? AND e.identity=? AND o.observed>=? AND o.observed<?
        AND (?=0 OR o.approved=1) ORDER BY o.observed,o.ref LIMIT 1001""",
        (category, identity, start, end, int(normal))).fetchall()


def entity_summary(db, category, identity, now):
    counts = db.execute("""SELECT MIN(observed),MAX(observed),COUNT(*),
        SUM(CASE WHEN kind IN ('authentication_failure','suspicious_firewall_activity') THEN 1 ELSE 0 END)
        FROM observations JOIN observation_entities USING(ref)
        WHERE category=? AND identity=? AND observed<=?""", (category,identity,now)).fetchone()
    cases = []
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='case_history'").fetchone():
        cases = [dict(row) for row in db.execute("""SELECT DISTINCT i.id,i.predicted_family,
            i.predicted_attack,i.status FROM observation_entities e JOIN observations o USING(ref)
            JOIN case_history h ON h.evidence_ref=o.ref JOIN incidents i ON i.id=h.incident_id
            WHERE e.category=? AND e.identity=? AND o.observed<? ORDER BY i.id DESC LIMIT 20""",
            (category,identity,now))]
    return dict(first_seen=counts[0],last_seen=counts[1],event_count=counts[2],
                suspicious_count=counts[3], related_cases=cases)


def corroborated_successes(db, participants, failures):
    """A reused username alone cannot establish the same sign-in context."""
    refs = [row["ref"] for row in participants]
    context = {ref: set() for ref in refs}
    for offset in range(0,len(refs),400):
        batch=refs[offset:offset+400]
        placeholders=",".join("?" for _ in batch)
        for ref, category, value in db.execute(
                "SELECT ref,category,identity FROM observation_entities "
                "WHERE category IN ('hostname','source_ip') AND ref IN ("+placeholders+")",batch):
            if value.casefold() not in {"unknown","n/a","none","localhost","0.0.0.0","::","127.0.0.1","::1"}:
                context[ref].add((category,value))
    support=Counter(key for row in failures for key in context[row["ref"]])
    return [r["ref"] for r in participants
            if r["kind"]=="authentication_success" and r["observed"]>failures[-1]["observed"]
            and any(support[key]>=3 for key in context[r["ref"]])]


def investigate(ref):
    with closing(get_connection()) as db:
        setup(db)
        event = db.execute("SELECT * FROM observations WHERE ref=?", (ref,)).fetchone()
        if not event:
            raise KeyError(ref)
        now = event["observed"]
        result = dict(ref=ref, time_known=now is not None, entities=[], evidence=[],
                      findings=[], limitations=[])
        if now is None:
            result["limitations"].append("An explicit timezone and year or epoch is required.")
            return result
        peers = {ref: dict(event)}
        groups = {}
        for category, identity in db.execute(
                "SELECT category,identity FROM observation_entities WHERE ref=?", (ref,)):
            prior = history(db, category, identity, now-30*86400, now, True)
            recent = history(db, category, identity, now-900, now)
            if len(prior) > 1000 or len(recent) > 1000:
                result["limitations"].append(f"{category} exceeds analysis limit")
                continue
            for row in recent:
                peers[row["ref"]] = dict(row)
            if category in {"username","source_ip","hostname"}:
                groups[category,identity] = list(recent)+[event]
            novel = []
            available = []
            if len(prior) >= 10:
                for field in ("kind", "process", "port", "protocol"):
                    seen = Counter(r[field] for r in prior if r[field] is not None)
                    if sum(seen.values()) >= 10 and event[field] is not None:
                        available.append(field)
                        if event[field] not in seen:
                            novel.append(field)
                if len(prior)>=30:
                    available.append("utc_hour")
                    if int(now//3600)%24 not in {int(r["observed"]//3600)%24 for r in prior}:
                        novel.append("utc_hour")
            deviation = len(novel)/len(available) if available else None
            result["entities"].append(dict(category=category, identity=identity,
                baseline_count=len(prior), recent_count=len(recent), novel_fields=novel,
                baseline_ready=bool(available), deviation=deviation,
                anomalous=deviation is not None and deviation>=.5,
                **entity_summary(db,category,identity,now)))
        ordered = sorted(peers.values(), key=lambda r: (r["observed"], r["ref"]))
        result["evidence"] = [{k: row[k] for k in ("ref", "observed", "source", "kind", "outcome")}
                              for row in ordered]
        findings = {}
        for (category,identity), participants in groups.items():
            failures = [r for r in participants if r["kind"] == "authentication_failure"]
            if len(failures)<3:
                continue
            refs = tuple(r["ref"] for r in failures)
            finding = findings.setdefault(refs,dict(summary="Repeated authentication failures in related events",
                evidence=list(refs), shared=[], subsequent_success=[],
                alternative="Stale credentials or typing errors"))
            finding["shared"].append(category)
            if category=="username":
                finding["subsequent_success"]=corroborated_successes(db,participants,failures)
        result["findings"]=list(findings.values())
        return result
