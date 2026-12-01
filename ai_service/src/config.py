"""Central configuration and constants for GondarSmartQ AI waiting-time service."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATA_DIR = PROJECT_ROOT / "data"
RAW_DATA_DIR = DATA_DIR / "raw"
PROCESSED_DATA_DIR = DATA_DIR / "processed"

RAW_DATA_PATH = RAW_DATA_DIR / "synthetic_clinic_queue_data.csv"
PROCESSED_DATA_PATH = PROCESSED_DATA_DIR / "cleaned_clinic_queue_data.csv"

DOCS_DIR = PROJECT_ROOT / "docs"
EDA_DIR = DOCS_DIR / "eda"

MODELS_DIR = PROJECT_ROOT / "models"
MODEL_PATH = MODELS_DIR / "waiting_time_model.joblib"
METADATA_PATH = MODELS_DIR / "model_metadata.json"

RANDOM_SEED = 42
DEFAULT_NUM_RECORDS = 2500
MODEL_VERSION = "1.0.0"
DATA_SOURCE_LABEL = "synthetic_development_model"
PREDICTION_DISCLAIMER = (
    "This is an experimental estimate and not a guaranteed waiting time."
)

SERVICE_TYPES = ("GENERAL", "PEDIATRIC", "MATERNITY", "EMERGENCY")

NUMERIC_FEATURES = [
    "queue_ahead",
    "active_providers",
    "average_consultation_minutes",
    "hour_of_day",
    "day_of_week",
    "new_arrivals_last_30min",
]

CATEGORICAL_FEATURES = ["service_type"]

FEATURE_COLUMNS = NUMERIC_FEATURES + CATEGORICAL_FEATURES
TARGET_COLUMN = "actual_wait_minutes"
REQUIRED_COLUMNS = FEATURE_COLUMNS + [TARGET_COLUMN]
