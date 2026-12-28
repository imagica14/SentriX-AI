import joblib
import numpy as np
import pandas as pd

from ai_engine.config.config import STAGE1_FEATURES_PATH


# --------------------------------------------------
# Load expected Stage 1 features
# --------------------------------------------------

EXPECTED_FEATURES = joblib.load(STAGE1_FEATURES_PATH)


# --------------------------------------------------
# Preprocess dataframe
# --------------------------------------------------

def preprocess_dataframe(df):

    df = df.copy()

    # Remove extra spaces from column names
    df.columns = df.columns.str.strip()

    # Remove Timestamp if present
    if "Timestamp" in df.columns:
        df = df.drop(columns=["Timestamp"])

    # Convert everything to numeric
    df = df.apply(pd.to_numeric, errors="coerce")

    # Replace infinity
    df = df.replace([np.inf, -np.inf], np.nan)

    # Fill missing values
    df = df.fillna(df.median())

    # Any remaining NaN values become zero
    df = df.fillna(0)

    # Add missing features
    for col in EXPECTED_FEATURES:
        if col not in df.columns:
            df[col] = 0

    # Keep exact feature order
    df = df[EXPECTED_FEATURES]

    return df


# --------------------------------------------------
# Load and preprocess CSV
# --------------------------------------------------

def preprocess_csv(csv_path):

    df = pd.read_csv(csv_path, low_memory=False)

    return preprocess_dataframe(df)