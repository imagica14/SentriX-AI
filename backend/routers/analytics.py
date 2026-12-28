from fastapi import APIRouter

from backend.services.analytics_service import build_summary


router = APIRouter(
    prefix="/analytics",
    tags=["Security Analytics"]
)


latest_results = None


def update_latest_results(results):
    global latest_results
    latest_results = results.copy()


@router.get("/summary")
def analytics_summary():

    if latest_results is None:

        return {
            "message":
                "No analysis has been performed yet."
        }

    return build_summary(latest_results)


@router.get("/threats")
def detected_threats():

    if latest_results is None:

        return {
            "message":
                "No analysis has been performed yet."
        }

    threats = latest_results[
        latest_results["Predicted_Attack"]
        != "Benign"
    ]

    return threats.to_dict(
        orient="records"
    )


@router.get("/review-queue")
def review_queue():

    if latest_results is None:

        return {
            "message":
                "No analysis has been performed yet."
        }

    review_records = latest_results[
        latest_results["Review_Required"]
        == True
    ]

    return review_records.to_dict(
        orient="records"
    )
