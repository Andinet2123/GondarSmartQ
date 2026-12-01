# GondarSmartQ System Architecture (Phase 1 Focus)

## Overview

GondarSmartQ is modularized into five core components. Phase 1 implements and verifies the **AI Waiting-Time Prediction Service** as an independent FastAPI microservice.

## High-Level Architecture Diagram

```mermaid
flowchart LR
    subgraph Clients["Patient & Staff Interfaces (Future Phases)"]
        AND["Android Patient App"]
        WEB["Staff Web Dashboard"]
        SMS["SMS Fallback Gateway"]
    end

    subgraph Core["Core Clinic Backend (Future Phases)"]
        API["Main Backend API & Queue Manager"]
        DB[("Clinic Queue & Appointment DB")]
    end

    subgraph AI["Phase 1: AI Waiting-Time Prediction Service (Implemented)"]
        FASTAPI["FastAPI Service (/health, /predict)"]
        PIPE["Scikit-Learn Pipeline\n(ColumnTransformer + GradientBoostingRegressor)"]
        MODEL[("models/waiting_time_model.joblib\n+ model_metadata.json")]
    end

    AND <-->|REST / JSON| API
    WEB <-->|REST / JSON| API
    API -->|Queue Alerts| SMS
    API <--> DB
    API -->|POST /predict\nQueue Snapshot| FASTAPI
    FASTAPI -->|Estimated Wait Minutes| API
    FASTAPI --> PIPE
    PIPE --> MODEL
```

## Phase 1 Internal ML & Serving Pipeline

```mermaid
flowchart TD
    GEN["src/generate_dataset.py\n(2,500 Synthetic Queue Records)"] --> RAW["data/raw/synthetic_clinic_queue_data.csv"]
    RAW --> EDA["src/eda.py\n(Charts & Summary in docs/eda/)"]
    RAW --> PREP["src/preprocessing.py\n(Validation, Cleaning, Stratified 80/20 Split)"]
    PREP --> PROC["data/processed/\n(cleaned_clinic_queue_data.csv, train.csv, test.csv)"]
    PROC --> TRAIN["src/train_model.py\n(DummyRegressor vs GradientBoosting vs HistGradientBoosting)"]
    TRAIN --> EVAL["src/evaluate_model.py\n(MAE, RMSE, R2 Comparison & Residual Plot)"]
    TRAIN --> ART["models/waiting_time_model.joblib\nmodels/model_metadata.json"]
    ART --> SERVE["api/main.py\n(FastAPI GET /health, POST /predict)"]
```

## Integration Contract with Future Components

1. **Staff Web Dashboard** records arrivals, active clinicians (`active_providers`), and consultation completions in the **Main Backend API**.
2. Whenever a patient checks in (via **Android App** or **SMS Fallback**), the Main Backend computes the current queue snapshot (`queue_ahead`, `active_providers`, `average_consultation_minutes`, `service_type`, `hour_of_day`, `day_of_week`, `new_arrivals_last_30min`) and sends a `POST /predict` request to the AI Service.
3. The AI Service returns an experimental wait-time estimate in minutes alongside a non-guarantee disclaimer, which the Main Backend displays in the Android App or sends via SMS.
