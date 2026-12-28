"""Parse bounded uploads in a temporary directory without storing raw log content."""
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from fastapi import APIRouter, HTTPException, UploadFile, Query

from backend.ingestion.ingestion_service import ingest_file
from backend.services.event_memory import timestamp

router = APIRouter(tags=["Evidence"])
NAMES = dict(linux="auth.log", windows="security.log", firewall="firewall.log",
             zeek="conn.log", network="flows.csv")


def resolve(value, zone, year):
    if not value or timestamp(value) is not None or zone is None:
        return value
    try:
        local = datetime.fromisoformat(value)
    except ValueError:
        try:
            local = datetime.strptime(value, "%d/%m/%Y %H:%M:%S")
        except ValueError:
            if year is None:
                return value
            try:
                local = datetime.strptime(f"{year} {value}", "%Y %b %d %H:%M:%S")
            except ValueError:
                return value
    first = local.replace(tzinfo=zone, fold=0)
    if first.utcoffset() != local.replace(tzinfo=zone, fold=1).utcoffset():
        return value
    return first.astimezone(timezone.utc).isoformat()


@router.post("/evidence/preview/{source}")
def preview(source: str, file: UploadFile, zone: str | None = None,
            year: int | None = Query(None, ge=1970, le=2100)):
    if source not in NAMES:
        raise HTTPException(422, "Unsupported event source")
    raw = file.file.read(2_000_001)
    if len(raw)>2_000_000 or raw.count(b"\n")>1000:
        raise HTTPException(413, "Use smaller log segments")
    if not raw.strip() or b"\0" in raw:
        raise HTTPException(422, "Expected a nonempty text log")
    try:
        tz = ZoneInfo(zone) if zone else None
        raw.decode("utf-8")
        with TemporaryDirectory() as folder:
            path = Path(folder)/NAMES[source]
            path.write_bytes(raw)
            events = ingest_file(str(path))
        if not 0 < len(events) <= 500:
            raise HTTPException(422, "Expected 1 to 500 parsed observations")
        digest = sha256(raw).hexdigest()
        rows = []
        for event in events:
            if event.source_type != source:
                raise ValueError("Wrong parser")
            event.event_id = f"{digest}:{event.event_id}"
            event.timestamp = resolve(event.timestamp,tz,year)
            rows.append(event.model_dump(exclude={"raw_event"},exclude_none=True))
    except (ValueError, KeyError, IndexError, OverflowError, ZoneInfoNotFoundError) as exc:
        raise HTTPException(422, "Check the log format, year and source timezone") from exc
    return dict(events=rows, unresolved=sum(timestamp(e.get("timestamp")) is None for e in rows))
