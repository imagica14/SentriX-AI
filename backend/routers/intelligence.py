from typing import Literal
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from backend.services.context import lookup

router = APIRouter(tags=["Intelligence"])


class Indicator(BaseModel):
    kind: Literal["ip", "domain", "sha256"]
    value: str = Field(min_length=1, max_length=255)


@router.post("/intelligence/lookup")
def enrich(item: Indicator):
    try:
        return lookup(item.kind, item.value)
    except ValueError as exc:
        raise HTTPException(422, "Invalid indicator") from exc
