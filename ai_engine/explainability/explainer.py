import pandas as pd
import numpy as np


# ==================================================
# SENTRIX-AI EXPLAINABILITY ENGINE
# ==================================================

def _safe_float(value):

    try:
        value = float(value)

        if np.isnan(value) or np.isinf(value):
            return 0.0

        return value

    except (TypeError, ValueError):
        return 0.0


# ==================================================
# GET GLOBAL FEATURE IMPORTANCE
# FALLBACK METHOD
# ==================================================

def get_model_feature_importance(
    model,
    feature_names,
    top_n=10
):

    if not hasattr(model, "feature_importances_"):

        return pd.DataFrame(
            columns=[
                "feature",
                "importance"
            ]
        )

    importances = np.asarray(
        model.feature_importances_,
        dtype=float
    )

    feature_names = list(feature_names)

    length = min(
        len(importances),
        len(feature_names)
    )

    importance_df = pd.DataFrame({

        "feature":
            feature_names[:length],

        "importance":
            importances[:length]
    })

    importance_df = importance_df.sort_values(
        by="importance",
        ascending=False
    )

    return importance_df.head(
        top_n
    ).reset_index(drop=True)


# ==================================================
# GET LOCAL XGBOOST CONTRIBUTIONS
# ==================================================

def get_local_feature_contributions(
    model,
    input_row,
    feature_names,
    predicted_class=None
):

    try:

        import xgboost as xgb


        # ------------------------------------------
        # Prepare DataFrame
        # ------------------------------------------

        if isinstance(
            input_row,
            pd.DataFrame
        ):

            row_df = input_row.copy()

        elif isinstance(
            input_row,
            pd.Series
        ):

            row_df = pd.DataFrame(
                [input_row]
            )

        else:

            row_df = pd.DataFrame(
                [input_row],
                columns=feature_names
            )


        # Ensure correct feature order
        row_df = row_df[
            list(feature_names)
        ]


        # ------------------------------------------
        # Get XGBoost Booster
        # ------------------------------------------

        if hasattr(
            model,
            "get_booster"
        ):

            booster = model.get_booster()

        elif model.__class__.__name__ == "Booster":

            booster = model

        else:

            return None


        # ------------------------------------------
        # Create DMatrix
        # ------------------------------------------

        matrix = xgb.DMatrix(

            row_df,

            feature_names=
                list(feature_names)
        )


        # ------------------------------------------
        # Get local contributions
        # ------------------------------------------

        contributions = booster.predict(

            matrix,

            pred_contribs=True,

            strict_shape=True
        )


        contributions = np.asarray(
            contributions
        )


        return contributions


    except Exception as e:

        print(
            f"[Explainability Warning] "
            f"Local contribution calculation failed: "
            f"{e}"
        )

        return None


# ==================================================
# SELECT CORRECT CLASS CONTRIBUTIONS
# ==================================================

def select_class_contributions(
    contributions,
    feature_count,
    predicted_class_index=None
):

    if contributions is None:

        return None


    contributions = np.asarray(
        contributions
    )


    # ----------------------------------------------
    # Binary / single output
    #
    # Possible:
    # (1, features + bias)
    # ----------------------------------------------

    if contributions.ndim == 2:

        result = contributions[0]

        return result[:feature_count]


    # ----------------------------------------------
    # Multiclass output
    #
    # Possible:
    # (1, classes, features + bias)
    # ----------------------------------------------

    if contributions.ndim == 3:

        class_contributions = contributions[0]


        # If predicted class index is unavailable,
        # select the class with strongest total
        # absolute contribution
        if predicted_class_index is None:

            class_scores = np.sum(

                np.abs(
                    class_contributions
                ),

                axis=1
            )

            predicted_class_index = int(
                np.argmax(
                    class_scores
                )
            )


        # Prevent index errors
        predicted_class_index = min(

            int(predicted_class_index),

            class_contributions.shape[0] - 1
        )


        result = class_contributions[
            predicted_class_index
        ]


        return result[
            :feature_count
        ]


    # ----------------------------------------------
    # Unexpected shape
    # ----------------------------------------------

    return None


# ==================================================
# GET PREDICTED CLASS INDEX
# ==================================================

def get_predicted_class_index(
    model,
    input_row,
    feature_names
):

    try:

        if isinstance(
            input_row,
            pd.DataFrame
        ):

            row_df = input_row[
                list(feature_names)
            ]

        elif isinstance(
            input_row,
            pd.Series
        ):

            row_df = pd.DataFrame(
                [input_row]
            )[list(feature_names)]

        else:

            row_df = pd.DataFrame(
                [input_row],
                columns=feature_names
            )


        probabilities = model.predict_proba(
            row_df
        )


        return int(
            np.argmax(
                probabilities[0]
            )
        )


    except Exception:

        return None


# ==================================================
# EXPLAIN INDIVIDUAL PREDICTION
# ==================================================

def explain_prediction(

    model,

    input_row,

    feature_names,

    top_n=5
):

    feature_names = list(
        feature_names
    )


    # ----------------------------------------------
    # Normalize row
    # ----------------------------------------------

    if isinstance(
        input_row,
        pd.DataFrame
    ):

        row = input_row.iloc[0]

    elif isinstance(
        input_row,
        pd.Series
    ):

        row = input_row

    else:

        row = pd.Series(

            input_row,

            index=feature_names
        )


    # ----------------------------------------------
    # Get predicted class index
    # ----------------------------------------------

    predicted_class_index = (
        get_predicted_class_index(

            model=model,

            input_row=input_row,

            feature_names=feature_names
        )
    )


    # ----------------------------------------------
    # Get raw local contributions
    # ----------------------------------------------

    raw_contributions = (
        get_local_feature_contributions(

            model=model,

            input_row=input_row,

            feature_names=feature_names,

            predicted_class=
                predicted_class_index
        )
    )


    # ----------------------------------------------
    # Select correct class
    # ----------------------------------------------

    contributions = (
        select_class_contributions(

            contributions=
                raw_contributions,

            feature_count=
                len(feature_names),

            predicted_class_index=
                predicted_class_index
        )
    )


    # ----------------------------------------------
    # LOCAL EXPLANATION
    # ----------------------------------------------

    if contributions is not None:

        feature_data = []


        for i, feature in enumerate(
            feature_names
        ):

            if i >= len(contributions):

                break


            contribution = _safe_float(
                contributions[i]
            )


            feature_data.append({

                "feature":
                    str(feature),

                "value":
                    _safe_float(
                        row.get(
                            feature,
                            0
                        )
                    ),

                "importance":
                    round(
                        abs(
                            contribution
                        ),
                        6
                    ),

                "contribution":
                    round(
                        contribution,
                        6
                    )
            })


        # Remove features with zero contribution
        meaningful_features = [

            feature

            for feature in feature_data

            if abs(
                feature["contribution"]
            ) > 0.000001
        ]


        # Sort by absolute contribution
        meaningful_features = sorted(

            meaningful_features,

            key=lambda x: abs(
                x["contribution"]
            ),

            reverse=True
        )


        # If we actually found meaningful features
        if meaningful_features:

            return {

                "top_features":
                    meaningful_features[
                        :top_n
                    ],

                "explanation_available":
                    True,

                "explanation_type":
                    "LOCAL_MODEL_CONTRIBUTION"
            }


    # ----------------------------------------------
    # FALLBACK TO GLOBAL IMPORTANCE
    # ----------------------------------------------

    importance_df = (
        get_model_feature_importance(

            model=model,

            feature_names=feature_names,

            top_n=len(
                feature_names
            )
        )
    )


    if importance_df.empty:

        return {

            "top_features": [],

            "explanation_available":
                False,

            "explanation_type":
                "UNAVAILABLE"
        }


    explanation_features = []


    for _, item in (
        importance_df.head(
            top_n
        ).iterrows()
    ):

        feature = item["feature"]


        explanation_features.append({

            "feature":
                str(feature),

            "value":
                _safe_float(
                    row.get(
                        feature,
                        0
                    )
                ),

            "importance":
                round(
                    _safe_float(
                        item["importance"]
                    ),
                    6
                )
        })


    return {

        "top_features":
            explanation_features,

        "explanation_available":
            True,

        "explanation_type":
            "GLOBAL_IMPORTANCE_FALLBACK"
    }


# ==================================================
# HUMAN-READABLE EXPLANATION
# ==================================================

def generate_explanation_text(

    predicted_attack,

    confidence,

    explanation
):

    confidence_percent = round(

        _safe_float(
            confidence
        ) * 100,

        2
    )


    if not explanation.get(
        "explanation_available",
        False
    ):

        return (

            f"SentriX-AI detected "

            f"{predicted_attack} with "

            f"{confidence_percent}% confidence. "

            f"Feature attribution is unavailable."
        )


    features = explanation.get(
        "top_features",
        []
    )


    if not features:

        return (

            f"SentriX-AI detected "

            f"{predicted_attack} with "

            f"{confidence_percent}% confidence."
        )


    descriptions = []


    for feature in features:

        name = feature.get(
            "feature"
        )


        contribution = feature.get(
            "contribution"
        )


        if contribution is None:

            descriptions.append(
                str(name)
            )


        elif contribution > 0:

            descriptions.append(

                f"{name} "
                f"(increased likelihood)"
            )


        elif contribution < 0:

            descriptions.append(

                f"{name} "
                f"(reduced likelihood)"
            )


    feature_text = ", ".join(
        descriptions
    )


    explanation_type = (
        explanation.get(
            "explanation_type"
        )
    )


    if explanation_type == (
        "LOCAL_MODEL_CONTRIBUTION"
    ):

        return (

            f"SentriX-AI detected "

            f"{predicted_attack} with "

            f"{confidence_percent}% confidence. "

            f"For this specific network flow, "

            f"the strongest feature contributions were: "

            f"{feature_text}."
        )


    return (

        f"SentriX-AI detected "

        f"{predicted_attack} with "

        f"{confidence_percent}% confidence. "

        f"The most globally important "

        f"model features were: "

        f"{feature_text}."
    )


# ==================================================
# COMPLETE SENTRIX-AI EXPLANATION PIPELINE
# ==================================================

def explain_sentrix_prediction(

    model,

    input_row,

    feature_names,

    predicted_attack,

    confidence,

    top_n=5
):

    explanation = explain_prediction(

        model=model,

        input_row=input_row,

        feature_names=feature_names,

        top_n=top_n
    )


    explanation["summary"] = (
        generate_explanation_text(

            predicted_attack=
                predicted_attack,

            confidence=
                confidence,

            explanation=
                explanation
        )
    )


    return explanation