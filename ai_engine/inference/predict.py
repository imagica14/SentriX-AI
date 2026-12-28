import joblib
import pandas as pd
import numpy as np

from ai_engine.preprocessing.preprocess import preprocess_dataframe

from ai_engine.config.config import (
    STAGE1_MODEL_PATH,
    STAGE1_ENCODER_PATH,
    STAGE1_FEATURES_PATH,
    DOS_MODEL_PATH,
    DOS_ENCODER_PATH,
    DOS_FEATURES_PATH,
    DDOS_MODEL_PATH,
    DDOS_ENCODER_PATH,
    DDOS_FEATURES_PATH,
    BRUTEFORCE_MODEL_PATH,
    BRUTEFORCE_ENCODER_PATH,
    BRUTEFORCE_FEATURES_PATH
)

from ai_engine.explainability.explainer import (
    explain_sentrix_prediction
)


# --------------------------------------------------
# ROUTING CONFIGURATION
# --------------------------------------------------

DEFAULT_ROUTING_CONFIDENCE_THRESHOLD = 0.90

SPECIALIST_FAMILIES = {
    "DoS",
    "DDoS",
    "Brute Force"
}


print("Loading SentriX-AI hierarchical models...")

stage1_model = joblib.load(STAGE1_MODEL_PATH)
stage1_encoder = joblib.load(STAGE1_ENCODER_PATH)
stage1_features = joblib.load(STAGE1_FEATURES_PATH)

dos_model = joblib.load(DOS_MODEL_PATH)
dos_encoder = joblib.load(DOS_ENCODER_PATH)
dos_features = joblib.load(DOS_FEATURES_PATH)

ddos_model = joblib.load(DDOS_MODEL_PATH)
ddos_encoder = joblib.load(DDOS_ENCODER_PATH)
ddos_features = joblib.load(DDOS_FEATURES_PATH)

bruteforce_model = joblib.load(BRUTEFORCE_MODEL_PATH)
bruteforce_encoder = joblib.load(BRUTEFORCE_ENCODER_PATH)
bruteforce_features = joblib.load(BRUTEFORCE_FEATURES_PATH)

print("Stage 1 loaded.")
print("DoS specialist loaded.")
print("DDoS specialist loaded.")
print("Brute Force specialist loaded.")


# --------------------------------------------------
# FEATURE ALIGNMENT
# --------------------------------------------------

def align_features(df, expected_features):

    df = df.copy()

    for column in expected_features:
        if column not in df.columns:
            df[column] = 0

    return df[expected_features]


# --------------------------------------------------
# RISK CLASSIFICATION
# --------------------------------------------------

def get_risk_level(attack):

    attack = str(attack).lower()

    if attack == "benign":
        return "LOW"

    if "infilteration" in attack or "infiltration" in attack:
        return "MEDIUM"

    if "bot" in attack:
        return "CRITICAL"

    if "dos" in attack or "ddos" in attack or "brute" in attack:
        return "CRITICAL"

    if attack == "review_required":
        return "REVIEW"

    return "HIGH"


# --------------------------------------------------
# AMBIGUITY CLASSIFICATION
# --------------------------------------------------

def get_ambiguity_level(confidence):

    if pd.isna(confidence):
        return "NOT_AVAILABLE", True

    if confidence < 0.60:
        return "HIGH_AMBIGUITY", True

    elif confidence < 0.75:
        return "MEDIUM_AMBIGUITY", True

    return "LOW_AMBIGUITY", False


# --------------------------------------------------
# PROBABILITY DISTRIBUTION
# --------------------------------------------------

def probability_distribution(probabilities, encoder):

    probabilities = np.asarray(probabilities).reshape(-1)

    classes = list(encoder.classes_)

    if len(probabilities) != len(classes):
        raise ValueError(
            "Probability count does not match encoder class count."
        )

    return {
        str(label): float(probability)
        for label, probability in zip(classes, probabilities)
    }


# --------------------------------------------------
# PROBABILITY MODEL VALIDATION
# --------------------------------------------------

def validate_probability_model(model, encoder):

    if not hasattr(model, "predict_proba"):
        raise TypeError(
            f"{type(model).__name__} does not support predict_proba."
        )

    model_classes = np.asarray(model.classes_)
    expected_classes = np.arange(len(encoder.classes_))

    if not np.array_equal(model_classes, expected_classes):
        raise ValueError(
            "Model class IDs do not match encoder class IDs. "
            f"Model classes: {model_classes.tolist()}, "
            f"expected: {expected_classes.tolist()}"
        )


validate_probability_model(stage1_model, stage1_encoder)
validate_probability_model(dos_model, dos_encoder)
validate_probability_model(ddos_model, ddos_encoder)
validate_probability_model(bruteforce_model, bruteforce_encoder)


# --------------------------------------------------
# MAIN INFERENCE PIPELINE
# --------------------------------------------------

def sentrix_predict(
    data,
    include_explanations=False,
    include_probabilities=False,
    routing_confidence_threshold=DEFAULT_ROUTING_CONFIDENCE_THRESHOLD
):

    if not 0.0 <= routing_confidence_threshold <= 1.0:
        raise ValueError(
            "routing_confidence_threshold must be between 0 and 1."
        )

    if isinstance(data, str):

        original_df = pd.read_csv(
            data,
            low_memory=False
        )

    elif isinstance(data, pd.DataFrame):

        original_df = data.copy()

    else:

        raise ValueError(
            "Input must be a CSV file path or pandas DataFrame."
        )

    processed_df = preprocess_dataframe(original_df)

    # ---------------- STAGE 1 ----------------

    stage1_input = align_features(
        processed_df,
        stage1_features
    )

    stage1_probability_matrix = (
        stage1_model.predict_proba(stage1_input)
    )

    stage1_indices = np.argmax(
        stage1_probability_matrix,
        axis=1
    )

    predicted_families = stage1_encoder.inverse_transform(
        stage1_indices
    )

    stage1_confidences = np.max(
        stage1_probability_matrix,
        axis=1
    )

    # Top-two probability margin
    sorted_stage1_probabilities = np.sort(
        stage1_probability_matrix,
        axis=1
    )

    top_two_margins = (
        sorted_stage1_probabilities[:, -1]
        - sorted_stage1_probabilities[:, -2]
    )

    # ---------------- STORAGE ----------------

    predicted_attacks = []
    stage2_confidences = []

    stage2_models = []
    stage2_probability_distributions = []

    stage1_probability_distributions = []

    routing_decisions = []
    routing_review_required = []

    stage2_executed = []

    explanation_models = []
    explanation_features = []
    explanation_inputs = []
    explanation_predictions = []
    explanation_confidences = []

    # ---------------- STAGE 2 ----------------

    for i, family in enumerate(predicted_families):

        row = processed_df.iloc[[i]]

        family = str(family)

        active_model = stage1_model
        active_features = stage1_features

        active_input = align_features(
            row,
            stage1_features
        )

        specialist_name = None
        specialist_distribution = None

        # Identify the relevant specialist
        if family == "DoS":

            specialist_model = dos_model
            specialist_encoder = dos_encoder
            specialist_features = dos_features

            specialist_name = "DoS Specialist"

        elif family == "DDoS":

            specialist_model = ddos_model
            specialist_encoder = ddos_encoder
            specialist_features = ddos_features

            specialist_name = "DDoS Specialist"

        elif family == "Brute Force":

            specialist_model = bruteforce_model
            specialist_encoder = bruteforce_encoder
            specialist_features = bruteforce_features

            specialist_name = "Brute Force Specialist"

        else:

            specialist_model = None
            specialist_encoder = None
            specialist_features = None

        # ---------------- ROUTING SAFETY GATE ----------------

        if specialist_model is not None:

            stage1_confidence = float(
                stage1_confidences[i]
            )

            if stage1_confidence < routing_confidence_threshold:

                # Reject specialist routing.
                # Do not execute Stage 2.
                attack = "REVIEW_REQUIRED"

                confidence = np.nan

                routing_decision = "REVIEW_REQUIRED"
                routing_review = True

                executed = False

                explanation_predictions.append(family)
                explanation_confidences.append(
                    stage1_confidence
                )

            else:

                # Stage 1 confidence passes the gate.
                routing_decision = "ACCEPT_SPECIALIST"
                routing_review = False

                # ---------------- SPECIALIST PREDICTION ----------------

                specialist_input = align_features(
                    row,
                    specialist_features
                )

                probabilities = specialist_model.predict_proba(
                    specialist_input
                )

                specialist_index = int(
                    np.argmax(probabilities, axis=1)[0]
                )

                attack = str(
                    specialist_encoder.inverse_transform(
                        np.array([specialist_index])
                    )[0]
                )

                confidence = float(
                    np.max(probabilities, axis=1)[0]
                )

                specialist_distribution = (
                    probability_distribution(
                        probabilities[0],
                        specialist_encoder
                    )
                )

                active_model = specialist_model
                active_features = specialist_features
                active_input = specialist_input

                executed = True

                explanation_predictions.append(attack)
                explanation_confidences.append(
                    stage1_confidence * confidence
                )

        # ---------------- DIRECT FAMILY PREDICTION ----------------

        else:

            attack = family

            # Legacy compatibility:
            # Direct families do not have a Stage 2 specialist.
            confidence = 1.0

            routing_decision = "NOT_APPLICABLE"
            routing_review = False

            executed = False

            explanation_predictions.append(attack)
            explanation_confidences.append(
                float(stage1_confidences[i])
            )

        # ---------------- STORE RESULTS ----------------

        predicted_attacks.append(attack)
        stage2_confidences.append(confidence)

        stage2_models.append(specialist_name)

        stage2_probability_distributions.append(
            specialist_distribution
        )

        stage1_probability_distributions.append(
            probability_distribution(
                stage1_probability_matrix[i],
                stage1_encoder
            )
        )

        routing_decisions.append(routing_decision)
        routing_review_required.append(routing_review)

        stage2_executed.append(executed)

        explanation_models.append(active_model)
        explanation_features.append(active_features)
        explanation_inputs.append(active_input)

    # ---------------- FINAL CONFIDENCE ----------------

    final_confidences = (
        stage1_confidences
        * np.array(stage2_confidences, dtype=float)
    )

    # ---------------- RESULTS ----------------

    results = pd.DataFrame({

        "Predicted_Family": predicted_families,

        "Predicted_Attack": predicted_attacks,

        "Stage1_Confidence": np.round(
            stage1_confidences, 4
        ),

        "Stage2_Confidence": np.round(
            stage2_confidences, 4
        ),

        "Final_Confidence": np.round(
            final_confidences, 4
        ),

        "Stage1_Top_Two_Margin": np.round(
            top_two_margins, 4
        ),

        "Routing_Decision": routing_decisions,

        "Routing_Review_Required": routing_review_required,

        "Routing_Confidence_Threshold": (
            routing_confidence_threshold
        ),

        "Stage2_Executed": stage2_executed
    })

    # ---------------- OPTIONAL PROBABILITIES ----------------

    if include_probabilities:

        results["Stage1_Probabilities"] = (
            stage1_probability_distributions
        )

        results["Stage2_Model"] = stage2_models

        results["Stage2_Probabilities"] = (
            stage2_probability_distributions
        )

        results["Stage2_Applicable"] = [
            model is not None
            for model in stage2_models
        ]

    # ---------------- AMBIGUITY ----------------

    ambiguity_results = (
        results["Final_Confidence"]
        .apply(get_ambiguity_level)
    )

    results["Ambiguity_Level"] = [
        value[0] for value in ambiguity_results
    ]

    results["Review_Required"] = [
        ambiguity_results.iloc[i][1]
        or routing_review_required[i]
        for i in range(len(results))
    ]

    # ---------------- RISK ----------------

    results["Risk_Level"] = (
        results["Predicted_Attack"]
        .apply(get_risk_level)
    )

    # ---------------- EXPLAINABILITY ----------------

    if include_explanations:

        explanations = []

        for i in range(len(results)):

            explanation = explain_sentrix_prediction(

                model=explanation_models[i],

                input_row=explanation_inputs[i],

                feature_names=explanation_features[i],

                predicted_attack=explanation_predictions[i],

                confidence=explanation_confidences[i],

                top_n=5
            )

            explanations.append(explanation)

        results["Explanation"] = explanations

    return results


# --------------------------------------------------
# COMPATIBILITY WRAPPER
# --------------------------------------------------

def predict(
    csv_path,
    include_explanations=False,
    include_probabilities=False,
    routing_confidence_threshold=DEFAULT_ROUTING_CONFIDENCE_THRESHOLD
):

    return sentrix_predict(
        csv_path,
        include_explanations=include_explanations,
        include_probabilities=include_probabilities,
        routing_confidence_threshold=routing_confidence_threshold
    )


# --------------------------------------------------
# MAIN TEST
# --------------------------------------------------

if __name__ == "__main__":

    print("\nSENTRIX-AI — ROUTING SAFETY DIAGNOSTICS")

    csv_file = (
        "datasets/sample/"
        "sentrix_validation_samples.csv"
    )

    results = sentrix_predict(
        csv_file,
        include_explanations=True,
        include_probabilities=True
    )

    print("\nSAMPLE RESULTS")

    display_columns = [
        "Predicted_Family",
        "Predicted_Attack",
        "Stage1_Confidence",
        "Stage2_Confidence",
        "Final_Confidence",
        "Routing_Decision",
        "Stage2_Executed",
        "Review_Required"
    ]

    print(
        results[display_columns]
        .head(10)
        .to_string()
    )

    print("\nROUTING SUMMARY")

    print(
        results["Routing_Decision"]
        .value_counts(dropna=False)
    )

    print("\nFIRST RECORD: STAGE 1 PROBABILITIES")

    print(
        results.iloc[0]["Stage1_Probabilities"]
    )

    print("\nFIRST RECORD: STAGE 2 PROBABILITIES")

    print(
        results.iloc[0]["Stage2_Probabilities"]
    )

    print("\nSENTRIX-AI READY")
