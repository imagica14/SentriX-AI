"""Versioned defensive hypotheses, offline indicators and transparent policy scores."""
from datetime import datetime, timezone
from functools import lru_cache
from ipaddress import ip_address
import json
import os
from pathlib import Path
import re

TECHNIQUES = {
    "T1110": ("Brute Force", "Credential Access", "2.8", "Repeated credential attempts may indicate guessing."),
    "T1498": ("Network Denial of Service", "Impact", "1.2", "Traffic may impair network availability."),
    "T1499": ("Endpoint Denial of Service", "Impact", "1.2", "Requests may exhaust resources on a service."),
}


def mapping(family, attack):
    ids = []
    if attack != "REVIEW_REQUIRED":
        if family == "Brute Force" and attack in {"FTP-BruteForce", "SSH-Bruteforce", "Brute Force -Web"}:
            ids = ["T1110"]
        elif family in {"DDoS", "DoS"}:
            ids = ["T1498", "T1499"]
    return [{"id": code, "name": name, "tactic": tactic, "version": version,
             "description": description, "status": "candidate",
             "source": f"https://attack.mitre.org/techniques/{code}/"}
            for code in ids for name, tactic, version, description in [TECHNIQUES[code]]]


def normalize(kind, value):
    value = value.strip().lower()
    if kind == "ip":
        return str(ip_address(value))
    if kind == "sha256" and re.fullmatch("[0-9a-f]{64}", value):
        return value
    if kind == "domain":
        domain = value.rstrip(".").encode("idna").decode()
        if len(domain) <= 253 and "." in domain and all(
            re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", part)
            for part in domain.split(".")
        ):
            return domain
    raise ValueError("Invalid indicator")


@lru_cache(maxsize=2)
def index_feed(path, modified, size):
    if size > 5_000_000:
        raise ValueError("Feed too large")
    entries = json.loads(Path(path).read_text())
    index = {}
    for item in entries:
        key = (item["kind"], normalize(item["kind"], item["value"]))
        expiry = datetime.fromisoformat(item["expires"])
        if not expiry.tzinfo or item["verdict"] not in ("malicious", "benign", "suspicious"):
            raise ValueError("Invalid indicator metadata")
        if not isinstance(item["source"], str) or not item["source"].strip() or key in index:
            raise ValueError("Missing source or duplicate")
        index[key] = (expiry, {k: item[k] for k in ("source", "expires", "verdict")})
    return index


def lookup(kind, value):
    key = normalize(kind, value)
    response = dict(kind=kind, value=key, verdict="unknown")
    path = os.getenv("SENTRIX_FEED")
    if not path:
        return dict(response, state="unconfigured")
    try:
        stat = Path(path).stat()
        record = index_feed(path, stat.st_mtime_ns, stat.st_size).get((kind, key))
        if not record:
            return dict(response, state="unlisted")
        expires, data = record
        if expires <= datetime.now(timezone.utc):
            return dict(response, state="expired", source=data["source"], expires=data["expires"])
        return dict(response, state="matched", **data)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError):
        return dict(response, state="unavailable")


def prioritize(prediction, findings, matches, novelty, criticality=1, progression=(), reviewed=()):
    """Policy points are not probabilities. Never alter the model score."""
    if criticality not in (1, 2, 3):
        raise ValueError("Invalid asset tier")
    confidence = prediction["confidence"]
    base = {"LOW": 5, "MEDIUM": 20, "HIGH": 35, "CRITICAL": 50}.get(prediction["risk_level"], 10)
    parts = {"severity": base, "asset": (criticality-1)*8,
             "model": round(10*confidence) if confidence is not None else 0,
             "correlation": 15 if findings else 0,
             "indicator": 20 if any(x["verdict"] == "malicious" for x in matches) else 0,
             "progression": 5 if progression else 0, "related_review": 3 if reviewed else 0,
             "novelty": 5 if novelty else 0}

    def level(score):
        return "CRITICAL" if score >= 75 else "HIGH" if score >= 50 else "MEDIUM" if score >= 25 else "LOW"

    total = sum(parts.values())
    return dict(policy="triage-v2", initial_confidence=confidence, points=parts, score=min(total, 100),
                band=level(total), without={k: level(total-v) for k, v in parts.items() if v},
                review=bool(prediction["review_required"] or confidence is None or total >= 50))
