"""Exploratory Data Analysis (EDA) workflow for GondarSmartQ synthetic queue data.

Produces statistical summaries, data-quality checks, Matplotlib/Seaborn charts,
and a Markdown summary under docs/eda/.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from src.config import EDA_DIR, NUMERIC_FEATURES, RAW_DATA_PATH, TARGET_COLUMN

sns.set_theme(style="whitegrid", context="notebook")


def _save_fig(fig: plt.Figure, output_path: Path) -> None:
    fig.tight_layout()
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def _df_to_markdown(df: pd.DataFrame) -> str:
    """Format a DataFrame as a GitHub-flavored Markdown table without tabulate."""
    reset_df = df.reset_index()
    headers = [str(col) for col in reset_df.columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]
    for _, row in reset_df.iterrows():
        cells = [str(val) for val in row.tolist()]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def generate_eda_charts(df: pd.DataFrame, output_dir: Path = EDA_DIR) -> list[Path]:
    """Create and save readable EDA visualizations under output_dir."""
    output_dir.mkdir(parents=True, exist_ok=True)
    saved_files: list[Path] = []

    # 1. Waiting-time distribution
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    sns.histplot(df[TARGET_COLUMN], bins=35, kde=True, ax=axes[0], color="#1f77b4")
    axes[0].set_title("Simulated Waiting-Time Distribution")
    axes[0].set_xlabel("Actual Wait Time (minutes)")
    axes[0].set_ylabel("Record Count")

    sns.boxplot(x=df[TARGET_COLUMN], ax=axes[1], color="#6baed6")
    axes[1].set_title("Simulated Waiting-Time Spread & Outliers")
    axes[1].set_xlabel("Actual Wait Time (minutes)")
    p1 = output_dir / "01_wait_time_distribution.png"
    _save_fig(fig, p1)
    saved_files.append(p1)

    # 2. Queue length vs waiting time
    fig, ax = plt.subplots(figsize=(8.5, 5))
    plot_df = df.dropna(subset=["service_type"])
    sns.scatterplot(
        data=plot_df,
        x="queue_ahead",
        y=TARGET_COLUMN,
        hue="service_type",
        alpha=0.45,
        s=28,
        ax=ax,
    )
    sns.regplot(
        data=plot_df,
        x="queue_ahead",
        y=TARGET_COLUMN,
        scatter=False,
        color="black",
        line_kws={"linestyle": "--", "linewidth": 1.6},
        ax=ax,
    )
    ax.set_title("Queue Length Ahead vs. Simulated Waiting Time")
    ax.set_xlabel("Patients Ahead in Queue")
    ax.set_ylabel("Actual Wait Time (minutes)")
    p2 = output_dir / "02_queue_vs_wait_time.png"
    _save_fig(fig, p2)
    saved_files.append(p2)

    # 3. Active providers vs waiting time
    fig, ax = plt.subplots(figsize=(8.5, 5))
    sns.boxplot(
        data=df,
        x="active_providers",
        y=TARGET_COLUMN,
        color="#74c476",
        ax=ax,
    )
    ax.set_title("Active Providers vs. Simulated Waiting Time")
    ax.set_xlabel("Number of Active Providers")
    ax.set_ylabel("Actual Wait Time (minutes)")
    p3 = output_dir / "03_providers_vs_wait_time.png"
    _save_fig(fig, p3)
    saved_files.append(p3)

    # 4. Service type vs waiting time
    fig, ax = plt.subplots(figsize=(8.5, 5))
    order = (
        plot_df.groupby("service_type")[TARGET_COLUMN]
        .median()
        .sort_values()
        .index.tolist()
    )
    sns.boxplot(
        data=plot_df,
        x="service_type",
        y=TARGET_COLUMN,
        order=order,
        hue="service_type",
        legend=False,
        palette="Set2",
        ax=ax,
    )
    ax.set_title("Service Type vs. Simulated Waiting Time")
    ax.set_xlabel("Service Type")
    ax.set_ylabel("Actual Wait Time (minutes)")
    p4 = output_dir / "04_service_type_vs_wait_time.png"
    _save_fig(fig, p4)
    saved_files.append(p4)

    # 5. Hour of day vs waiting time
    fig, ax = plt.subplots(figsize=(9, 4.8))
    hourly = (
        df.groupby("hour_of_day")[TARGET_COLUMN]
        .agg(["mean", "median", "count"])
        .reset_index()
    )
    sns.lineplot(
        data=hourly,
        x="hour_of_day",
        y="mean",
        marker="o",
        label="Mean wait",
        ax=ax,
    )
    sns.lineplot(
        data=hourly,
        x="hour_of_day",
        y="median",
        marker="s",
        linestyle="--",
        label="Median wait",
        ax=ax,
    )
    ax.set_title("Hour of Day vs. Simulated Waiting Time")
    ax.set_xlabel("Hour of Day (24h)")
    ax.set_ylabel("Actual Wait Time (minutes)")
    ax.set_xticks(sorted(df["hour_of_day"].dropna().unique().astype(int)))
    ax.legend()
    p5 = output_dir / "05_hour_of_day_vs_wait_time.png"
    _save_fig(fig, p5)
    saved_files.append(p5)

    # 6. Correlation heatmap
    fig, ax = plt.subplots(figsize=(8.5, 6.5))
    corr_cols = NUMERIC_FEATURES + [TARGET_COLUMN]
    corr_matrix = df[corr_cols].corr(numeric_only=True)
    sns.heatmap(
        corr_matrix,
        annot=True,
        fmt=".2f",
        cmap="coolwarm",
        center=0.0,
        square=True,
        ax=ax,
    )
    ax.set_title("Numerical Feature Correlation Matrix (Synthetic Data)")
    p6 = output_dir / "06_correlation_heatmap.png"
    _save_fig(fig, p6)
    saved_files.append(p6)

    return saved_files


def run_eda(
    raw_data_path: Path = RAW_DATA_PATH,
    output_dir: Path = EDA_DIR,
) -> dict[str, object]:
    """Execute full EDA on raw dataset, save charts and summary report."""
    df = pd.read_csv(raw_data_path)
    output_dir.mkdir(parents=True, exist_ok=True)

    charts = generate_eda_charts(df, output_dir=output_dir)

    n_rows, n_cols = df.shape
    duplicate_count = int(df.duplicated().sum())
    missing_counts = df.isna().sum().to_dict()
    dtypes_map = {col: str(dtype) for col, dtype in df.dtypes.items()}
    numeric_summary = df[NUMERIC_FEATURES + [TARGET_COLUMN]].describe().round(2)
    service_summary = (
        df.groupby("service_type", dropna=False)[TARGET_COLUMN]
        .agg(["count", "mean", "median", "std", "min", "max"])
        .round(2)
    )
    provider_summary = (
        df.groupby("active_providers")[TARGET_COLUMN]
        .agg(["count", "mean", "median"])
        .round(2)
    )
    corr_with_target = (
        df[NUMERIC_FEATURES + [TARGET_COLUMN]]
        .corr(numeric_only=True)[TARGET_COLUMN]
        .drop(TARGET_COLUMN)
        .round(3)
        .to_dict()
    )
    capped_max_count = int((df[TARGET_COLUMN] >= 240.0).sum())

    summary_lines = [
        "# Exploratory Data Analysis Summary (Synthetic Dataset)",
        "",
        "> **Academic Notice:** All findings below describe **simulated synthetic queue records** generated for initial system development. They do not represent real hospital measurements or clinical performance in Gondar health facilities.",
        "",
        "## 1. Dataset Overview",
        f"- **Source file:** `{raw_data_path.name}`",
        f"- **Dimensions:** {n_rows} rows x {n_cols} columns",
        f"- **Duplicate rows:** {duplicate_count}",
        f"- **Negative wait times:** {int((df[TARGET_COLUMN] < 0).sum())}",
        f"- **Records at upper simulation cap (240 min):** {capped_max_count} ({capped_max_count / n_rows * 100:.1f}%)",
        "",
        "## 2. Feature Data Types & Missing Values",
        "| Column | Dtype | Missing Count |",
        "|---|---|---|",
    ]
    for col in df.columns:
        summary_lines.append(f"| `{col}` | `{dtypes_map[col]}` | {missing_counts[col]} |")

    summary_lines.extend(
        [
            "",
            "## 3. Numerical Statistical Summary",
            "",
            _df_to_markdown(numeric_summary),
            "",
            "## 4. Waiting Time by Service Type (Simulated)",
            "",
            _df_to_markdown(service_summary),
            "",
            "## 5. Waiting Time by Active Providers (Simulated)",
            "",
            _df_to_markdown(provider_summary),
            "",
            "## 6. Pearson Correlation with `actual_wait_minutes`",
            "",
            "| Feature | Correlation |",
            "|---|---|",
        ]
    )
    for feat, val in sorted(corr_with_target.items(), key=lambda x: abs(x[1]), reverse=True):
        summary_lines.append(f"| `{feat}` | {val:.3f} |")

    summary_lines.extend(
        [
            "",
            "## 7. Key Simulated Patterns Observed",
            "- **Queue Length (`queue_ahead`):** Shows the strongest positive linear correlation with simulated waiting time, as each additional patient ahead adds consultation work.",
            "- **Active Providers (`active_providers`):** Shows a negative correlation with waiting time because more concurrent clinicians divide the queue workload.",
            "- **Service Type (`service_type`):** `EMERGENCY` records have substantially shorter simulated waiting times due to priority triage, whereas `MATERNITY` and `GENERAL` exhibit longer queues and higher medians.",
            "- **Hour of Day (`hour_of_day`):** Morning hours (8:00-11:00) display higher mean and median waiting times in the simulation due to peak arrival volume.",
            "- **Data Quality:** A small number of feature values are intentionally missing (`NaN`) in the raw file so the preprocessing pipeline's imputation logic is verified.",
            "",
            "## 8. Generated Visualizations",
        ]
    )
    for chart in charts:
        summary_lines.append(f"- `{chart.name}`")

    report_path = output_dir / "eda_summary.md"
    report_path.write_text("\n".join(summary_lines), encoding="utf-8")

    return {
        "shape": (n_rows, n_cols),
        "duplicates": duplicate_count,
        "missing": missing_counts,
        "corr_with_target": corr_with_target,
        "report_path": str(report_path),
        "charts": [str(c) for c in charts],
    }


def main() -> None:
    results = run_eda()
    print("EDA completed successfully.")
    print(f"Dataset shape: {results['shape']}")
    print(f"Duplicates: {results['duplicates']}")
    print(f"Missing values: {results['missing']}")
    print(f"Correlations with target: {results['corr_with_target']}")
    print(f"Report saved to: {results['report_path']}")
    print(f"Charts generated: {len(results['charts'])}")


if __name__ == "__main__":
    main()
