"""Model training, comparison, and serialization for GondarSmartQ Phase 1."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import GradientBoostingRegressor, HistGradientBoostingRegressor
from sklearn.pipeline import Pipeline

from src.config import (
    CATEGORICAL_FEATURES,
    DATA_SOURCE_LABEL,
    FEATURE_COLUMNS,
    METADATA_PATH,
    MODEL_PATH,
    MODEL_VERSION,
    NUMERIC_FEATURES,
    PROCESSED_DATA_DIR,
    RANDOM_SEED,
    RAW_DATA_PATH,
    SERVICE_TYPES,
    TARGET_COLUMN,
)
from src.evaluate_model import (
    compare_models,
    save_diagnostic_plot,
    write_evaluation_report,
)
from src.generate_dataset import save_raw_dataset
from src.preprocessing import build_preprocessor, prepare_processed_data


def build_candidate_pipelines(random_state: int = RANDOM_SEED) -> dict[str, Pipeline]:
    """Construct baseline and gradient-boosting scikit-learn pipelines."""
    return {
        "dummy_mean_baseline": Pipeline(
            steps=[
                ("preprocessor", build_preprocessor()),
                ("regressor", DummyRegressor(strategy="mean")),
            ]
        ),
        "gradient_boosting": Pipeline(
            steps=[
                ("preprocessor", build_preprocessor()),
                (
                    "regressor",
                    GradientBoostingRegressor(
                        n_estimators=200,
                        learning_rate=0.06,
                        max_depth=4,
                        min_samples_leaf=15,
                        random_state=random_state,
                    ),
                ),
            ]
        ),
        "hist_gradient_boosting": Pipeline(
            steps=[
                ("preprocessor", build_preprocessor()),
                (
                    "regressor",
                    HistGradientBoostingRegressor(
                        max_iter=250,
                        learning_rate=0.06,
                        max_leaf_nodes=31,
                        min_samples_leaf=20,
                        l2_regularization=0.1,
                        random_state=random_state,
                    ),
                ),
            ]
        ),
    }


def train_and_select_model(
    raw_path: Path = RAW_DATA_PATH,
    processed_dir: Path = PROCESSED_DATA_DIR,
    model_path: Path = MODEL_PATH,
    metadata_path: Path = METADATA_PATH,
    model_version: str = MODEL_VERSION,
    random_state: int = RANDOM_SEED,
    test_size: float = 0.2,
    save_artifacts: bool = True,
) -> dict[str, Any]:
    """Train candidate models, compare on held-out test data, and save best pipeline."""
    if not raw_path.exists():
        save_raw_dataset(output_path=raw_path, seed=random_state)

    train_path = processed_dir / "train.csv"
    test_path = processed_dir / "test.csv"
    if not train_path.exists() or not test_path.exists():
        prepare_processed_data(
            raw_path=raw_path,
            processed_path=processed_dir / "cleaned_clinic_queue_data.csv",
            processed_dir=processed_dir,
            test_size=test_size,
            random_state=random_state,
        )

    train_df = pd.read_csv(train_path)
    test_df = pd.read_csv(test_path)

    X_train = train_df[FEATURE_COLUMNS]
    y_train = train_df[TARGET_COLUMN]
    X_test = test_df[FEATURE_COLUMNS]
    y_test = test_df[TARGET_COLUMN]

    pipelines = build_candidate_pipelines(random_state=random_state)
    for pipeline in pipelines.values():
        pipeline.fit(X_train, y_train)

    comparison_df, predictions = compare_models(pipelines, X_test, y_test)
    best_row = comparison_df.iloc[0]
    selected_name = str(best_row["model_name"])
    selected_pipeline = pipelines[selected_name]

    baseline_row = comparison_df.loc[
        comparison_df["model_name"] == "dummy_mean_baseline"
    ].iloc[0]
    outperforms_baseline = bool(float(best_row["rmse"]) < float(baseline_row["rmse"]))

    evaluation_dict = {
        row["model_name"]: {
            "mae": float(row["mae"]),
            "rmse": float(row["rmse"]),
            "r2": float(row["r2"]),
        }
        for _, row in comparison_df.iterrows()
    }

    regressor = selected_pipeline.named_steps["regressor"]
    metadata = {
        "model_version": model_version,
        "selected_model_name": selected_name,
        "selected_estimator_class": regressor.__class__.__name__,
        "outperforms_baseline": outperforms_baseline,
        "data_source": DATA_SOURCE_LABEL,
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "feature_names": FEATURE_COLUMNS,
        "numeric_features": NUMERIC_FEATURES,
        "categorical_features": CATEGORICAL_FEATURES,
        "target_column": TARGET_COLUMN,
        "service_types": list(SERVICE_TYPES),
        "training_configuration": {
            "random_seed": random_state,
            "test_size": test_size,
            "train_rows": int(len(train_df)),
            "test_rows": int(len(test_df)),
            "regressor_params": regressor.get_params(),
        },
        "evaluation_metrics": evaluation_dict,
    }

    if save_artifacts:
        model_path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump(selected_pipeline, model_path)
        metadata_path.parent.mkdir(parents=True, exist_ok=True)
        metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
        save_diagnostic_plot(y_test, predictions[selected_name], selected_name)
        write_evaluation_report(comparison_df, selected_name)

    return {
        "comparison": comparison_df,
        "selected_model_name": selected_name,
        "outperforms_baseline": outperforms_baseline,
        "model_path": str(model_path),
        "metadata_path": str(metadata_path),
        "metadata": metadata,
    }


def main() -> None:
    result = train_and_select_model()
    print("Model Comparison Table (Held-Out Test Set):")
    print(result["comparison"].to_string(index=False))
    print(f"\nSelected model: {result['selected_model_name']}")
    print(f"Outperforms baseline: {result['outperforms_baseline']}")
    print(f"Saved model: {result['model_path']}")
    print(f"Saved metadata: {result['metadata_path']}")


if __name__ == "__main__":
    main()
