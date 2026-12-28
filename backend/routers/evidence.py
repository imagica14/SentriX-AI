from typing import Annotated

from fastapi import APIRouter, Body, HTTPException

from backend.schemas.security_event import SecurityEvent
from backend.services.event_memory import investigate, remember

router = APIRouter(prefix="/evidence", tags=["Evidence"])


@router.post("/")
def ingest(events: Annotated[list[SecurityEvent], Body(min_length=1, max_length=500)]):
    try:
        return {"references": remember(events)}
    except ValueError as exc:
        raise HTTPException(422, "Invalid normalized event") from exc


@router.get("/{ref}")
def detail(ref: str):
    try:
        return investigate(ref)
    except KeyError as exc:
        raise HTTPException(404, "Unknown event reference") from exc
