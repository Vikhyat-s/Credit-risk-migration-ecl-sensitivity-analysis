from pathlib import Path

import pytest

from credit_migration_lab.analytics import (
    bootstrap_expected_loss,
    compute_expected_loss,
    compute_rating_distribution,
    compute_risk_diagnostics,
    compute_stability_metrics,
    compute_transition_matrices,
)
from credit_migration_lab.data import load_portfolio_panel

ROOT = Path(__file__).resolve().parents[1]
WORKBOOK = ROOT / "data" / "raw" / "portfolio_data.xlsx"


def test_transition_matrices_row_sum_to_one():
    panel = load_portfolio_panel(WORKBOOK)
    matrices = compute_transition_matrices(panel)
    row_sums = matrices["9_10"].frame.sum(axis=1)
    assert all(value == pytest.approx(1.0) for value in row_sums)


def test_expected_loss_matches_year10_regression_target():
    panel = load_portfolio_panel(WORKBOOK)
    _, annual_summary, _ = compute_expected_loss(panel)
    year10 = annual_summary.loc[annual_summary["year"] == 10].iloc[0]
    assert year10["annual_pd"] == pytest.approx(0.1315, rel=0, abs=1e-6)
    assert year10["expected_loss"] == pytest.approx(3105.6642905639605, rel=0, abs=1e-6)
    assert year10["cumulative_pd"] == pytest.approx(0.7406267500695998, rel=0, abs=1e-6)


def test_bootstrap_confidence_intervals_are_ordered():
    panel = load_portfolio_panel(WORKBOOK)
    intervals = bootstrap_expected_loss(panel, iterations=10, seed=7)
    year10_el = intervals[
        (intervals["year"] == 10) & (intervals["metric"] == "expected_loss")
    ].iloc[0]
    assert year10_el["lower"] <= year10_el["median"] <= year10_el["upper"]


def test_diagnostics_and_stability_are_populated():
    panel = load_portfolio_panel(WORKBOOK)
    distribution = compute_rating_distribution(panel)
    _, annual_summary, default_lookup = compute_expected_loss(panel)
    diagnostics, warnings = compute_risk_diagnostics(panel, annual_summary, default_lookup)
    stability = compute_stability_metrics(panel)
    assert not distribution.empty
    assert not diagnostics.empty
    assert stability.loc[stability["rating"] == "BBB", "stability_rate"].iloc[0] > 0.12
    assert isinstance(warnings, list)
