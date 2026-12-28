from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class ThreatResult(BaseModel):
    record_id: int
    predicted_family: str
    predicted_attack: str

    stage1_confidence: float
    stage2_confidence: float
    final_confidence: float

    ambiguity_level: str
    review_required: bool
    risk_level: str


class AnalysisResponse(BaseModel):
    total_records: int
    threats_detected: int
    benign_records: int
    review_required: int

    results: List[ThreatResult]


class AnalyticsSummary(BaseModel):
    total_records_analyzed: int
    threats_detected: int
    benign_records: int
    review_required: int

    risk_distribution: Dict[str, int]
    attack_distribution: Dict[str, int]


class SingleFlowRequest(BaseModel):
    features: Dict[str, Any] = Field(
        ...,
        description="Network flow features using CICIDS2018 feature names"
    )
