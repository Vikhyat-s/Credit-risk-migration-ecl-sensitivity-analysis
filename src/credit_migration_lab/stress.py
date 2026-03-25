"""Stress testing utilities for credit portfolio scenarios."""

from __future__ import annotations

import pandas as pd

from credit_migration_lab.types import StressScenario


def run_stress_tests(
    baseline_detail: pd.DataFrame,
    default_lookup: pd.DataFrame,
    scenarios: dict[str, StressScenario],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Apply configured stress scenarios to the borrower-level baseline detail."""

    lookup_map = {
        (int(row.year), str(row.source_rating)): float(row.default_probability)
        for row in default_lookup.itertuples(index=False)
    }

    detail_frames: list[pd.DataFrame] = []
    summary_frames: list[pd.DataFrame] = []

    for scenario in scenarios.values():
        detail = baseline_detail.copy()
        detail["scenario_name"] = scenario.name
        lgd_multipliers = scenario.lgd_multipliers
        detail["stressed_lgd"] = detail.apply(
            lambda row, multipliers=lgd_multipliers: min(
                float(row["lgd"]) * multipliers.get(int(row["year"]), 1.0),
                1.0,
            ),
            axis=1,
        )

        if scenario.downgrade_map:
            downgrade_map = scenario.downgrade_map
            detail["stressed_pd_source_rating"] = detail["pd_source_rating"].map(
                lambda rating, mapping=downgrade_map: mapping.get(str(rating), str(rating))
            )
            detail["stressed_pd"] = detail.apply(
                lambda row: _lookup_stressed_pd(lookup_map, row),
                axis=1,
            )
        else:
            detail["stressed_pd_source_rating"] = detail["pd_source_rating"]
            detail["stressed_pd"] = detail["pd_applied"]

        detail["stressed_expected_loss"] = (
            detail["stressed_pd"] * detail["stressed_lgd"] * detail["ead"]
        )
        detail_frames.append(detail)

        summary = (
            detail.groupby("year", as_index=False)
            .agg(
                baseline_expected_loss=("expected_loss", "sum"),
                stressed_expected_loss=("stressed_expected_loss", "sum"),
            )
            .assign(
                scenario_name=scenario.name,
                change_amount=lambda frame: (
                    frame["stressed_expected_loss"] - frame["baseline_expected_loss"]
                ),
                change_pct=lambda frame: (
                    frame["stressed_expected_loss"] / frame["baseline_expected_loss"] - 1.0
                ),
            )
        )
        summary_frames.append(summary)

    return pd.concat(detail_frames, ignore_index=True), pd.concat(summary_frames, ignore_index=True)


def _lookup_stressed_pd(lookup_map: dict[tuple[int, str], float], row: pd.Series) -> float:
    year = int(row["year"])
    rating = str(row["stressed_pd_source_rating"])
    if year == 1:
        return float(row["pd_applied"])
    return lookup_map[(year, rating)]
