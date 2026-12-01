"""Tests for data validation, cleaning, splitting, and preprocessing."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.config import FEATURE_COLUMNS, REQUIRED_COLUMNS
from src.generate_dataset import generate_synthetic_dataset
from src.preprocessing import (
    build_preprocessor,
    clean_dataset,
    split_train_test,
    validate_columns,
)


def test_validate_columns_raises_on_missing() -> None:
    df = pd.DataFrame({"queue_ahead": [1, 2]})
    with pytest.raises(ValueError, match="Missing required columns"):
        validate_columns(df, require_target=True)


def test_clean_dataset_filters_invalid_and_duplicate_rows() -> None:
    valid_row = {
        "queue_ahead": 5,
        "active_providers": 2,
        "average_consultation_minutes": 15.0,
        "hour_of_day": 10,
        "day_of_week": 1,
        "new_arrivals_last_30min": 4,
        "service_type": "general",
        "actual_wait_minutes": 38.0,
    }
    duplicate_row = dict(valid_row)
    missing_feature_row = {**valid_row, "queue_ahead": 7, "average_consultation_minutes": np.nan}
    negative_wait_row = {**valid_row, "actual_wait_minutes": -5.0}
    zero_provider_row = {**valid_row, "active_providers": 0}
    bad_service_row = {**valid_row, "service_type": "UNKNOWN_CLINIC"}
    bad_hour_row = {**valid_row, "hour_of_day": 25}

    raw = pd.DataFrame(
        [
            valid_row,
            duplicate_row,
            missing_feature_row,
            negative_wait_row,
            zero_provider_row,
            bad_service_row,
            bad_hour_row,
        ]
    )[REQUIRED_COLUMNS]

    cleaned = clean_dataset(raw)
    assert len(cleaned) == 2
    assert set(cleaned["service_type"]) == {"GENERAL"}
    assert cleaned["average_consultation_minutes"].isna().sum() == 1


def test_split_and_preprocessor_no_nans_after_fit_transform() -> None:
    df = clean_dataset(generate_synthetic_dataset(num_records=300, seed=42))
    X_train, X_test, y_train, y_test = split_train_test(df, test_size=0.2, random_state=42)

    assert len(X_train) == 240
    assert len(X_test) == 60
    assert len(y_train) == 240
    assert len(y_test) == 60

    preprocessor = build_preprocessor()
    X_train_t = preprocessor.fit_transform(X_train)
    X_test_t = preprocessor.transform(X_test)

    assert not np.isnan(X_train_t).any()
    assert not np.isnan(X_test_t).any()
    # 6 numeric features + 4 one-hot encoded service types
    assert X_train_t.shape == (240, 10)
    assert X_test_t.shape == (60, 10)
    assert list(X_train.columns) == FEATURE_COLUMNS
