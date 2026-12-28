import pandas as pd


def build_summary(results: pd.DataFrame) -> dict:

    total_records = len(results)

    benign_records = int(
        (results["Predicted_Attack"] == "Benign").sum()
    )

    threats_detected = total_records - benign_records

    review_required = int(
        results["Review_Required"].sum()
    )

    risk_distribution = {
        str(key): int(value)
        for key, value in (
            results["Risk_Level"]
            .value_counts()
            .to_dict()
            .items()
        )
    }

    attack_distribution = {
        str(key): int(value)
        for key, value in (
            results["Predicted_Attack"]
            .value_counts()
            .to_dict()
            .items()
        )
    }

    return {
        "total_records_analyzed": total_records,
        "threats_detected": threats_detected,
        "benign_records": benign_records,
        "review_required": review_required,
        "risk_distribution": risk_distribution,
        "attack_distribution": attack_distribution
    }
