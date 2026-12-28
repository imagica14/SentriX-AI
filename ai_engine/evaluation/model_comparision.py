
import json
import time
import warnings
from pathlib import Path

import joblib
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    f1_score,
    precision_score,
    recall_score,
)

from ai_engine.inference.predict import sentrix_predict


# ============================================================
# CONFIGURATION
# ============================================================

ROOT_DIR = Path(__file__).resolve().parents[2]

DATASET_PATH = (
    ROOT_DIR / "datasets" / "sample" / "sentrix_retest_dataset.csv"
)

RESULTS_DIR = ROOT_DIR / "results" / "benchmark"

XGB_MODEL_PATH = (
    ROOT_DIR
    / "ai_engine"
    / "saved_models"
    / "old_models"
    / "final_xgboost_improved.pkl"
)

XGB_ENCODER_PATH = (
    ROOT_DIR
    / "ai_engine"
    / "saved_models"
    / "old_models"
    / "label_encoder_improved.pkl"
)

LABEL_COLUMN = "Attack_Label"
FAMILY_COLUMN = "Attack_Family"
TIMESTAMP_COLUMN = "Timestamp"


# ============================================================
# DATASET LOADING
# ============================================================

def load_dataset():
    """Load evaluation features and ground-truth attack labels."""

    if not DATASET_PATH.is_file():
        raise FileNotFoundError(
            f"Evaluation dataset not found: {DATASET_PATH}"
        )

    df = pd.read_csv(DATASET_PATH, low_memory=False)

    required_columns = {LABEL_COLUMN, FAMILY_COLUMN}
    missing_columns = required_columns - set(df.columns)

    if missing_columns:
        raise ValueError(
            f"Dataset is missing required columns: "
            f"{sorted(missing_columns)}"
        )

    y = df[LABEL_COLUMN].astype(str).reset_index(drop=True)

    X = df.drop(
        columns=[
            LABEL_COLUMN,
            FAMILY_COLUMN,
            TIMESTAMP_COLUMN,
        ],
        errors="ignore",
    ).reset_index(drop=True)

    if X.empty or y.empty:
        raise ValueError("The evaluation dataset is empty.")

    if len(X) != len(y):
        raise ValueError(
            "Feature and label row counts do not match."
        )

    print(f"Dataset loaded: {len(X)} records")
    print(f"Feature count: {X.shape[1]}")

    return X, y


# ============================================================
# METRICS
# ============================================================

def evaluate_predictions(y_true, y_pred):
    """Calculate consistent classification metrics."""

    return {
        "accuracy": float(
            accuracy_score(y_true, y_pred)
        ),
        "macro_f1": float(
            f1_score(
                y_true,
                y_pred,
                average="macro",
                zero_division=0,
            )
        ),
        "macro_precision": float(
            precision_score(
                y_true,
                y_pred,
                average="macro",
                zero_division=0,
            )
        ),
        "macro_recall": float(
            recall_score(
                y_true,
                y_pred,
                average="macro",
                zero_division=0,
            )
        ),
    }


def build_per_class_report(y_true, y_pred, model_name):
    """Create class-level precision, recall, F1 and support."""

    report = classification_report(
        y_true,
        y_pred,
        output_dict=True,
        zero_division=0,
    )

    rows = []

    for label, metrics in report.items():
        if label in {
            "accuracy",
            "macro avg",
            "weighted avg",
        }:
            continue

        rows.append({
            "model": model_name,
            "attack_class": label,
            "precision": float(metrics["precision"]),
            "recall": float(metrics["recall"]),
            "f1_score": float(metrics["f1-score"]),
            "support": int(metrics["support"]),
        })

    return rows


# ============================================================
# HIERARCHICAL SENTRIX EVALUATION
# ============================================================

def evaluate_hierarchical(X):
    """
    Evaluate the existing hierarchical SentriX pipeline.

    Warm-up is excluded from the measured prediction time.
    """

    warmup_size = min(10, len(X))

    sentrix_predict(X.head(warmup_size).copy())

    start_time = time.perf_counter()
    result = sentrix_predict(X.copy())
    elapsed = time.perf_counter() - start_time

    if "Predicted_Attack" not in result.columns:
        raise ValueError(
            "SentriX output does not contain Predicted_Attack."
        )

    predictions = (
        result["Predicted_Attack"]
        .astype(str)
        .reset_index(drop=True)
    )

    if len(predictions) != len(X):
        raise ValueError(
            "Hierarchical prediction count does not match "
            "the evaluation dataset."
        )

    return predictions, elapsed


# ============================================================
# STANDALONE XGBOOST EVALUATION
# ============================================================

def evaluate_standalone_xgboost(X):
    """
    Evaluate the existing standalone XGBoost artifact.

    Uses the model's stored feature order and encoder.
    No model retraining or artifact modification is performed.
    """

    if not XGB_MODEL_PATH.is_file():
        raise FileNotFoundError(
            f"XGBoost model not found: {XGB_MODEL_PATH}"
        )

    if not XGB_ENCODER_PATH.is_file():
        raise FileNotFoundError(
            f"XGBoost encoder not found: {XGB_ENCODER_PATH}"
        )

    with warnings.catch_warnings():
        warnings.filterwarnings(
            "ignore",
            message=".*serialized model.*",
            category=UserWarning,
        )

        model = joblib.load(XGB_MODEL_PATH)
        encoder = joblib.load(XGB_ENCODER_PATH)

    if not hasattr(model, "feature_names_in_"):
        raise ValueError(
            "The XGBoost model does not expose feature_names_in_."
        )

    expected_features = list(model.feature_names_in_)

    missing_features = [
        feature
        for feature in expected_features
        if feature not in X.columns
    ]

    if missing_features:
        raise ValueError(
            "The evaluation dataset is missing XGBoost features: "
            f"{missing_features}"
        )

    features = X[expected_features].copy()

    features = features.apply(
        pd.to_numeric,
        errors="coerce",
    )

    features = features.replace(
        [float("inf"), float("-inf")],
        float("nan"),
    )

    features = features.fillna(0)

    # Warm-up is excluded from the measured prediction time.
    model.predict(
        features.head(min(10, len(features)))
    )

    start_time = time.perf_counter()
    predicted_ids = model.predict(features)
    elapsed = time.perf_counter() - start_time

    predictions = encoder.inverse_transform(
        predicted_ids.astype(int)
    )

    predictions = pd.Series(
        predictions,
        dtype=str,
    ).reset_index(drop=True)

    if len(predictions) != len(X):
        raise ValueError(
            "XGBoost prediction count does not match "
            "the evaluation dataset."
        )

    return predictions, elapsed


# ============================================================
# MODEL SELECTION
# ============================================================

def generate_model_selection_report(comparison):
    """
    Rank successfully evaluated candidates.

    Primary criterion: macro-F1.
    Secondary criterion: accuracy.

    Runtime is reported but is not used as a ranking criterion,
    because the candidates use different preprocessing paths.
    """

    successful = comparison[
        (comparison["status"] == "success")
        & comparison["macro_f1"].notna()
        & comparison["accuracy"].notna()
    ].copy()

    if successful.empty:
        raise ValueError(
            "No successfully evaluated models are available "
            "for model selection."
        )

    successful = successful.sort_values(
        by=["macro_f1", "accuracy"],
        ascending=[False, False],
    ).reset_index(drop=True)

    successful.insert(
        0,
        "rank",
        range(1, len(successful) + 1),
    )

    successful["recommended_by_metrics"] = (
        successful["rank"] == 1
    )

    successful["selection_criteria"] = (
        "Macro-F1 descending, then accuracy descending"
    )

    successful["selection_note"] = (
        "Preliminary recommendation only. Confirm performance "
        "on independent data and review class-level errors, "
        "operational latency, and deployment requirements."
    )

    return successful


# ============================================================
# MAIN BENCHMARK WORKFLOW
# ============================================================

def main():
    RESULTS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    X, y = load_dataset()

    candidates = {
        "Hierarchical SentriX": evaluate_hierarchical,
        "Standalone XGBoost": evaluate_standalone_xgboost,
    }

    summary_rows = []
    per_class_rows = []

    prediction_frame = pd.DataFrame({
        "Actual_Attack": y,
    })

    # --------------------------------------------------------
    # Evaluate each candidate
    # --------------------------------------------------------

    for model_name, evaluator in candidates.items():
        print(f"\nEvaluating {model_name}...")

        try:
            predictions, elapsed = evaluator(X)

            metrics = evaluate_predictions(
                y,
                predictions,
            )

            throughput = (
                len(y) / elapsed
                if elapsed > 0
                else None
            )

            row = {
                "model": model_name,
                **metrics,
                "elapsed_seconds": float(elapsed),
                "records_per_second": (
                    float(throughput)
                    if throughput is not None
                    else None
                ),
                "status": "success",
                "error": None,
            }

            prediction_frame[model_name] = predictions

            prediction_frame[
                f"{model_name}_Correct"
            ] = predictions.eq(y)

            per_class_rows.extend(
                build_per_class_report(
                    y,
                    predictions,
                    model_name,
                )
            )

            print(
                f"Accuracy: {metrics['accuracy']:.2%}"
            )

            print(
                f"Macro-F1: {metrics['macro_f1']:.4f}"
            )

            print(
                f"Macro-Precision: "
                f"{metrics['macro_precision']:.4f}"
            )

            print(
                f"Macro-Recall: "
                f"{metrics['macro_recall']:.4f}"
            )

            print(
                f"Elapsed: {elapsed:.3f} seconds"
            )

        except Exception as exc:
            error_message = (
                f"{type(exc).__name__}: {exc}"
            )

            print(f"Evaluation failed: {error_message}")

            row = {
                "model": model_name,
                "accuracy": None,
                "macro_f1": None,
                "macro_precision": None,
                "macro_recall": None,
                "elapsed_seconds": None,
                "records_per_second": None,
                "status": "failed",
                "error": error_message,
            }

        summary_rows.append(row)

    comparison = pd.DataFrame(summary_rows)

    # --------------------------------------------------------
    # Save comparison summary
    # --------------------------------------------------------

    comparison_path = (
        RESULTS_DIR / "model_comparison.csv"
    )

    comparison.to_csv(
        comparison_path,
        index=False,
    )

    # --------------------------------------------------------
    # Save predictions
    # --------------------------------------------------------

    predictions_path = (
        RESULTS_DIR / "model_comparison_predictions.csv"
    )

    prediction_frame.to_csv(
        predictions_path,
        index=False,
    )

    # --------------------------------------------------------
    # Save per-class metrics
    # --------------------------------------------------------

    per_class_path = (
        RESULTS_DIR / "model_comparison_per_class.csv"
    )

    pd.DataFrame(
        per_class_rows,
        columns=[
            "model",
            "attack_class",
            "precision",
            "recall",
            "f1_score",
            "support",
        ],
    ).to_csv(
        per_class_path,
        index=False,
    )

    # --------------------------------------------------------
    # Generate and save model-selection report
    # --------------------------------------------------------

    selection_path = (
        RESULTS_DIR / "model_selection_report.csv"
    )

    successful = comparison[
        comparison["status"] == "success"
    ]

    selection_report = pd.DataFrame()

    if not successful.empty:
        selection_report = (
            generate_model_selection_report(comparison)
        )

        selection_report.to_csv(
            selection_path,
            index=False,
        )

    # --------------------------------------------------------
    # Save machine-readable summary
    # --------------------------------------------------------

    summary = {
        "dataset": str(
            DATASET_PATH.relative_to(ROOT_DIR)
        ),
        "record_count": int(len(y)),
        "feature_count": int(X.shape[1]),
        "measurement_method": (
            "One warm-up prediction call per candidate is excluded "
            "from elapsed time. The hierarchical measurement "
            "includes its inference pipeline, while standalone "
            "XGBoost measures model prediction after preprocessing. "
            "Throughput is therefore not directly comparable."
        ),
        "evaluation_limitations": [
            (
                "Independence of the evaluation dataset from "
                "training data has not been established."
            ),
            (
                "The candidate models have different architectures "
                "and prediction paths."
            ),
            (
                "The ranking is preliminary and does not "
                "automatically replace the production model."
            ),
        ],
        "selection_criteria": {
            "primary": "macro_f1 descending",
            "secondary": "accuracy descending",
            "runtime_used_for_ranking": False,
        },
        "results": summary_rows,
        "outputs": {
            "comparison": str(
                comparison_path.relative_to(ROOT_DIR)
            ),
            "predictions": str(
                predictions_path.relative_to(ROOT_DIR)
            ),
            "per_class_report": str(
                per_class_path.relative_to(ROOT_DIR)
            ),
            "selection_report": (
                str(selection_path.relative_to(ROOT_DIR))
                if not selection_report.empty
                else None
            ),
            "summary": (
                "results/benchmark/"
                "model_comparison_summary.json"
            ),
        },
    }

    summary_path = (
        RESULTS_DIR / "model_comparison_summary.json"
    )

    summary_path.write_text(
        json.dumps(
            summary,
            indent=2,
        ) + "\n",
        encoding="utf-8",
    )

    # --------------------------------------------------------
    # Print final results
    # --------------------------------------------------------

    print("\n=== MODEL COMPARISON ===")

    successful = comparison[
        comparison["status"] == "success"
    ]

    if not successful.empty:
        print(
            successful[
                [
                    "model",
                    "accuracy",
                    "macro_f1",
                    "elapsed_seconds",
                    "records_per_second",
                ]
            ].to_string(index=False)
        )

    if not selection_report.empty:
        print("\n=== PRELIMINARY MODEL RANKING ===")

        print(
            selection_report[
                [
                    "rank",
                    "model",
                    "macro_f1",
                    "accuracy",
                    "recommended_by_metrics",
                ]
            ].to_string(index=False)
        )

    print("\nSaved benchmark reports:")

    print(f"- {comparison_path.relative_to(ROOT_DIR)}")
    print(f"- {predictions_path.relative_to(ROOT_DIR)}")
    print(f"- {per_class_path.relative_to(ROOT_DIR)}")

    if not selection_report.empty:
        print(f"- {selection_path.relative_to(ROOT_DIR)}")
    else:
        print(
            "- Model-selection report not generated: "
            "no successful candidates."
        )

    print(f"- {summary_path.relative_to(ROOT_DIR)}")


if __name__ == "__main__":
    main()
