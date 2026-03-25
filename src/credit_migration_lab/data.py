"""Data loading and validation utilities."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

import pandas as pd

from credit_migration_lab.constants import RATING_SCALE
from credit_migration_lab.types import RepoPaths, StressScenario


class PortfolioDataError(ValueError):
    """Raised when the portfolio workbook is malformed."""


def resolve_repo_paths(root: str | Path) -> RepoPaths:
    """Resolve default repository paths from the project root."""

    root_path = Path(root).resolve()
    return RepoPaths(
        root=root_path,
        workbook=root_path / "data" / "raw" / "portfolio_data.xlsx",
        stress_csv=root_path / "data" / "raw" / "stress_scenarios.csv",
        processed_dir=root_path / "data" / "processed",
        report_dir=root_path / "reports" / "generated",
    )


def load_portfolio_panel(workbook_path: str | Path) -> pd.DataFrame:
    """Load the wide borrower workbook into a normalized borrower-year panel."""

    workbook = Path(workbook_path)
    if not workbook.exists():
        raise FileNotFoundError(f"Workbook not found: {workbook}")

    raw = pd.read_excel(workbook, sheet_name="Sheet1", header=[0, 1], engine="openpyxl")
    borrower_col = ("Unnamed: 0_level_0", "Borrower Number")
    if borrower_col not in raw.columns:
        raise PortfolioDataError("Missing borrower identifier column in workbook.")

    exposure_group = next(
        (
            column[0]
            for column in raw.columns
            if isinstance(column, tuple) and str(column[0]).startswith("Exposure at Default")
        ),
        None,
    )
    if exposure_group is None:
        raise PortfolioDataError("Missing EAD multiplier columns in workbook.")

    required_groups = (
        "Set",
        "Ratings",
        "Amount in Rs Crore",
        "Loss Given Default",
        exposure_group,
    )
    years = tuple(range(1, 11))

    for group in required_groups:
        for year in years:
            column = (group, f"Year {year}")
            if column not in raw.columns:
                raise PortfolioDataError(f"Missing column {column!r} in workbook.")

    frames: list[pd.DataFrame] = []
    borrower_series = raw[borrower_col].astype("int64")

    for year in years:
        frame = pd.DataFrame(
            {
                "borrower_id": borrower_series,
                "year": year,
                "set_value": raw[("Set", f"Year {year}")].astype("int64"),
                "rating": raw[("Ratings", f"Year {year}")].astype("string").str.strip(),
                "amount_crore": raw[("Amount in Rs Crore", f"Year {year}")].astype(float),
                "lgd": raw[("Loss Given Default", f"Year {year}")].astype(float),
                "ead_multiplier": raw[(exposure_group, f"Year {year}")].astype(float),
            }
        )
        frame["ead"] = frame["amount_crore"] * frame["ead_multiplier"]
        frames.append(frame)

    panel = pd.concat(frames, ignore_index=True)
    validate_portfolio_panel(panel)
    return panel.sort_values(["borrower_id", "year"]).reset_index(drop=True)


def validate_portfolio_panel(panel: pd.DataFrame) -> None:
    """Validate that the normalized panel has the required shape and ranges."""

    required_columns = {
        "borrower_id",
        "year",
        "set_value",
        "rating",
        "amount_crore",
        "lgd",
        "ead_multiplier",
        "ead",
    }
    missing = required_columns.difference(panel.columns)
    if missing:
        raise PortfolioDataError(f"Panel is missing required columns: {sorted(missing)}")

    if panel[["borrower_id", "year"]].duplicated().any():
        duplicates = panel.loc[
            panel[["borrower_id", "year"]].duplicated(),
            ["borrower_id", "year"],
        ].head()
        raise PortfolioDataError(
            f"Duplicate borrower-year records found: {duplicates.to_dict('records')}"
        )

    invalid_ratings = sorted(set(panel["rating"].dropna().unique()).difference(RATING_SCALE))
    if invalid_ratings:
        raise PortfolioDataError(f"Invalid ratings encountered: {invalid_ratings}")

    if panel["year"].nunique() != 10:
        raise PortfolioDataError("Expected 10 yearly observations in the panel.")

    if panel[["amount_crore", "lgd", "ead_multiplier", "ead"]].isna().any().any():
        raise PortfolioDataError("Numeric portfolio fields contain missing values.")

    if (panel["lgd"] < 0).any() or (panel["lgd"] > 1).any():
        raise PortfolioDataError("LGD values must stay within [0, 1].")

    if (panel["ead_multiplier"] <= 0).any():
        raise PortfolioDataError("EAD multipliers must be positive.")

    years_per_borrower = panel.groupby("borrower_id")["year"].nunique()
    if (years_per_borrower != 10).any():
        raise PortfolioDataError("Each borrower must have 10 yearly observations.")


def load_stress_scenarios(csv_path: str | Path) -> dict[str, StressScenario]:
    """Load stress scenarios from the provided CSV definition."""

    csv_file = Path(csv_path)
    if not csv_file.exists():
        raise FileNotFoundError(f"Stress scenario file not found: {csv_file}")

    raw = pd.read_csv(csv_file, header=None, encoding="utf-8-sig")
    year_labels = raw.iloc[2, 0:10].tolist()
    lgd_values = raw.iloc[3, 0:10].tolist()
    downgrade_keys = raw.iloc[2, 10:18].tolist()
    downgrade_values = raw.iloc[3, 10:18].tolist()

    lgd_multipliers = {
        int(str(year_label).split()[-1]): float(multiplier)
        for year_label, multiplier in zip(year_labels, lgd_values, strict=True)
    }
    downgrade_map = {
        str(source).strip(): str(target).strip()
        for source, target in zip(downgrade_keys, downgrade_values, strict=True)
    }

    return {
        "lgd_shock": StressScenario(
            name="lgd_shock",
            description="Recovery failure scenario with stressed LGD multipliers capped at 100%.",
            lgd_multipliers=lgd_multipliers,
        ),
        "downgrade_shock": StressScenario(
            name="downgrade_shock",
            description=(
                "Single-notch downgrade shock applied to the prior-year rating "
                "before PD lookup."
            ),
            downgrade_map=downgrade_map,
        ),
        "combined_shock": StressScenario(
            name="combined_shock",
            description="Combined recovery failure and downgrade shock.",
            lgd_multipliers=lgd_multipliers,
            downgrade_map=downgrade_map,
        ),
    }


def write_processed_inputs(
    panel: pd.DataFrame,
    scenarios: dict[str, StressScenario],
    output_dir: str | Path,
) -> dict[str, Path]:
    """Persist normalized inputs for downstream analysis and reproducibility."""

    destination = Path(output_dir)
    destination.mkdir(parents=True, exist_ok=True)

    panel_path = destination / "portfolio_panel.csv"
    scenario_path = destination / "stress_scenarios.json"

    panel.to_csv(panel_path, index=False)
    scenario_payload = {name: asdict(scenario) for name, scenario in scenarios.items()}
    scenario_path.write_text(json.dumps(scenario_payload, indent=2))

    return {"portfolio_panel": panel_path, "stress_scenarios": scenario_path}
