import pandas as pd

from ai_engine.inference.predict import (
    sentrix_predict
)


def run_prediction(
    dataframe: pd.DataFrame,
    include_explanations=False,
    include_probabilities=False
):

    results = sentrix_predict(
        dataframe,
        include_explanations=include_explanations,
        include_probabilities=include_probabilities
    )

    return results
