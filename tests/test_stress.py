from pathlib import Path

import pandas as pd
import pytest

from credit_migration_lab.analytics import compute_expected_loss
from credit_migration_lab.data import load_portfolio_panel, load_stress_scenarios
from credit_migration_lab.stress import run_stress_tests

ROOT = Path(__file__).resolve().parents[1]
WORKBOOK = ROOT / "data" / "raw" / "portfolio_data.xlsx"
STRESS_CSV = ROOT / "data" / "raw" / "stress_scenarios.csv"


def test_downgrade_shock_increases_year10_expected_loss():
    panel = load_portfolio_panel(WORKBOOK)
    detail_df, _, default_lookup = compute_expected_loss(panel)
    scenarios = load_stress_scenarios(STRESS_CSV)
    _, stress_summary = run_stress_tests(detail_df, default_lookup, scenarios)
    year10 = stress_summary[
        (stress_summary["scenario_name"] == "downgrade_shock") & (stress_summary["year"] == 10)
    ].iloc[0]
    assert year10["stressed_expected_loss"] > year10["baseline_expected_loss"]
    assert year10["change_pct"] == pytest.approx(0.07671539992329945, rel=0, abs=1e-9)


def test_lgd_shock_caps_lgd_at_one():
    detail = pd.DataFrame(
        [
            {
                "borrower_id": 1,
                "year": 1,
                "rating": "D",
                "lgd": 0.9,
                "ead": 100.0,
                "pd_applied": 1.0,
                "pd_source_rating": "D",
                "expected_loss": 90.0,
            }
        ]
    )
    scenarios = {
        "lgd_shock": load_stress_scenarios(STRESS_CSV)["lgd_shock"],
    }
    stress_detail, stress_summary = run_stress_tests(detail, pd.DataFrame(), scenarios)
    assert stress_detail["stressed_lgd"].iloc[0] == pytest.approx(1.0)
    assert stress_summary["stressed_expected_loss"].iloc[0] == pytest.approx(100.0)
