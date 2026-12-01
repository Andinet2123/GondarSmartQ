"""Reusable data validation, cleaning, splitting, and preprocessing pipeline.

All feature transformations (imputation, scaling, one-hot encoding) are placed
inside a scikit-learn ColumnTransformer so they are fit strictly on training
data, preventing data leakage into evaluation sets or inference.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.config import (
    CATEGORICAL_FEATURES,
    FEATURE_COLUMNS,
    NUMERIC_FEATURES,
    PROCESSED_DATA_DIR,
    PROCESSED_DATA_PATH,
    RANDOM_SEED,
    RAW_DATA_PATH,
    REQUIRED_COLUMNS,
    SERVICE_TYPES,
    TARGET_COLUMN,
)


def validate_columns(df: pd.DataFrame, require_target: bool = True) -> None:
    """Verify that all expected feature (and optionally target) columns exist."""
    expected = REQUIRED_COLUMNS if require_target else FEATURE_COLUMNS
    missing = [col for col in expected if col not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")


def clean_dataset(df: pd.DataFrame) -> pd.DataFrame:
    """Validate schema and filter out invalid or duplicate queue records.

    Missing feature values (NaN) are preserved here so they are imputed inside
    the training-fit scikit-learn pipeline without leaking dataset-wide stats.
    Records with missing or negative target values, impossible feature bounds,
    or unrecognized non-null service types are removed.
    """
    validate_columns(df, require_target=True)
    cleaned = df[REQUIRED_COLUMNS].copy()

    # Coerce numeric columns cleanly before range checks
    for col in NUMERIC_FEATURES + [TARGET_COLUMN]:
        cleaned[col] = pd.to_numeric(cleaned[col], errors="coerce")

    # Normalize non-null service_type strings
    non_null_svc = cleaned["service_type"].notna()
    cleaned.loc[non_null_svc, "service_type"] = (
        cleaned.loc[non_null_svc, "service_type"].astype(str).str.strip().str.upper()
    )

    # Drop exact duplicates
    cleaned = cleaned.drop_duplicates()

    # Target must be present and non-negative
    valid_mask = cleaned[TARGET_COLUMN].notna() & (cleaned[TARGET_COLUMN] >= 0)

    # Domain validity checks (allow NaN in features to be handled by SimpleImputer)
    valid_mask &= cleaned["queue_ahead"].isna() | (cleaned["queue_ahead"] >= 0)
    valid_mask &= cleaned["active_providers"].isna() | (cleaned["active_providers"] >= 1)
    valid_mask &= cleaned["average_consultation_minutes"].isna() | (
        cleaned["average_consultation_minutes"] > 0
    )
    valid_mask &= cleaned["hour_of_day"].isna() | (
        (cleaned["hour_of_day"] >= 0) & (cleaned["hour_of_day"] <= 23)
    )
    valid_mask &= cleaned["day_of_week"].isna() | (
        (cleaned["day_of_week"] >= 0) & (cleaned["day_of_week"] <= 6)
    )
    valid_mask &= cleaned["new_arrivals_last_30min"].isna() | (
        cleaned["new_arrivals_last_30min"] >= 0
    )
    valid_mask &= cleaned["service_type"].isna() | cleaned["service_type"].isin(
        SERVICE_TYPES
    )

    return cleaned.loc[valid_mask].reset_index(drop=True)


def split_features_and_target(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """Separate feature matrix X and target vector y."""
    validate_columns(df, require_target=True)
    X = df[FEATURE_COLUMNS].copy()
    y = df[TARGET_COLUMN].copy()
    return X, y


def split_train_test(
    df: pd.DataFrame,
    test_size: float = 0.2,
    random_state: int = RANDOM_SEED,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series]:
    """Split cleaned dataset reproducibly into train and test subsets.

    Stratifies by service_type (filling temporary NaN label for stratification
    only) so all clinic service categories maintain balanced proportions.
    """
    X, y = split_features_and_target(df)
    stratify_labels = X["service_type"].fillna("MISSING")
    return train_test_split(
        X,
        y,
        test_size=test_size,
        random_state=random_state,
        stratify=stratify_labels,
    )


def build_preprocessor() -> ColumnTransformer:
    """Create the scikit-learn ColumnTransformer for queue features."""
    numeric_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )

    categorical_transformer = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            (
                "encoder",
                OneHotEncoder(
                    categories=[list(SERVICE_TYPES)],
                    handle_unknown="ignore",
                    sparse_output=False,
                ),
            ),
        ]
    )

    return ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, NUMERIC_FEATURES),
            ("cat", categorical_transformer, CATEGORICAL_FEATURES),
        ],
        remainder="drop",
    )


def prepare_processed_data(
    raw_path: Path = RAW_DATA_PATH,
    processed_path: Path = PROCESSED_DATA_PATH,
    processed_dir: Path = PROCESSED_DATA_DIR,
    test_size: float = 0.2,
    random_state: int = RANDOM_SEED,
) -> dict[str, object]:
    """Load raw CSV, clean invalid records, split train/test, and save under data/processed/."""
    raw_df = pd.read_csv(raw_path)
    cleaned_df = clean_dataset(raw_df)

    processed_dir.mkdir(parents=True, exist_ok=True)
    cleaned_df.to_csv(processed_path, index=False)

    X_train, X_test, y_train, y_test = split_train_test(
        cleaned_df, test_size=test_size, random_state=random_state
    )

    train_df = X_train.copy()
    train_df[TARGET_COLUMN] = y_train
    test_df = X_test.copy()
    test_df[TARGET_COLUMN] = y_test

    train_path = processed_dir / "train.csv"
    test_path = processed_dir / "test.csv"
    train_df.to_csv(train_path, index=False)
    test_df.to_csv(test_path, index=False)

    return {
        "raw_rows": len(raw_df),
        "cleaned_rows": len(cleaned_df),
        "dropped_rows": len(raw_df) - len(cleaned_df),
        "train_rows": len(train_df),
        "test_rows": len(test_df),
        "processed_path": str(processed_path),
        "train_path": str(train_path),
        "test_path": str(test_path),
    }


def main() -> None:
    summary = prepare_processed_data()
    print("Preprocessing preparation completed:")
    for key, val in summary.items():
        print(f"  {key}: {val}")


if __name__ == "__main__":
    main()
