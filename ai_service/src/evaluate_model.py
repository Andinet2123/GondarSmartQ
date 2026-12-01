"""Model evaluation metrics, comparison tables, and diagnostic reporting."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, r2_score, root_mean_squared_error

from src.config import (
    DOCS_DIR,
    EDA_DIR,
    FEATURE_COLUMNS,
    METADATA_PATH,
    MODEL_PATH,
    PROCESSED_DATA_DIR,
    TARGET_COLUMN,
)


def compute_regression_metrics(
    y_true: pd.Series | np.ndarray,
    y_pred: np.ndarray,
) -> dict[str, float]:
    """Compute MAE, RMSE, and R2 score for regression predictions."""
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(root_mean_squared_error(y_true, y_pred))
    r2 = float(r2_score(y_true, y_pred))
    return {
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "r2": round(r2, 4),
    }


def evaluate_pipeline(
    model: Any,
    X_test: pd.DataFrame,
    y_test: pd.Series,
) -> tuple[dict[str, float], np.ndarray]:
    """Run inference on held-out test data and compute metrics."""
    raw_preds = model.predict(X_test)
    # Waiting-time estimates cannot be negative
    preds = np.clip(np.asarray(raw_preds, dtype=float), 0.0, None)
    metrics = compute_regression_metrics(y_test, preds)
    return metrics, preds


def compare_models(
    models: dict[str, Any],
    X_test: pd.DataFrame,
    y_test: pd.Series,
) -> tuple[pd.DataFrame, dict[str, np.ndarray]]:
    """Evaluate multiple models on the same test set and return a comparison table."""
    rows: list[dict[str, Any]] = []
    predictions: dict[str, np.ndarray] = {}

    for name, model in models.items():
        metrics, preds = evaluate_pipeline(model, X_test, y_test)
        predictions[name] = preds
        rows.append(
            {
                "model_name": name,
                "mae": metrics["mae"],
                "rmse": metrics["rmse"],
                "r2": metrics["r2"],
            }
        )

    comparison_df = pd.DataFrame(rows).sort_values("rmse", ascending=True).reset_index(drop=True)
    return comparison_df, predictions


def save_diagnostic_plot(
    y_test: pd.Series,
    y_pred: np.ndarray,
    model_name: str,
    output_path: Path = EDA_DIR / "07_predicted_vs_actual.png",
) -> Path:
    """Save predicted-vs-actual and residual distribution plots for the selected model."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    residuals = np.asarray(y_test, dtype=float) - np.asarray(y_pred, dtype=float)

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))

    axes[0].scatter(y_test, y_pred, alpha=0.4, s=22, color="#1f77b4")
    max_val = float(max(np.max(y_test), np.max(y_pred)))
    axes[0].plot([0, max_val], [0, max_val], "r--", linewidth=1.5, label="Ideal y = x")
    axes[0].set_title(f"Predicted vs. Actual Wait Time ({model_name})")
    axes[0].set_xlabel("Actual Wait Time (minutes)")
    axes[0].set_ylabel("Predicted Wait Time (minutes)")
    axes[0].legend()

    axes[1].hist(residuals, bins=30, color="#ff7f0e", edgecolor="white", alpha=0.85)
    axes[1].axvline(0.0, color="black", linestyle="--", linewidth=1.2)
    axes[1].set_title("Test-Set Residual Distribution (Actual - Predicted)")
    axes[1].set_xlabel("Residual (minutes)")
    axes[1].set_ylabel("Count")

    fig.tight_layout()
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return output_path


def write_evaluation_report(
    comparison_df: pd.DataFrame,
    selected_model_name: str,
    report_path: Path = DOCS_DIR / "model_evaluation.md",
) -> Path:
    """Write a human-readable Markdown model comparison report."""
    report_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Model Evaluation and Comparison Report",
        "",
        "> **Academic Notice:** These metrics were measured on a held-out split of the **synthetic** GondarSmartQ queue dataset. They demonstrate pipeline behavior on simulated data, not real-world clinical accuracy.",
        "",
        "## Evaluation Metrics Explained",
        "- **MAE (Mean Absolute Error):** Average absolute difference (in minutes) between predicted and actual waiting times. Lower is better.",
        "- **RMSE (Root Mean Squared Error):** Square root of average squared errors (in minutes). Penalizes large prediction errors more heavily than MAE. Lower is better.",
        "- **R² Score (Coefficient of Determination):** Proportion of variance in waiting time explained by the model (`1.0` is perfect; `0.0` matches predicting the training mean). Higher is better.",
        "",
        "## Held-Out Test Set Comparison",
        "",
        "| Model | MAE (min) | RMSE (min) | R² Score |",
        "|---|---|---|---|",
    ]
    for _, row in comparison_df.iterrows():
        lines.append(
            f"| `{row['model_name']}` | {row['mae']:.4f} | {row['rmse']:.4f} | {row['r2']:.4f} |"
        )

    lines.extend(
        [
            "",
            f"**Selected Model:** `{selected_model_name}` (lowest held-out test RMSE and MAE).",
        ]
    )

    report_path.write_text("\n".join(lines), encoding="utf-8")
    return report_path


def main() -> None:
    """Verify the saved model against the saved held-out test split."""
    test_path = PROCESSED_DATA_DIR / "test.csv"
    if not MODEL_PATH.exists() or not test_path.exists():
        raise FileNotFoundError(
            "Both trained model (models/waiting_time_model.joblib) and "
            "test split (data/processed/test.csv) must exist before running evaluation."
        )

    model = joblib.load(MODEL_PATH)
    test_df = pd.read_csv(test_path)
    X_test = test_df[FEATURE_COLUMNS]
    y_test = test_df[TARGET_COLUMN]

    metrics, _ = evaluate_pipeline(model, X_test, y_test)
    metadata = {}
    if METADATA_PATH.exists():
        metadata = json.loads(METADATA_PATH.read_text(encoding="utf-8"))

    print("Saved Model Verification on Held-Out Test Set:")
    print(f"  Model path: {MODEL_PATH}")
    print(f"  Selected model: {metadata.get('selected_model_name', 'unknown')}")
    print(f"  Model version: {metadata.get('model_version', 'unknown')}")
    print(f"  MAE:  {metrics['mae']:.4f} minutes")
    print(f"  RMSE: {metrics['rmse']:.4f} minutes")
    print(f"  R2:   {metrics['r2']:.4f}")


if __name__ == "__main__":
    main()
