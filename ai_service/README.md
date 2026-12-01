# GondarSmartQ — AI Waiting-Time Prediction Service (Phase 1)

**Project Title:** AI-Based Clinic Queue and Appointment System with Waiting-Time Prediction and SMS Fallback for Gondar Health Facilities (GondarSmartQ)  
**Academic Context:** University of Gondar — Final-Year Undergraduate Information Technology Project  
**Current Scope:** Phase 1 — AI Waiting-Time Prediction Service

> **Academic & Clinical Disclaimer:**  
> This Phase 1 service is trained exclusively on **synthetic (simulated) clinic queue data** created for initial software and ML pipeline development. It does **not** use real hospital records, does **not** demonstrate real-world clinical accuracy, and does **not** perform medical diagnosis, triage decisions, or treatment recommendations. All predictions are experimental waiting-time estimates, not guarantees.

---

## 1. Project Introduction

Public health facilities in Gondar, Ethiopia often experience high outpatient demand with manual queue coordination. **GondarSmartQ** is designed as a multi-component digital queue and appointment platform that improves visibility into clinic waiting times for both patients and staff, including patients with limited internet access via SMS fallback.

This repository (`ai_service/`) implements **Phase 1**: the standalone machine-learning training pipeline and FastAPI prediction microservice responsible for estimating outpatient waiting times in minutes.

## 2. Problem Statement

Key challenges motivating GondarSmartQ in public outpatient clinics include:

- Long and unpredictable patient waiting times.
- Paper-based queue tracking and manual ticket handling.
- Waiting-room overcrowding when patients arrive without knowing queue progress.
- Difficulty estimating when a patient will be called for consultation.
- Missed appointments and uneven patient flow across clinic hours.
- Limited smartphone/internet connectivity for some patients (addressed in later phases via SMS fallback).

## 3. Project Objectives (Phase 1)

1. Build a reproducible **synthetic queue dataset** generator (no patient-identifying data) for initial engineering and testing.
2. Perform **exploratory data analysis (EDA)** to verify simulated queue dynamics and data quality.
3. Implement a **leakage-free scikit-learn preprocessing pipeline** handling numeric scaling, categorical encoding, and missing values.
4. Train and compare a **baseline regressor** (`DummyRegressor`) against **gradient-boosting models** (`GradientBoostingRegressor` and `HistGradientBoostingRegressor`) using MAE, RMSE, and R² on a held-out test split.
5. Serialize the selected pipeline and full model metadata cleanly with Joblib.
6. Expose the model through a validated **FastAPI** REST service (`GET /health` and `POST /predict`).
7. Verify correctness and failure handling using automated **Pytest** tests.

## 4. AI Architecture & Future System Integration

See [`docs/architecture.md`](docs/architecture.md) for full Mermaid diagrams.

### How Phase 1 Connects to Future GondarSmartQ Components

1. **Staff Web Dashboard (Future Phase):** Clinic reception and nurses update active provider counts, service rooms, and consultation statuses.
2. **Main Backend API & Database (Future Phase):** Maintains live queue state and appointment records. When a patient joins a queue or requests a status update, the backend assembles the current 7-feature queue snapshot and calls `POST /predict` on this AI microservice over HTTP/JSON.
3. **Android Patient Application (Future Phase):** Displays the patient's queue position and the experimental waiting-time estimate returned by the backend.
4. **SMS Fallback Gateway (Future Phase):** Sends queue ticket numbers and estimated waiting times via SMS to patients without reliable internet access.

## 5. Technology Stack

- **Language:** Python 3.13.17
- **Data & Scientific Computing:** NumPy, Pandas, SciPy
- **Machine Learning:** scikit-learn (`Pipeline`, `ColumnTransformer`, `SimpleImputer`, `StandardScaler`, `OneHotEncoder`, `DummyRegressor`, `GradientBoostingRegressor`, `HistGradientBoostingRegressor`), Joblib
- **Visualization / EDA:** Matplotlib, Seaborn
- **API & Validation:** FastAPI, Uvicorn, Pydantic v2
- **Testing:** Pytest, HTTPX (`TestClient`)

## 6. Project Structure

```text
ai_service/
├── api/
│   ├── __init__.py
│   └── main.py                  # FastAPI app (/health, /predict)
├── data/
│   ├── raw/
│   │   └── synthetic_clinic_queue_data.csv
│   └── processed/
│       ├── cleaned_clinic_queue_data.csv
│       ├── train.csv
│       └── test.csv
├── docs/
│   ├── architecture.md          # System & ML pipeline diagrams
│   ├── model_evaluation.md      # Held-out test metrics comparison
│   └── eda/                     # EDA summary and PNG visualizations
├── models/
│   ├── waiting_time_model.joblib
│   └── model_metadata.json
├── notebooks/
├── src/
│   ├── __init__.py
│   ├── config.py                # Shared paths, constants, feature definitions
│   ├── generate_dataset.py      # Reproducible synthetic queue generator
│   ├── eda.py                   # Exploratory analysis & chart generation
│   ├── preprocessing.py         # Validation, cleaning, splitting, ColumnTransformer
│   ├── train_model.py           # Model training, comparison, serialization
│   └── evaluate_model.py        # Metrics computation and verification
├── tests/
│   ├── __init__.py
│   ├── test_api.py
│   ├── test_dataset.py
│   ├── test_preprocessing.py
│   └── test_training.py
├── .gitignore
├── requirements.txt
└── README.md
```

## 7. Installation Instructions

All commands below use the project's Python 3.13 virtual environment (`.venv`) directly on Windows without requiring shell activation:

```powershell
cd C:\Projects\gondarsmartq\ai_service

# Install dependencies into .venv if setting up fresh
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 8. Dataset Description (Synthetic)

- **Location:** `data/raw/synthetic_clinic_queue_data.csv` (2,500 records, fixed `seed=42`).
- **Privacy:** Contains **zero** personally identifiable information (no names, phone numbers, addresses, or medical record numbers).
- **Features (all available prior to waiting/consultation):**
  - `queue_ahead` (int ≥ 0): Number of patients ahead in the queue.
  - `active_providers` (int ≥ 1): Number of clinicians currently serving that service line.
  - `average_consultation_minutes` (float > 0): Rolling expected consultation duration in minutes.
  - `service_type` (categorical): `GENERAL`, `PEDIATRIC`, `MATERNITY`, or `EMERGENCY`.
  - `hour_of_day` (int 0–23): Arrival hour.
  - `day_of_week` (int 0–6): Day of week (`0 = Monday`, `6 = Sunday`).
  - `new_arrivals_last_30min` (int ≥ 0): Recent arrival surge count.
- **Target:** `actual_wait_minutes` (float ≥ 1.0).
- **Simulation Method:** Base wait approximates `(queue_ahead * average_consultation_minutes) / active_providers`, adjusted for service-type triage/overhead (`EMERGENCY` receives priority triage multiplier `0.45`), morning peak congestion (8:00–11:00), arrival surge overflow, and heteroscedastic Gaussian noise, clipped to avoid negative wait times. ~2% of feature cells are set to `NaN` in the raw file to verify imputation.

## 9. Data Preprocessing

Implemented in `src/preprocessing.py`:

- `validate_columns` verifies required schema.
- `clean_dataset` removes exact duplicates, missing/negative targets, invalid feature bounds (`active_providers < 1`, invalid `hour_of_day`/`day_of_week`), and unrecognized `service_type` values.
- `split_train_test` performs a reproducible stratified 80/20 split (`train.csv`: 2,000 rows, `test.csv`: 500 rows).
- `build_preprocessor` uses a `ColumnTransformer` fit **only on training data** (`SimpleImputer(strategy="median")` + `StandardScaler` for numeric features; `SimpleImputer(strategy="most_frequent")` + `OneHotEncoder` for `service_type`), preventing data leakage.

## 10. Model Training & 11. Evaluation Methodology

Run the full data-to-model pipeline:

```powershell
.venv\Scripts\python.exe -m src.generate_dataset
.venv\Scripts\python.exe -m src.eda
.venv\Scripts\python.exe -m src.preprocessing
.venv\Scripts\python.exe -m src.train_model
.venv\Scripts\python.exe -m src.evaluate_model
```

Models are evaluated on the held-out 500-row synthetic test set using:
- **MAE (Mean Absolute Error):** Average absolute prediction error in minutes.
- **RMSE (Root Mean Squared Error):** Root mean squared error in minutes (penalizes larger errors).
- **R² Score:** Variance explained relative to predicting the mean.

Actual measured results are written automatically to [`docs/model_evaluation.md`](docs/model_evaluation.md) and [`models/model_metadata.json`](models/model_metadata.json):

| Model | MAE (min) | RMSE (min) | R² Score |
| --- | ---: | ---: | ---: |
| `gradient_boosting` | 10.7167 | 14.8993 | 0.9465 |
| `hist_gradient_boosting` | 10.8623 | 15.2130 | 0.9442 |
| `dummy_mean_baseline` | 50.2493 | 64.6596 | -0.0082 |

## 12. API Endpoints & 13. Running the Application

Start the FastAPI server:

```powershell
.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000 --reload
```

Interactive Swagger UI documentation is available at `http://127.0.0.1:8000/docs`.

- **`GET /health`** — Reports `status`, `model_available`, `model_version`, and `data_source`.
- **`POST /predict`** — Accepts JSON queue parameters and returns:
  - `estimated_wait_minutes` (rounded non-negative float)
  - `unit` (`"minutes"`)
  - `model_version`
  - `prediction_status` (`"success"`)
  - `data_source` (`"synthetic_development_model"`)
  - `disclaimer` (clarifies experimental non-guarantee status)

Invalid `service_type` or out-of-range numeric values return HTTP `422`. Missing model artifacts return HTTP `503` without leaking internal stack traces.

## 14. Running Tests

```powershell
.venv\Scripts\python.exe -m pytest -v
```

Tests cover synthetic dataset generation, preprocessing/cleaning, training and Joblib loading, `/health`, `/predict` valid and invalid requests, missing model handling, and internal error trace suppression.

## 15. Limitations

- Trained on **synthetic data**; does not capture true seasonal outbreaks, staff shift handovers, lab/pharmacy delays, or facility-specific bottlenecks in Gondar hospitals/clinics.
- Single point-estimate output without confidence intervals (e.g., prediction intervals).
- No live feedback loop or drift monitoring yet.

## 16. Future Improvements

- Collect anonymized, ethics-approved historical queue timestamps from partner Gondar health facilities to retrain and validate the model on real operational data.
- Add quantile regression / prediction intervals (e.g., 20–35 minutes range) to communicate uncertainty clearly to patients.
- Integrate with the Phase 2 Main Backend API, Staff Web Dashboard, Android Patient App, and SMS Fallback notification service.
- Add structured request logging, model performance monitoring, and automated retraining pipelines.
