from typing import Annotated

from fastapi import APIRouter, Body, HTTPException
from ai_engine.explainability.family_audit import audit

router = APIRouter(tags=["Explanation"])


@router.post("/explain/family")
def explain_family(records: Annotated[list[dict[str, float]], Body(min_length=11, max_length=128)]):
    """First flow is the query. Other flows define the reference population."""
    try:
        from ai_engine.inference import predict as engine
        if getattr(engine,"PORTABLE_PROFILE",False):
            import numpy as np
            from ai_engine.explainability.family_audit import matrix
            from backend.services.group_effects import explain_groups
            x=matrix(records)
            p=engine.stage1_model.predict_proba(x.iloc[:1])
            target=p.argmax(axis=1)
            args=(engine.stage1_model,x.iloc[:1],target,p.max(axis=1))
            zero=explain_groups(*args)[0]
            median=explain_groups(*args,baseline=x.iloc[1:].median())[0]
            return dict(scope="family",family=str(engine.stage1_encoder.classes_[target[0]]),
                        method=zero["method"],zero=zero,median=median,
                        top_agrees=zero["features"][0]["feature"]==median["features"][0]["feature"],
                        limitations="Reference-dependent group probabilities. Synthetic combinations may be unrealistic.")
        return audit(records)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
