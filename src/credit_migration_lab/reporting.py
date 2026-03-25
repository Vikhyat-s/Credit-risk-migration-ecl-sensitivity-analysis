"""Output writers, plots, and markdown report generation."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

os.environ.setdefault(
    "MPLCONFIGDIR",
    str(Path(tempfile.gettempdir()) / "credit_migration_lab_matplotlib"),
)

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

from credit_migration_lab.constants import DEFAULT_RATING, RATING_SCALE


def write_analysis_outputs(
    output_dir: str | Path,
    distribution: pd.DataFrame,
    annual_summary: pd.DataFrame,
    by_rating: pd.DataFrame,
    stability: pd.DataFrame,
    diagnostics: pd.DataFrame,
    warnings: list[str],
    default_lookup: pd.DataFrame,
    transition_matrices: dict[str, object],
    bootstrap_intervals: pd.DataFrame,
) -> dict[str, Path]:
    """Persist analysis tables and charts."""

    destination = Path(output_dir)
    charts_dir = destination / "charts"
    destination.mkdir(parents=True, exist_ok=True)
    charts_dir.mkdir(parents=True, exist_ok=True)

    output_paths = {
        "annual_summary": destination / "annual_summary.csv",
        "rating_distribution": destination / "rating_distribution.csv",
        "expected_loss_by_rating": destination / "expected_loss_by_rating.csv",
        "stability": destination / "stability.csv",
        "diagnostics": destination / "diagnostics.csv",
        "default_lookup": destination / "default_lookup.csv",
        "warnings": destination / "warnings.json",
        "bootstrap_intervals": destination / "bootstrap_intervals.csv",
    }

    annual_summary.to_csv(output_paths["annual_summary"], index=False)
    distribution.to_csv(output_paths["rating_distribution"], index=False)
    by_rating.to_csv(output_paths["expected_loss_by_rating"], index=False)
    stability.to_csv(output_paths["stability"], index=False)
    diagnostics.to_csv(output_paths["diagnostics"], index=False)
    default_lookup.to_csv(output_paths["default_lookup"], index=False)
    output_paths["warnings"].write_text(json.dumps({"warnings": warnings}, indent=2))
    bootstrap_intervals.to_csv(output_paths["bootstrap_intervals"], index=False)

    for key, matrix in transition_matrices.items():
        matrix.frame.to_csv(destination / f"transition_matrix_{key}.csv")

    output_paths["annual_pd_chart"] = plot_annual_pd(
        annual_summary,
        charts_dir / "annual_pd.png",
    )
    output_paths["expected_loss_chart"] = plot_expected_loss(
        annual_summary,
        charts_dir / "expected_loss.png",
    )
    output_paths["rating_mix_chart"] = plot_rating_mix(
        distribution,
        charts_dir / "year10_rating_mix.png",
        year=10,
    )
    output_paths["transition_chart"] = plot_transition_heatmap(
        transition_matrices["9_10"].frame,
        charts_dir / "transition_matrix_9_10.png",
        title="Year 9 to Year 10 Transition Matrix",
    )
    return output_paths


def write_stress_outputs(output_dir: str | Path, stress_summary: pd.DataFrame) -> dict[str, Path]:
    """Persist scenario comparison outputs."""

    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)

    output_paths = {
        "stress_summary": destination / "stress_summary.csv",
        "stress_chart": plot_stress_chart(stress_summary, destination / "stress_comparison.png"),
    }
    stress_summary.to_csv(output_paths["stress_summary"], index=False)
    return output_paths


def generate_markdown_report(
    output_path: str | Path,
    annual_summary: pd.DataFrame,
    distribution: pd.DataFrame,
    stability: pd.DataFrame,
    diagnostics: pd.DataFrame,
    warnings: list[str],
    stress_summary: pd.DataFrame,
) -> Path:
    """Build a short Markdown summary for the current run."""

    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)

    year10 = annual_summary.loc[annual_summary["year"] == 10].iloc[0]
    year10_dist = distribution.loc[distribution["year"] == 10]
    top_loss_scenario = stress_summary.loc[stress_summary["change_amount"].idxmax()]
    most_stable = stability.loc[stability["stability_rate"].idxmax()]

    performing_count = int(
        year10_dist.loc[year10_dist["rating"] != DEFAULT_RATING, "borrowers"].sum()
    )
    default_count = int(year10_dist.loc[year10_dist["rating"] == DEFAULT_RATING, "borrowers"].sum())

    lines = [
        "# Credit Risk Migration & ECL Sensitivity Analysis",
        "",
        "This summary pulls together the current outputs from the workbook in this repository.",
        "The submitted PDF is not part of the repo because it contains identifying information.",
        "",
        "## Portfolio Snapshot",
        "",
        f"- Year-10 annual PD: `{year10['annual_pd']:.2%}`",
        f"- Year-10 cumulative PD: `{year10['cumulative_pd']:.2%}`",
        f"- Year-10 expected loss: `Rs {year10['expected_loss']:.2f} crore`",
        f"- Year-10 total EAD: `Rs {year10['total_ead']:.2f} crore`",
        f"- Year-10 performing borrowers: `{performing_count}`",
        f"- Year-10 defaults: `{default_count}`",
        "",
        "## Key Findings",
        "",
        f"- Most stable rating bucket across transitions: `{most_stable['rating']}` "
        f"at `{most_stable['stability_rate']:.2%}` self-retention.",
        f"- Highest stressed expected loss in the current scenario set: "
        f"`{top_loss_scenario['scenario_name']}` "
        f"in year `{int(top_loss_scenario['year'])}` with "
        f"`Rs {top_loss_scenario['stressed_expected_loss']:.2f} crore` EL.",
        f"- Base year-10 expected loss: `Rs {year10['expected_loss']:.2f} crore`.",
        "",
        "## Diagnostic Flags",
        "",
    ]

    if warnings:
        lines.extend(f"- {warning}" for warning in warnings)
    else:
        lines.append("- No automated anomaly flags were triggered by the current thresholds.")

    lines.extend(
        [
            "",
            "## Reproduce The Run",
            "",
            "From the repository root:",
            "",
            "```bash",
            "credit-migration ingest",
            "credit-migration analyze --bootstrap-iterations 50",
            "credit-migration stress",
            "credit-migration report",
            "```",
            "",
            "The original submitted PDF is kept out of version control.",
        ]
    )
    destination.write_text("\n".join(lines))
    return destination


def plot_annual_pd(annual_summary: pd.DataFrame, output_path: str | Path) -> Path:
    figure, axis = plt.subplots(figsize=(8, 4.5))
    axis.plot(annual_summary["year"], annual_summary["annual_pd"], marker="o", linewidth=2)
    axis.set_title("Annual Portfolio PD")
    axis.set_xlabel("Year")
    axis.set_ylabel("Default Rate")
    axis.grid(alpha=0.3)
    return _save_figure(figure, output_path)


def plot_expected_loss(annual_summary: pd.DataFrame, output_path: str | Path) -> Path:
    figure, axis = plt.subplots(figsize=(8, 4.5))
    axis.plot(
        annual_summary["year"],
        annual_summary["expected_loss"],
        marker="o",
        linewidth=2,
        color="#0a5d5d",
    )
    axis.set_title("Annual Expected Loss")
    axis.set_xlabel("Year")
    axis.set_ylabel("Expected Loss (Rs Crore)")
    axis.grid(alpha=0.3)
    return _save_figure(figure, output_path)


def plot_rating_mix(distribution: pd.DataFrame, output_path: str | Path, year: int) -> Path:
    figure, axis = plt.subplots(figsize=(8, 4.5))
    year_slice = distribution.loc[distribution["year"] == year].copy()
    year_slice["rating"] = pd.Categorical(
        year_slice["rating"],
        categories=RATING_SCALE,
        ordered=True,
    )
    year_slice = year_slice.sort_values("rating")
    axis.bar(year_slice["rating"].astype(str), year_slice["borrowers"], color="#c56f45")
    axis.set_title(f"Borrower Count by Rating, Year {year}")
    axis.set_xlabel("Rating")
    axis.set_ylabel("Borrowers")
    return _save_figure(figure, output_path)


def plot_transition_heatmap(matrix: pd.DataFrame, output_path: str | Path, title: str) -> Path:
    figure, axis = plt.subplots(figsize=(7, 6))
    image = axis.imshow(
        matrix.values,
        cmap="YlGnBu",
        aspect="auto",
        vmin=0.0,
        vmax=max(0.2, matrix.values.max()),
    )
    axis.set_title(title)
    axis.set_xticks(range(len(matrix.columns)), matrix.columns)
    axis.set_yticks(range(len(matrix.index)), matrix.index)
    plt.colorbar(image, ax=axis, fraction=0.046, pad=0.04)
    return _save_figure(figure, output_path)


def plot_stress_chart(stress_summary: pd.DataFrame, output_path: str | Path) -> Path:
    figure, axis = plt.subplots(figsize=(9, 5))
    pivoted = stress_summary.pivot(
        index="year",
        columns="scenario_name",
        values="stressed_expected_loss",
    )
    for column in pivoted.columns:
        axis.plot(pivoted.index, pivoted[column], marker="o", linewidth=2, label=column)
    axis.set_title("Scenario Expected Loss Comparison")
    axis.set_xlabel("Year")
    axis.set_ylabel("Expected Loss (Rs Crore)")
    axis.legend()
    axis.grid(alpha=0.3)
    return _save_figure(figure, output_path)


def _save_figure(figure: plt.Figure, output_path: str | Path) -> Path:
    destination = Path(output_path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    figure.tight_layout()
    figure.savefig(destination, dpi=180)
    plt.close(figure)
    return destination
