from fastapi import APIRouter, UploadFile, File, HTTPException, Request
import pandas as pd
import io
import csv
from backend.services.context import mapping
from backend.services.monitor import observe
from backend.services.specialist_evidence import explain as specialist_evidence
from hashlib import sha256
import numpy as np
from ai_engine.preprocessing.preprocess import EXPECTED_FEATURES
from backend.routers.analytics import update_latest_results

from backend.services.prediction_service import run_prediction

from backend.services.incident_service import (
    create_incident_if_needed
)


router = APIRouter(
    tags=["Prediction"]
)


@router.post("/predict")
async def predict_csv(
    file: UploadFile = File(...), request: Request = None, require_complete: bool = False
):

    # ----------------------------------------------
    # Validate file
    # ----------------------------------------------

    if not file.filename.endswith(".csv"):

        raise HTTPException(
            status_code=400,
            detail="Only CSV files are supported."
        )


    # ----------------------------------------------
    # Read uploaded CSV
    # ----------------------------------------------

    try:

        contents = await file.read()
        if request is not None and getattr(request.app.state, "reviewer", False):
            from backend.routers.console import flow_template
            if contents != flow_template(request).body:
                raise HTTPException(422, "Reviewer mode accepts only the bundled synthetic flow.")

        reader = csv.reader(io.TextIOWrapper(io.BytesIO(contents), encoding="utf-8-sig",newline=""),strict=True)
        header = [c.strip() for c in next(reader)]
        if len(header)>256:
            raise HTTPException(413, "Too many columns")
        if not all(header) or len(set(header)) != len(header) or b"\x00" in contents:
            raise HTTPException(422, "Expected unique named columns and text data")
        for count, fields in enumerate(reader,1):
            if count>2000:
                raise HTTPException(413,"Too many records")
            if fields and len(fields)!=len(header):
                raise HTTPException(422,"Field count differs from header")
        df = pd.read_csv(
            io.BytesIO(contents),
            low_memory=False
        )

    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            status_code=400,
            detail="Could not read CSV"
        )


    # ----------------------------------------------
    df.columns = df.columns.str.strip()
    if "Attempted Category" in df or {"Flow ID","Total Fwd Packet","Total Bwd packets"} <= set(df.columns):
        raise HTTPException(422,"Different flow schema. Use network ingestion for corrected CICIDS2017.")
    features = df.columns.intersection(EXPECTED_FEATURES)
    if len(df) > 2000 or len(df.columns) > 256:
        raise HTTPException(413, "Split the upload into smaller flow batches.")
    if df.empty or not len(features) or df.columns.has_duplicates:
        raise HTTPException(422, "Provide rows with recognized, unique flow features.")
    numeric = df[features].apply(pd.to_numeric, errors="coerce")
    observed = np.isfinite(numeric).sum(axis=1).to_numpy()
    expected = len(EXPECTED_FEATURES)
    missing = [name for name in EXPECTED_FEATURES if name not in features]

    def stop(reason):
        # Only server-defined names and numeric record positions can enter this text.
        raise HTTPException(422, "No flows scored. " + reason)

    if not observed.all():
        stop(f"Record {int(np.flatnonzero(observed == 0)[0])+1} has no usable measurements. "
             "Use the flow template and supply numeric values.")
    # A full 78-column header does not guarantee representable measurements.
    for name in features:
        values = numeric[name].to_numpy(dtype=float)
        finite = np.isfinite(values)
        bad = finite & (np.abs(values) > np.finfo(np.float32).max)
        reason = "exceeds the detector’s numeric range"
        if name in ("Protocol", "Dst Port", "Tot Fwd Pkts", "Tot Bwd Pkts"):
            upper = {"Protocol":255, "Dst Port":65535}.get(name)
            bad |= finite & ((values < 0) | (np.trunc(values) != values))
            reason = "must be a non-negative whole number"
            if upper is not None:
                bad |= finite & (values > upper)
                reason = f"must be a whole number from 0 to {upper}"
        elif name == "Flow Duration":
            bad |= finite & (values < 0)
            reason = "must be non-negative and within numeric range"
        if bad.any():
            stop(f"Record {int(np.flatnonzero(bad)[0])+1}, {name} {reason}. Check the original export.")
    if require_complete and missing:
        stop(f"{len(missing)} required columns missing, including {', '.join(missing[:3])}. "
             "Compare your headers with the 78-column template.")
    if require_complete and (observed < expected).any():
        pos = int(np.flatnonzero(observed < expected)[0])
        invalid = list(features[~np.isfinite(numeric.iloc[pos].to_numpy(dtype=float))])
        stop(f"Record {pos+1} needs numeric values for {', '.join(invalid[:3])}. "
             "Re-export those measurements and upload the corrected file.")
    incomplete = int((observed < expected).sum())
    caution = ("Missing or invalid measurements were filled using this batch’s median or zero. "
               "Check the original flow before relying on the score, even if confidence is high.")
    quality = dict(expected=expected, missing_columns=missing,
                   ignored_columns=len(df.columns)-len(features),
                   incomplete_rows=incomplete,
                   warning=f"{incomplete} of {len(df)} flows need an input check. {caution}" if incomplete else None)

    # Run SentriX-AI prediction
    # ----------------------------------------------

    try:

        results = run_prediction(
            df,
            include_explanations=True,
            include_probabilities=True
        )

    except Exception as e:

        raise HTTPException(
            status_code=500,
            detail="Prediction failed"
        )


    # ----------------------------------------------
    # Convert predictions and create incidents
    # ----------------------------------------------

    try:
        specialist = specialist_evidence(df,results)
    except (ValueError, ArithmeticError, RuntimeError, KeyError, TypeError):
        # Attribution failures must never turn an alert into a negative.
        specialist = {}
    # Unrouted specialists have no score. Preserve that distinction in JSON and SQLite.
    results = results.astype(object).where(results.notna(), None)
    upload_digest = sha256(contents).hexdigest()
    prediction_results = []

    incidents_created = 0
    existing_incidents = 0


    for position, (index, row) in enumerate(results.iterrows()):
        count = int(observed[position])
        input_check = dict(observed=count, expected=expected,
                           missing=len(missing), invalid=len(features)-count,
                           needs_check=count < expected,
                           warning=caution if count < expected else None)

        explanation = row.get(
            "Explanation",
            {}
        )


        # ------------------------------------------
        # Create incident when required
        # ------------------------------------------

        distribution = row["Stage1_Probabilities"]
        winner, runner = sorted(distribution, key=distribution.get, reverse=True)[:2]
        evidence = dict(
            input_quality=input_check,
            scope="family" if not row["Stage2_Executed"] else "specialist",
            family=winner, family_score=distribution[winner],
            alternative=runner, alternative_score=distribution[runner],
            margin=distribution[winner] - distribution[runner],
            routing=row["Routing_Decision"],
            method=explanation.get("explanation_type", "unavailable"),
            features=[{k:v for k,v in item.items() if k in {"feature","importance","contribution"}}
                      for item in explanation.get("top_features", [])],
        )
        if not row["Stage2_Executed"] and index in specialist:
            evidence.update(specialist[index])
            explanation=dict(summary=f"{winner} family score compared with a zero reference across five feature groups.",
                             top_features=evidence["features"])
        if row["Stage2_Executed"]:
            evidence.update(specialist.get(index,dict(method="UNVERIFIED",verified=False,features=[])))
            if evidence["verified"]:
                summary = (f"{row['Predicted_Attack']} specialist evidence in {evidence['units']} "
                           f"reconstructs the specialist score within 0.00001. "
                           "The final score also depends on the family classifier.")
            else:
                summary = "Specialist attribution unavailable. Review the family and specialist scores separately."
            explanation = dict(summary=summary, top_features=evidence["features"])
        incident_result = create_incident_if_needed(
            model_evidence=evidence,

            record_id=int(index),
            upload_digest=upload_digest,

            predicted_family=str(
                row["Predicted_Family"]
            ),

            predicted_attack=str(
                row["Predicted_Attack"]
            ),

            confidence=row["Final_Confidence"],

            risk_level=str(
                row["Risk_Level"]
            ),

            ambiguity_level=str(
                row["Ambiguity_Level"]
            ),

            review_required=bool(
                row["Review_Required"]
            )
        )


        # ------------------------------------------
        # Incident statistics
        # ------------------------------------------

        if incident_result["created"]:

            incidents_created += 1

        elif incident_result["incident_id"] is not None:

            existing_incidents += 1


        # ------------------------------------------
        # Prediction result
        # ------------------------------------------

        prediction_results.append({

            "record_id": int(index),
            "input_quality": input_check,
            "model_evidence": evidence,
            "attack_candidates": mapping(row["Predicted_Family"], row["Predicted_Attack"]),

            "predicted_family":
                str(row["Predicted_Family"]),

            "predicted_attack":
                str(row["Predicted_Attack"]),

            "stage1_confidence":
                float(row["Stage1_Confidence"]),

            "stage2_confidence":
                row["Stage2_Confidence"],

            "final_confidence":
                row["Final_Confidence"],

            "ambiguity_level":
                str(row["Ambiguity_Level"]),

            "review_required":
                bool(row["Review_Required"]),

            "risk_level":
                str(row["Risk_Level"]),

            "ai_explanation":
                explanation.get("summary"),

            "top_contributing_features":
                explanation.get(
                    "top_features",
                    []
                ),

            "incident":
                incident_result
        })


    # ----------------------------------------------
    # System summary
    # ----------------------------------------------

    observe(results, upload_digest)
    update_latest_results(results)
    total_records = len(results)


    threats_detected = int(
        (
            results["Predicted_Attack"]
            .astype(str)
            .str.lower()
            != "benign"
        ).sum()
    )


    benign_records = (
        total_records
        - threats_detected
    )


    review_required = int(
        results["Review_Required"].sum()
    )


    # ----------------------------------------------
    # Final API response
    # ----------------------------------------------

    return {

        "system": "SentriX-AI",
        "input_quality": quality,

        "total_records":
            total_records,

        "threats_detected":
            threats_detected,

        "benign_records":
            benign_records,

        "review_required":
            review_required,

        "incidents_created":
            incidents_created,

        "existing_incidents":
            existing_incidents,

        "results":
            prediction_results
    }