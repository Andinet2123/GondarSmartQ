"""Tests for synthetic clinic queue dataset generation."""

from __future__ import annotations

import pandas as pd

from src.config import REQUIRED_COLUMNS, SERVICE_TYPES
from src.generate_dataset import generate_synthetic_dataset, save_raw_dataset


def test_generate_dataset_shape_and_columns() -> None:
    df = generate_synthetic_dataset(num_records=2100, seed=42)
    assert len(df) == 2100
    assert list(df.columns) == REQUIRED_COLUMNS


def test_generate_dataset_no_negative_waits_and_valid_services() -> None:
    df = generate_synthetic_dataset(num_records=2000, seed=42)
    assert (df["actual_wait_minutes"] >= 0).all()
    assert df["actual_wait_minutes"].isna().sum() == 0

    non_null_services = set(df["service_type"].dropna().unique())
    assert non_null_services.issubset(set(SERVICE_TYPES))


def test_generate_dataset_reproducibility_and_no_pii() -> None:
    df1 = generate_synthetic_dataset(num_records=500, seed=123)
    df2 = generate_synthetic_dataset(num_records=500, seed=123)
    pd.testing.assert_frame_equal(df1, df2)

    forbidden_pii = {"name", "patient_name", "phone", "address", "mrn", "id"}
    assert forbidden_pii.isdisjoint(set(df1.columns))


def test_save_raw_dataset(tmp_path) -> None:
    out_file = tmp_path / "raw" / "test_queue.csv"
    saved = save_raw_dataset(output_path=out_file, num_records=200, seed=42)
    assert saved.exists()
    loaded = pd.read_csv(saved)
    assert len(loaded) == 200
