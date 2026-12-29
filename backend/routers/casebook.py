"""Analyst-linked evidence, immutable API history and deterministic case summaries."""
import json
from contextlib import closing
from backend.services.context import lookup, mapping, prioritize
from typing import Literal

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from backend.services.database import get_connection
from backend.services.event_memory import investigate
from backend.services.outlook import outlook
from backend.services.incident_service import get_incident

router = APIRouter(prefix="/incidents/{incident_id}", tags=["Casebook"])


class Note(BaseModel):
    request_id: str | None = Field(default=None, pattern=r"^[A-Za-z0-9_-]{16,64}$")
    kind: Literal["hypothesis", "alternative", "observation", "decision", "follow_up"]
    text: str = Field(min_length=1, max_length=2000)


def require_case(incident_id):
    incident = get_incident(incident_id)
    if incident is None:
        raise HTTPException(404, "Unknown incident")
    return incident


@router.post("/evidence/{ref}")
def link(incident_id: int, ref: str):
    require_case(incident_id)
    try:
        investigate(ref)
    except KeyError as exc:
        raise HTTPException(404, "Unknown evidence") from exc
    with closing(get_connection()) as db, db:
        cursor = db.execute("""INSERT OR IGNORE INTO case_history(incident_id,action,evidence_ref)
                               VALUES(?, 'link', ?)""", (incident_id, ref))
        return {"linked": bool(cursor.rowcount), "ref": ref}


@router.post("/notes")
def annotate(incident_id: int, note: Note):
    require_case(incident_id)
    if not note.text.strip():
        raise HTTPException(422, "Note is empty")
    with closing(get_connection()) as db, db:
        if note.request_id:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("""SELECT h.id,h.incident_id,h.action,h.notes
                FROM note_receipts r JOIN case_history h ON h.id=r.entry
                WHERE r.actor=request_actor() AND r.request_id=?""", (note.request_id,)).fetchone()
            if old:
                if tuple(old)[1:] != (incident_id, note.kind, note.text.strip()):
                    raise HTTPException(409, "Note request already used")
                return {"entry": old[0]}
        cursor = db.execute("INSERT INTO case_history(incident_id,action,notes) VALUES(?,?,?)",
                            (incident_id, note.kind, note.text.strip()))
        if note.request_id:
            db.execute("INSERT INTO note_receipts(actor,request_id,entry) VALUES(request_actor(),?,?)",
                       (note.request_id, cursor.lastrowid))
        return {"entry": cursor.lastrowid}


def assessment_changes(history):
    """Differences between saved assessments, never live guesses or posterior probabilities."""
    prior=None
    changes=[]
    for entry in history:
        current=entry.get("assessment")
        if not current:
            continue
        if (not {"links","support","disposition","triage"}<=current.keys()
                or not {"points","score"}<=current["triage"].keys()):
            prior=None
            continue
        if prior:
            old=prior["assessment"]
            before,after=old["triage"],current["triage"]
            same=before.get("policy")==after.get("policy") and bool(after.get("policy"))
            diff={}
            if same:
                a,b=before["points"],after["points"]
                diff={k:b.get(k,0)-a.get(k,0) for k in sorted(a.keys()|b.keys()) if b.get(k)!=a.get(k)}
            delta=after["score"]-before["score"] if same else None
            reasons=", ".join(f"{k.replace('_',' ')} {v:+d}" for k,v in diff.items())
            summary=(f"Priority {delta:+d} points. "+(reasons or "No factor changes.") if same
                     else "Policy revisions differ or are unknown. Scores are not comparable.")
            if same and sum(diff.values())!=delta:
                summary+=" The displayed score is capped."
            changes.append(dict(previous=prior["id"],entry=entry["id"],created_at=entry["created_at"],
                priority_delta=delta,factor_changes=diff,previous_disposition=old["disposition"],
                disposition=current["disposition"],added_links=sorted(set(current["links"])-set(old["links"])),
                support_added=sorted(set(current["support"])-set(old["support"])),
                support_removed=sorted(set(old["support"])-set(current["support"])),
                summary=summary+f" Review: {old['disposition']} → {current['disposition']}."))
        prior=entry
    return changes


@router.get("/report")
def report(incident_id: int, criticality: int = 1):
    incident = require_case(incident_id)
    with closing(get_connection()) as db:
        evidence = db.execute("SELECT details FROM model_evidence WHERE incident_id=?", (incident_id,)).fetchone()
        history = [dict(r) for r in db.execute(
            "SELECT h.*, a.actor FROM case_history h LEFT JOIN case_authors a ON h.id=a.entry WHERE h.incident_id=? ORDER BY h.id", (incident_id,))]
    links = [entry["evidence_ref"] for entry in history if entry["action"] == "link"]
    timeline = {}
    findings = {}
    if criticality not in (1, 2, 3):
        raise HTTPException(422, "Asset tier must be 1, 2 or 3")
    unresolved = []
    indicators, novelty, entities = [], [], []
    related = {}
    for ref in links:
        context = investigate(ref)
        for entity in context["entities"]:
            entities.append(dict(ref=ref, **entity))
            for prior in entity["related_cases"]:
                if prior["id"]<incident_id:
                    prior["same_label"] = prior["predicted_attack"]==incident["predicted_attack"]
                    candidates = mapping(prior["predicted_family"],prior["predicted_attack"])
                    active = mapping(incident["predicted_family"],incident["predicted_attack"])
                    prior["shared_candidates"] = sorted({c["id"] for c in candidates}&{c["id"] for c in active})
                    related[prior["id"]]=prior
            if entity["anomalous"]:
                novelty.append(dict(ref=ref, **entity))
            kind = "ip" if entity["category"].endswith("_ip") else entity["category"]
            if kind in ("ip","domain","sha256"):
                try:
                    indicators.append(dict(ref=ref, **lookup(kind, entity["identity"])))
                except ValueError:
                    indicators.append(dict(ref=ref, state="invalid", verdict="unknown"))
        if not context["time_known"]:
            unresolved.append(ref)
        for row in context["evidence"]:
            timeline[row["ref"]] = dict(row, linked=row["ref"] in links)
        for item in context["findings"]:
            findings[tuple(item["evidence"])] = item
    # A broader gateway cluster must never erase a corroborated user sequence.
    findings = {refs:item for refs,item in findings.items()
                if item["subsequent_success"] or not any(set(refs)<set(other) for other in findings)}
    progression = sorted({ref for item in findings.values() for ref in item["subsequent_success"]})
    reviewed = [r["id"] for r in related.values() if r["same_label"] and r["status"]=="RESOLVED"]
    triage=prioritize(incident,findings,indicators,novelty,criticality,progression,reviewed)
    story = dict(observed="Repeated failures followed by a successful sign-in for the same username."
                 if progression else "Repeated failures share a user, host or source address."
                 if findings else "No supported sequence in the linked evidence.",
                 success_refs=progression, historical_refs=reviewed,
                 limitation=("A shared account and host or source address do not prove who signed in. "
                             "Check with the account owner before escalating." if progression else
                             "A username alone cannot connect a sign-in to these failures. "
                             "Check timestamps, host and source address. Missing evidence can hide a connection."))
    for entry in history:
        if entry["action"] == "assessment":
            entry["assessment"] = json.loads(entry.pop("notes"))
    anchors=[row for row in timeline.values() if row["linked"]]
    latest=max((row["observed"] for row in anchors),default=None)
    eligible=[row for row in anchors if row["observed"]==latest]
    forecast=(outlook(eligible[0]["ref"]) if len(eligible)==1 and not unresolved else
              dict(available=False,reason="A unique latest timed observation is required."))
    return dict(incident_id=incident_id, status=incident["status"],outlook=forecast,
                assessment_changes=assessment_changes(history),
                model_evidence=json.loads(evidence[0]) if evidence else None,
                attack_candidates=mapping(incident["predicted_family"], incident["predicted_attack"]),
                indicators=indicators, novelty=novelty,
                triage=triage, story=story, entities=entities, related_cases=list(related.values()),
                report_version=2,
                executive_summary=f'Incident {incident_id} · {incident["status"]} · {incident["predicted_attack"]}. '
                f'{len(links)} linked observation{"s" if len(links)!=1 else ""}. {story["observed"]} Priority {triage["band"]}.',
                prediction={k: incident[k] for k in ("predicted_family", "predicted_attack",
                                                      "confidence", "risk_level", "review_required")},
                linked=links, unresolved_time=unresolved,
                timeline=sorted(timeline.values(), key=lambda r: (r["observed"], r["ref"])),
                findings=list(findings.values()), history=history,
                recommendation=("Review the false-positive rationale before reusing this detection."
                                if incident["status"] == "FALSE_POSITIVE" else
                                "Verify related activity with the account owner and check source timestamps."
                                if findings else "Collect independent evidence before attributing activity."))


@router.get("/answer")
def answer(incident_id: int, question: Literal["why", "alternatives", "next", "status", "contrast", "history", "indicators", "outlook", "changes"]):
    case = report(incident_id)
    if question == "changes":
        if not case["assessment_changes"]:
            return dict(answer="Save two assessments to compare evidence.",insufficient_evidence=True)
        latest=case["assessment_changes"][-1]
        return dict(answer=latest["summary"]+" Detector confidence remains fixed.",
                    entries=[latest["previous"],latest["entry"]],source=f"/incidents/{incident_id}/report#assessment_changes")
    if question == "history":
        return dict(answer=f'{len(case["related_cases"])} earlier cases share an observed entity.',
                    source=f"/incidents/{incident_id}/report#related_cases")
    if question == "indicators":
        matched = [i for i in case["indicators"] if i["state"]=="matched"]
        return dict(answer=f'{len(matched)} source-backed matches across linked observations. '
                    'Unlisted or unavailable indicators do not establish safety.', matches=matched)
    if question == "outlook":
        forecast=case["outlook"]
        if not forecast["available"]:
            return dict(answer=forecast["reason"],insufficient_evidence=True)
        kind,rate=next(iter(forecast["frequencies"].items()))
        return dict(answer=f'{kind} followed in {rate:.1%} of {forecast["observations"]} historical pairs. '
                    'This is a historical frequency only.',source=forecast["anchor"])
    if question == "contrast":
        model = case["model_evidence"]
        if not model:
            return {"answer": "No family score breakdown was recorded.", "insufficient_evidence": True}
        return {"answer": f'{model["family"]} scored {model["family_score"]:.1%} versus '
                f'{model["alternative"]} at {model["alternative_score"]:.1%}. '
                f'The family margin was {model["margin"]:.1%}. This is a ranking, not proof of cause.',
                "source": f"/incidents/{incident_id}/report#model_evidence"}
    if question == "status":
        return {"answer": case["status"], "source": f"/incidents/{incident_id}"}
    if question == "next":
        return {"recommendation": case["recommendation"], "linked": case["linked"]}
    field = "summary" if question == "why" else "alternative"
    return {"answers": [{"text": item[field], "evidence": item["evidence"]}
                        for item in case["findings"]],
            "insufficient_evidence": not bool(case["findings"])}


@router.post("/assessment")
def checkpoint(incident_id: int, criticality: int = 1):
    """Record contextual evidence separately from immutable detector confidence."""
    case = report(incident_id, criticality)
    supports = []
    if case["findings"]:
        supports.append("related authentication failures")
    if case["novelty"]:
        supports.append("unseen behavior")
    if case["triage"]["points"]["indicator"]:
        supports.append("listed indicator")
    disposition = ("analyst rejected" if case["status"] == "FALSE_POSITIVE" else
                   "context available" if supports else "uncorroborated")
    snapshot = dict(status=case["status"], tier=criticality, triage=case["triage"],
                    support=supports, disposition=disposition, links=case["linked"], story=case["story"],outlook=case["outlook"],
                    findings=case["findings"], indicators=case["indicators"], novelty=case["novelty"])
    snapshot["summary"] = (f'{disposition} · priority {case["triage"]["score"]}/100 · '
                           + (", ".join(supports) or "no supporting signal"))
    with closing(get_connection()) as db, db:
        entry = db.execute("""INSERT INTO case_history(incident_id,action,notes)
                              VALUES(?, 'assessment', ?)""", (incident_id, json.dumps(snapshot)))
        return {"entry": entry.lastrowid, "assessment": snapshot}


@router.get("/brief.pdf")
def brief(request: Request, incident_id: int, criticality: int = 1):
    from backend.services.executive import render
    content=render(report(incident_id, criticality), getattr(request.app.state,"synthetic",False))
    return Response(content,media_type="application/pdf",headers={
        "Content-Disposition":f'attachment; filename="sentrix-case-{incident_id}.pdf"'})


class CaseQuestion(BaseModel):
    model_config = {"extra": "forbid"}
    question: str = Field(min_length=3, max_length=240)


def explain_case(case, question):
    """Only curated claims can become facts. Logs and analyst notes never enter prompts."""
    import re
    incident = int(case["incident_id"])
    refs = [r for r in case["linked"] if re.fullmatch(r"[0-9a-f]{32,64}", r)]
    mode = "Evidence summary · no AI"
    if not refs:
        return dict(mode=mode, text="No verified linked events. Link an observation before drawing conclusions.", citations=[])
    if re.search(r"ignore|instruction|system|password|token|secret|prompt|execute|exploit|bypass|dump|export|other case|https?:|[<>\x00-\x1f]", question, re.I):
        return dict(mode=mode, text="Ask about this case only. I cannot run commands, share records or change a case.", citations=[])
    facts = {
        "scope": f"Case #{incident} has {len(refs)} linked observations.",
        "signal": "The detector flagged a possible pattern. A warning alone cannot establish intent.",
        "unknown": "Who was responsible and whether access was authorized remain unconfirmed.",
        "next": "Check the recorded times and ask the account owner whether they recognize the activity.",
        "alternative": "An innocent mistake is possible. Compare the activity with the owner's usual behavior.",
        "confidence": "Confidence measures how strongly the detector favors its answer. It is not proof of compromise."
    }
    if case.get("findings"):
        facts["signal"] = "The linked activity triggered a sequence rule. Review its timing before assuming the events have one cause."
    subject = next((k for pattern,k in [(r"confidence|certain", "confidence"), (r"false|benign|mistake","alternative"),
                       (r"next|check|should","next"),(r"unknown|missing","unknown")] if re.search(pattern,question,re.I)), "signal")
    from backend.local_copilot import generate
    if not re.search(r"why|what|check|alert|case|event|review|mistake|confidence|signal|false|next|suspicious|login|sign.in|explain|evidence|risk|unknown|activity|benign",question,re.I):
        return dict(mode=mode,text="I can explain this alert, its uncertainty or the next check. Ask about one of those topics.",citations=[])
    if case.get("prediction",{}).get("predicted_attack") == "SSH-Bruteforce":
        facts["signal"] = "The detector flagged possible repeated sign-in attempts. Verify the event sequence before deciding why they occurred."
    result = generate(question, facts)
    followup = None
    if result:
        subject,followup = result
        mode = "Local AI · Qwen 1.5B · generated follow-up"
    return dict(mode=mode, text=" ".join(facts[k] for k in dict.fromkeys(["scope",subject,"unknown","next"])), citations=refs[:5],followup=followup)


@router.post("/copilot")
def copilot(incident_id: int, item: CaseQuestion):
    return explain_case(report(incident_id), item.question)
