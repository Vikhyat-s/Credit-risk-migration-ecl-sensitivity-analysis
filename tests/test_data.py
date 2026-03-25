from pathlib import Path

import pandas as pd
import pytest

from credit_migration_lab.data import (
    PortfolioDataError,
    load_portfolio_panel,
    load_stress_scenarios,
    validate_portfolio_panel,
)

ROOT = Path(__file__).resolve().parents[1]
WORKBOOK = ROOT / "data" / "raw" / "portfolio_data.xlsx"
STRESS_CSV = ROOT / "data" / "raw" / "stress_scenarios.csv"


def test_load_portfolio_panel_normalizes_workbook():
    panel = load_portfolio_panel(WORKBOOK)
    assert panel.shape == (20_000, 8)
    assert panel["year"].nunique() == 10
    assert panel["borrower_id"].nunique() == 2_000
    assert panel.loc[(panel["borrower_id"] == 1) & (panel["year"] == 10), "rating"].iloc[0] == "BB"


def test_validate_portfolio_panel_rejects_duplicates():
    panel = load_portfolio_panel(WORKBOOK)
    duplicate = pd.concat([panel, panel.iloc[[0]]], ignore_index=True)
    with pytest.raises(PortfolioDataError, match="Duplicate borrower-year"):
        validate_portfolio_panel(duplicate)


def test_validate_portfolio_panel_rejects_invalid_ratings():
    panel = load_portfolio_panel(WORKBOOK).head(10).copy()
    panel.loc[:, "rating"] = "XYZ"
    with pytest.raises(PortfolioDataError, match="Invalid ratings"):
        validate_portfolio_panel(panel)


def test_load_stress_scenarios_parses_lgd_and_downgrade_maps():
    scenarios = load_stress_scenarios(STRESS_CSV)
    assert scenarios["lgd_shock"].lgd_multipliers[10] == pytest.approx(1.31)
    assert scenarios["downgrade_shock"].downgrade_map["AAA"] == "AA"
    assert scenarios["combined_shock"].downgrade_map["B"] == "D"
