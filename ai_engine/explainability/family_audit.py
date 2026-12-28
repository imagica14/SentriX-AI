"""Stage-one LightGBM TreeSHAP and local surrogate diagnostics."""
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

from ai_engine.inference.predict import stage1_encoder, stage1_features, stage1_model


def matrix(records):
    frame = pd.DataFrame(records)
    if not set(stage1_features).issubset(frame):
        raise ValueError("All Stage 1 feature columns are required")
    data = frame[list(stage1_features)].astype(float)
    if not np.isfinite(data).all(axis=None):
        raise ValueError("Expected complete finite numeric inputs")
    return data


def shap_values(frame):
    booster = stage1_model.booster_
    raw = booster.predict(frame, raw_score=True, num_threads=1)
    values = booster.predict(frame, pred_contrib=True, num_threads=1)
    values = values.reshape(len(frame), len(stage1_encoder.classes_), len(stage1_features)+1)
    if not np.allclose(values.sum(axis=2), raw, atol=1e-6):
        raise ArithmeticError("TreeSHAP additivity check failed")
    return values, raw


def top(vector):
    return {str(stage1_features[i]): float(vector[i])
            for i in np.argsort(-np.abs(vector))[:5] if abs(vector[i]) > 1e-10}


def surrogate(row, reference, target, seed):
    # LIME-style feature retention masks. Each perturbation uses one donor row.
    rng = np.random.default_rng(seed)
    masks = rng.random((512, len(row))) < .8
    donors = reference[rng.integers(len(reference), size=len(masks))]
    masks[:, np.all(reference == row, axis=0)] = False
    inputs = np.where(masks, row, donors)
    scores = stage1_model.booster_.predict(inputs, num_threads=1)[:, target]
    weights = np.exp(-np.mean(inputs != row, axis=1)/.2)
    reg = Ridge(alpha=.5).fit(masks[:384], scores[:384], sample_weight=weights[:384])
    fidelity = reg.score(masks[384:], scores[384:], sample_weight=weights[384:])
    return top(reg.coef_), float(fidelity)


def observed_contrast(frame, raw):
    """Contrast whole reference records only. Never generate modified network traffic."""
    winner = int(raw[0].argmax())
    alternatives = np.flatnonzero(raw[1:].argmax(axis=1)!=winner)+1
    if not len(alternatives):
        return dict(available=False, reason="No contrasting reference classification.")
    candidates = frame.to_numpy()[alternatives]
    query = frame.iloc[0].to_numpy()
    # Fewest differing fields, with deterministic relative distance and family ties.
    counts = np.sum(candidates!=query,axis=1)
    scale = np.maximum(np.maximum(np.abs(candidates),np.abs(query)),1)
    distance = np.mean(np.abs(candidates/scale-query/scale),axis=1)
    order = np.lexsort((raw[alternatives].argmax(axis=1),distance,counts))
    index = int(alternatives[order[0]])
    verified = stage1_model.booster_.predict(frame.iloc[[0,index]],num_threads=1).argmax(axis=1)
    if not np.array_equal(verified,raw[[0,index]].argmax(axis=1)) or verified[0]==verified[1]:
        raise ArithmeticError("Reference result was not reproducible")
    name = str(stage1_encoder.classes_[verified[1]])
    count = int(counts[order[0]])
    return dict(available=True, verified=True, alternative_family=name,
                different_fields=count, contrasting_records=len(alternatives),
                summary=f"The closest supplied record classified differently was {name}. "
                        f"It differed in {count} fields. No individual cause is established.")


def audit(records):
    frame = matrix(records)
    if not 11 <= len(frame) <= 128:
        raise ValueError("Supply one query and 10 to 127 reference flows")
    values, raw = shap_values(frame)
    target = int(raw[0].argmax())
    local = top(values[0, target, :-1])
    reference = frame.to_numpy()[1:]
    runs = [surrogate(frame.to_numpy()[0], reference, target, seed) for seed in (42, 43)]
    first, second = (set(run[0]) for run in runs)
    stability = len(first & second) / max(1, len(first | second))
    overlap = len(first.intersection(local))/max(1,len(first.union(local)))
    fidelity = max(0., min(r[1] for r in runs))
    varied = bool(np.any(reference!=frame.to_numpy()[0]))
    reliability = min(fidelity,stability,overlap) if varied else 0.
    return dict(contrast=observed_contrast(frame,raw),
                reliability=dict(score=reliability,metric="minimum of clipped R2, stability and method overlap",
                                 method_jaccard=overlap,disagreement=overlap<.5,
                                 limited_reference=not varied),
                scope="Stage 1 family only", family=str(stage1_encoder.classes_[target]),
                raw_margin=float(raw[0, target]), base_margin=float(values[0, target, -1]),
                local_shap=local, reference_mean_abs_shap=top(np.abs(values[1:, target, :-1]).mean(axis=0)),
                surrogate_probability_coefficients=runs[0][0], heldout_r2=[r[1] for r in runs],
                top_feature_jaccard=stability, shared_features=sorted(first.intersection(local)),
                limitations="Perturbed flows may be unrealistic. Low R² or unstable rankings weaken the surrogate. No causal interpretation.")
