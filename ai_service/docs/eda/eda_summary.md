# Exploratory Data Analysis Summary (Synthetic Dataset)

> **Academic Notice:** All findings below describe **simulated synthetic queue records** generated for initial system development. They do not represent real hospital measurements or clinical performance in Gondar health facilities.

## 1. Dataset Overview
- **Source file:** `synthetic_clinic_queue_data.csv`
- **Dimensions:** 2500 rows x 8 columns
- **Duplicate rows:** 0
- **Negative wait times:** 0
- **Records at upper simulation cap (240 min):** 119 (4.8%)

## 2. Feature Data Types & Missing Values
| Column | Dtype | Missing Count |
|---|---|---|
| `queue_ahead` | `float64` | 0 |
| `active_providers` | `float64` | 0 |
| `average_consultation_minutes` | `float64` | 22 |
| `hour_of_day` | `float64` | 0 |
| `day_of_week` | `float64` | 0 |
| `new_arrivals_last_30min` | `float64` | 16 |
| `service_type` | `str` | 17 |
| `actual_wait_minutes` | `float64` | 0 |

## 3. Numerical Statistical Summary

| index | queue_ahead | active_providers | average_consultation_minutes | hour_of_day | day_of_week | new_arrivals_last_30min | actual_wait_minutes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| count | 2500.0 | 2500.0 | 2478.0 | 2500.0 | 2500.0 | 2484.0 | 2500.0 |
| mean | 11.4 | 3.01 | 15.74 | 11.12 | 2.31 | 6.75 | 83.15 |
| std | 5.33 | 1.49 | 4.06 | 2.97 | 1.8 | 3.69 | 61.69 |
| min | 0.0 | 1.0 | 6.0 | 7.0 | 0.0 | 0.0 | 1.0 |
| 25% | 7.0 | 2.0 | 12.9 | 9.0 | 1.0 | 4.0 | 36.8 |
| 50% | 11.0 | 3.0 | 15.4 | 10.0 | 2.0 | 6.0 | 64.85 |
| 75% | 15.0 | 4.0 | 18.1 | 13.0 | 4.0 | 9.0 | 111.55 |
| max | 31.0 | 6.0 | 31.1 | 20.0 | 6.0 | 21.0 | 240.0 |

## 4. Waiting Time by Service Type (Simulated)

| service_type | count | mean | median | std | min | max |
| --- | --- | --- | --- | --- | --- | --- |
| EMERGENCY | 255 | 27.32 | 20.9 | 20.31 | 1.0 | 125.4 |
| GENERAL | 1131 | 68.86 | 54.6 | 47.41 | 8.8 | 240.0 |
| MATERNITY | 500 | 121.02 | 103.8 | 69.53 | 12.3 | 240.0 |
| PEDIATRIC | 597 | 102.16 | 84.6 | 63.75 | 4.5 | 240.0 |
| nan | 17 | 89.79 | 72.5 | 66.87 | 7.3 | 240.0 |

## 5. Waiting Time by Active Providers (Simulated)

| active_providers | count | mean | median |
| --- | --- | --- | --- |
| 1.0 | 457.0 | 145.18 | 154.0 |
| 2.0 | 572.0 | 100.39 | 97.1 |
| 3.0 | 582.0 | 67.72 | 62.55 |
| 4.0 | 453.0 | 57.07 | 52.9 |
| 5.0 | 252.0 | 45.48 | 41.05 |
| 6.0 | 184.0 | 40.11 | 37.5 |

## 6. Pearson Correlation with `actual_wait_minutes`

| Feature | Correlation |
|---|---|
| `active_providers` | -0.529 |
| `queue_ahead` | 0.435 |
| `average_consultation_minutes` | 0.393 |
| `new_arrivals_last_30min` | 0.322 |
| `hour_of_day` | -0.127 |
| `day_of_week` | -0.048 |

## 7. Key Simulated Patterns Observed
- **Queue Length (`queue_ahead`):** Shows the strongest positive linear correlation with simulated waiting time, as each additional patient ahead adds consultation work.
- **Active Providers (`active_providers`):** Shows a negative correlation with waiting time because more concurrent clinicians divide the queue workload.
- **Service Type (`service_type`):** `EMERGENCY` records have substantially shorter simulated waiting times due to priority triage, whereas `MATERNITY` and `GENERAL` exhibit longer queues and higher medians.
- **Hour of Day (`hour_of_day`):** Morning hours (8:00-11:00) display higher mean and median waiting times in the simulation due to peak arrival volume.
- **Data Quality:** A small number of feature values are intentionally missing (`NaN`) in the raw file so the preprocessing pipeline's imputation logic is verified.

## 8. Generated Visualizations
- `01_wait_time_distribution.png`
- `02_queue_vs_wait_time.png`
- `03_providers_vs_wait_time.png`
- `04_service_type_vs_wait_time.png`
- `05_hour_of_day_vs_wait_time.png`
- `06_correlation_heatmap.png`