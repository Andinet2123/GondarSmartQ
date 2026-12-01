"""Synthetic clinic queue dataset generator for GondarSmartQ Phase 1.

IMPORTANT ACADEMIC NOTICE:
This module generates purely synthetic, simulated clinic queue records for
initial development and testing of the waiting-time prediction pipeline.
It does NOT represent real patient records or actual hospital measurements from
Gondar health facilities. No personally identifiable information (PII) is
generated or stored.

Synthetic Waiting-Time Simulation Logic:
1. Base queuing time follows an M/M/c-inspired approximation:
       base_wait = (queue_ahead * average_consultation_minutes) / active_providers
2. Service-type operational multipliers and overhead reflect simulated triage
   and room-turnover differences:
   - EMERGENCY: priority triage multiplier (0.45) + 3.0 min assessment overhead
   - MATERNITY: room-prep multiplier (1.08) + 4.0 min overhead
   - PEDIATRIC: standard multiplier (1.00) + 2.5 min overhead
   - GENERAL: standard multiplier (1.00) + 3.0 min overhead
3. Congestion and temporal factors capture simulated clinic bottlenecks:
   - Morning peak hours (8:00-11:00) add up to +15% load delay.
   - Surge arrivals (new_arrivals_last_30min exceeding 2 * active_providers)
     add nonlinear overflow delay.
   - Early-week days (Monday/Tuesday) add +5% administrative/crowd friction.
4. Heteroscedastic Gaussian noise is added to represent realistic variation
   in consultation lengths and interruptions, and final wait times are clipped
   to >= 1.0 minute to prevent negative waiting times.
5. A small fraction (~2%) of non-target feature entries are set to NaN in the
   raw dataset so the preprocessing pipeline's missing-value handling is
   exercised end-to-end.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from src.config import (
    DEFAULT_NUM_RECORDS,
    RANDOM_SEED,
    RAW_DATA_PATH,
    REQUIRED_COLUMNS,
    SERVICE_TYPES,
)

SERVICE_PROBABILITIES = [0.45, 0.25, 0.20, 0.10]

SERVICE_PARAMS = {
    "GENERAL": {
        "providers_range": (2, 7),
        "consult_mean": 14.0,
        "consult_std": 3.0,
        "consult_bounds": (7.0, 26.0),
        "queue_scale": 1.15,
        "wait_multiplier": 1.00,
        "overhead_minutes": 3.0,
    },
    "PEDIATRIC": {
        "providers_range": (1, 5),
        "consult_mean": 16.0,
        "consult_std": 3.2,
        "consult_bounds": (8.0, 28.0),
        "queue_scale": 1.00,
        "wait_multiplier": 1.00,
        "overhead_minutes": 2.5,
    },
    "MATERNITY": {
        "providers_range": (1, 5),
        "consult_mean": 20.0,
        "consult_std": 4.0,
        "consult_bounds": (10.0, 35.0),
        "queue_scale": 0.90,
        "wait_multiplier": 1.08,
        "overhead_minutes": 4.0,
    },
    "EMERGENCY": {
        "providers_range": (1, 4),
        "consult_mean": 15.0,
        "consult_std": 4.5,
        "consult_bounds": (6.0, 32.0),
        "queue_scale": 0.45,
        "wait_multiplier": 0.45,
        "overhead_minutes": 3.0,
    },
}

# Realistic daytime outpatient distribution (hours 7-17) with light evening coverage
HOUR_CHOICES = np.arange(7, 21)
HOUR_WEIGHTS = np.array(
    [0.06, 0.13, 0.16, 0.15, 0.12, 0.08, 0.06, 0.07, 0.06, 0.05, 0.03, 0.01, 0.01, 0.01]
)
HOUR_WEIGHTS = HOUR_WEIGHTS / HOUR_WEIGHTS.sum()

# Monday (0) through Sunday (6)
DAY_CHOICES = np.arange(0, 7)
DAY_WEIGHTS = np.array([0.20, 0.18, 0.17, 0.16, 0.15, 0.09, 0.05])


def generate_synthetic_dataset(
    num_records: int = DEFAULT_NUM_RECORDS,
    seed: int = RANDOM_SEED,
    missing_rate: float = 0.02,
) -> pd.DataFrame:
    """Generate a reproducible synthetic clinic queue DataFrame.

    Args:
        num_records: Number of simulated patient queue records to generate.
            Must be at least 1.
        seed: Fixed NumPy random seed for reproducibility.
        missing_rate: Fraction of feature values (excluding target) randomly
            set to NaN to exercise missing-value imputation in preprocessing.

    Returns:
        DataFrame with synthetic queue features and `actual_wait_minutes` target.
    """
    if num_records < 1:
        raise ValueError("num_records must be at least 1.")
    if not 0.0 <= missing_rate < 0.5:
        raise ValueError("missing_rate must be in [0.0, 0.5).")

    rng = np.random.default_rng(seed)

    service_types = rng.choice(
        SERVICE_TYPES, size=num_records, p=SERVICE_PROBABILITIES
    )
    hours = rng.choice(HOUR_CHOICES, size=num_records, p=HOUR_WEIGHTS)
    days = rng.choice(DAY_CHOICES, size=num_records, p=DAY_WEIGHTS)

    queue_ahead = np.zeros(num_records, dtype=float)
    active_providers = np.zeros(num_records, dtype=float)
    avg_consult = np.zeros(num_records, dtype=float)
    new_arrivals = np.zeros(num_records, dtype=float)
    actual_wait = np.zeros(num_records, dtype=float)

    for idx in range(num_records):
        svc = str(service_types[idx])
        params = SERVICE_PARAMS[svc]
        hour = int(hours[idx])
        day = int(days[idx])

        # Fewer active providers on weekends or late hours
        low_p, high_p = params["providers_range"]
        providers = int(rng.integers(low_p, high_p))
        if day >= 5 or hour >= 17:
            providers = max(1, providers - 1)

        consult = float(
            np.clip(
                rng.normal(params["consult_mean"], params["consult_std"]),
                *params["consult_bounds"],
            )
        )
        consult = round(consult, 1)

        # Morning peak (8-11) and early-week surge increase arrivals and queue length
        is_morning_peak = 8 <= hour <= 11
        is_afternoon_bump = 14 <= hour <= 15
        peak_factor = 1.45 if is_morning_peak else (1.15 if is_afternoon_bump else 0.75)
        if day >= 5:
            peak_factor *= 0.70
        elif day in (0, 1):
            peak_factor *= 1.12

        expected_queue = 9.5 * params["queue_scale"] * peak_factor
        q_ahead = int(np.clip(rng.poisson(lam=max(0.5, expected_queue)), 0, 45))

        arrival_lambda = max(1.0, (0.45 * q_ahead + 2.5) * (0.95 if is_morning_peak else 0.75))
        arrivals = int(np.clip(rng.poisson(lam=arrival_lambda), 0, 30))

        # Core simulated waiting-time formula
        base_wait = (q_ahead * consult) / providers
        congestion_overflow = 0.45 * max(0.0, arrivals - 2.0 * providers)
        morning_delay_multiplier = 1.12 if is_morning_peak else 1.00
        weekday_multiplier = 1.05 if day in (0, 1) else 1.00

        expected_wait = (
            base_wait * params["wait_multiplier"] * morning_delay_multiplier * weekday_multiplier
            + params["overhead_minutes"]
            + congestion_overflow
        )

        # Heteroscedastic noise: larger absolute variance for longer queues
        noise_std = max(2.0, 0.14 * expected_wait)
        noisy_wait = expected_wait + rng.normal(0.0, noise_std)
        wait_minutes = round(float(np.clip(noisy_wait, 1.0, 240.0)), 1)

        queue_ahead[idx] = q_ahead
        active_providers[idx] = providers
        avg_consult[idx] = consult
        new_arrivals[idx] = arrivals
        actual_wait[idx] = wait_minutes

    df = pd.DataFrame(
        {
            "queue_ahead": queue_ahead,
            "active_providers": active_providers,
            "average_consultation_minutes": avg_consult,
            "service_type": service_types,
            "hour_of_day": hours.astype(float),
            "day_of_week": days.astype(float),
            "new_arrivals_last_30min": new_arrivals,
            "actual_wait_minutes": actual_wait,
        }
    )

    # Introduce controlled missing values only in feature columns to test cleaning/imputation
    if missing_rate > 0:
        imputable_cols = [
            "average_consultation_minutes",
            "new_arrivals_last_30min",
            "service_type",
        ]
        for col in imputable_cols:
            mask = rng.random(num_records) < (missing_rate / len(imputable_cols))
            df.loc[mask, col] = np.nan

    return df[REQUIRED_COLUMNS]


def save_raw_dataset(
    output_path: Path = RAW_DATA_PATH,
    num_records: int = DEFAULT_NUM_RECORDS,
    seed: int = RANDOM_SEED,
) -> Path:
    """Generate and persist the synthetic raw dataset to CSV."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df = generate_synthetic_dataset(num_records=num_records, seed=seed)
    df.to_csv(output_path, index=False)
    return output_path


def main() -> None:
    """CLI entrypoint to generate the synthetic raw queue dataset."""
    parser = argparse.ArgumentParser(
        description="Generate synthetic clinic queue data for GondarSmartQ."
    )
    parser.add_argument(
        "--records",
        type=int,
        default=DEFAULT_NUM_RECORDS,
        help="Number of synthetic records to generate (default: 2500).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=RANDOM_SEED,
        help="Random seed for reproducibility (default: 42).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=RAW_DATA_PATH,
        help="Output CSV path.",
    )
    args = parser.parse_args()

    saved_path = save_raw_dataset(
        output_path=args.output, num_records=args.records, seed=args.seed
    )
    df = pd.read_csv(saved_path)
    print(f"Saved synthetic dataset to: {saved_path}")
    print(f"Shape: {df.shape}")
    print("Missing values per column:")
    print(df.isna().sum().to_string())
    print("\nTarget summary (actual_wait_minutes):")
    print(df["actual_wait_minutes"].describe().round(2).to_string())


if __name__ == "__main__":
    main()
