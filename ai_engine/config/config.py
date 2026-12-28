from pathlib import Path

# --------------------------------------------------
# Project root
# --------------------------------------------------

ROOT_DIR = Path(__file__).resolve().parents[2]

# --------------------------------------------------
# Dataset paths
# --------------------------------------------------

DATASET_DIR = ROOT_DIR / "datasets"
RAW_DATASET = DATASET_DIR / "raw"
SAMPLE_DATASET = DATASET_DIR / "sample"

# --------------------------------------------------
# Saved model directory
# --------------------------------------------------

MODEL_DIR = ROOT_DIR / "ai_engine" / "saved_models" / "models"

# --------------------------------------------------
# Stage 1 - Family Classifier
# --------------------------------------------------

STAGE1_MODEL_PATH = MODEL_DIR / "final_stage1_family_classifier.pkl"

STAGE1_ENCODER_PATH = MODEL_DIR / "final_stage1_family_encoder.pkl"

STAGE1_FEATURES_PATH = MODEL_DIR / "final_stage1_feature_columns.pkl"


# --------------------------------------------------
# Stage 2 - DoS Specialist
# --------------------------------------------------

DOS_MODEL_PATH = MODEL_DIR / "final_stage2_dos_specialist.pkl"

DOS_ENCODER_PATH = MODEL_DIR / "final_stage2_dos_encoder.pkl"

DOS_FEATURES_PATH = MODEL_DIR / "final_stage2_dos_feature_columns.pkl"


# --------------------------------------------------
# Stage 2 - DDoS Specialist
# --------------------------------------------------

DDOS_MODEL_PATH = MODEL_DIR / "final_stage2_ddos_specialist.pkl"

DDOS_ENCODER_PATH = MODEL_DIR / "final_stage2_ddos_encoder.pkl"

DDOS_FEATURES_PATH = MODEL_DIR / "final_stage2_ddos_feature_columns.pkl"


# --------------------------------------------------
# Stage 2 - Brute Force Specialist
# --------------------------------------------------

BRUTEFORCE_MODEL_PATH = MODEL_DIR / "final_stage2_bruteforce_specialist.pkl"

BRUTEFORCE_ENCODER_PATH = MODEL_DIR / "final_stage2_bruteforce_encoder.pkl"

BRUTEFORCE_FEATURES_PATH = MODEL_DIR / "final_stage2_bruteforce_feature_columns.pkl"


# --------------------------------------------------
# Logs
# --------------------------------------------------

LOG_DIR = ROOT_DIR / "logs"
LOG_FILE = LOG_DIR / "prediction.log"