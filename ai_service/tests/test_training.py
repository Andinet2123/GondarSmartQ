"""Tests for model training, evaluation comparison, and model loading."""

from __future__ import annotations

import json

import joblib
import pandas as pd

from src.config import FEATURE_COLUMNS, METADATA_PATH, MODEL_PATH
from src.generate_dataset import save_raw_dataset
from src.train_model import train_and_select_model


def test_train_and_serialize_pipeline_in_temp_dir(tmp_path) -> None:
    raw_path = tmp_path / "raw.csv"
    processed_dir = tmp_path / "processed"
    model_path = tmp_path / "models" / "waiting_time_model.joblib"
    metadata_path = tmp_path / "models" / "model_metadata.json"

    save_raw_dataset(output_path=raw_path, num_records=500, seed=42)

    result = train_and_select_model(
        raw_path=raw_path,
        processed_dir=processed_dir,
        model_path=model_path,
        metadata_path=metadata_path,
        save_artifacts=False,
    )

    # Persist model and metadata manually into tmp_path to avoid overwriting project docs
    model_path.parent.mkdir(parents=True, exist_ok=True)
    from src.train_model import build_candidate_pipelines
    from src.config import TARGET_COLUMN

    train_df = pd.read_csv(processed_dir / "train.csv")
    selected_name = result["selected_model_name"]
    pipeline = build_candidate_pipelines(random_state=42)[selected_name]
    pipeline.fit(train_df[FEATURE_COLUMNS], train_df[TARGET_COLUMN])
    joblib.dump(pipeline, model_path)
    metadata_path.write_text(json.dumps(result["metadata"]), encoding="utf-8")

    assert result["outperforms_baseline"] is True
    assert model_path.exists()
    assert metadata_path.exists()

    loaded_model = joblib.load(model_path)
    sample = pd.DataFrame(
        [
            {
                "queue_ahead": 8,
                "active_providers": 3,
                "average_consultation_minutes": 15.0,
                "hour_of_day": 10,
                "day_of_week": 2,
                "new_arrivals_last_30min": 5,
                "service_type": "GENERAL",
            }
        ]
    )[FEATURE_COLUMNS]
    pred = loaded_model.predict(sample)
    assert len(pred) == 1
    assert float(pred[0]) >= 0.0


def test_project_model_artifact_loads_and_predicts() -> None:
    assert MODEL_PATH.exists(), "Expected trained model artifact to exist."
    assert METADATA_PATH.exists(), "Expected model metadata JSON to exist."

    model = joblib.load(MODEL_PATH)
    metadata = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
    assert metadata["outperforms_baseline"] is True
    assert metadata["model_version"] == "1.0.0"

    sample = pd.DataFrame(
        [
            {
                "queue_ahead": 8,
                "active_providers": 3,
                "average_consultation_minutes": 15.0,
                "hour_of_day": 10,
                "day_of_week": 2,
                "new_arrivals_last_30min": 5,
                "service_type": "GENERAL",
            }
        ]
    )[FEATURE_COLUMNS]
    pred = float(model.predict(sample)[0])
    assert pred >= 0.0
