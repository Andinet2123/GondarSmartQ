# Model Evaluation and Comparison Report

> **Academic Notice:** These metrics were measured on a held-out split of the **synthetic** GondarSmartQ queue dataset. They demonstrate pipeline behavior on simulated data, not real-world clinical accuracy.

## Evaluation Metrics Explained
- **MAE (Mean Absolute Error):** Average absolute difference (in minutes) between predicted and actual waiting times. Lower is better.
- **RMSE (Root Mean Squared Error):** Square root of average squared errors (in minutes). Penalizes large prediction errors more heavily than MAE. Lower is better.
- **R² Score (Coefficient of Determination):** Proportion of variance in waiting time explained by the model (`1.0` is perfect; `0.0` matches predicting the training mean). Higher is better.

## Held-Out Test Set Comparison

| Model | MAE (min) | RMSE (min) | R² Score |
|---|---|---|---|
| `gradient_boosting` | 10.7167 | 14.8993 | 0.9465 |
| `hist_gradient_boosting` | 10.8623 | 15.2130 | 0.9442 |
| `dummy_mean_baseline` | 50.2493 | 64.6596 | -0.0082 |

**Selected Model:** `gradient_boosting` (lowest held-out test RMSE and MAE).