"""Typed interfaces used across the credit risk package."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd


@dataclass(frozen=True)
class PortfolioRecord:
    """Normalized borrower-year record."""

    borrower_id: int
    year: int
    set_value: int
    rating: str
    amount_crore: float
    lgd: float
    ead_multiplier: float
    ead: float


@dataclass(frozen=True)
class TransitionMatrix:
    """Probability transition matrix between two consecutive years."""

    start_year: int
    end_year: int
    frame: pd.DataFrame


@dataclass(frozen=True)
class ExpectedLossResult:
    """Portfolio-level expected loss summary for a given year."""

    year: int
    annual_pd: float
    cumulative_pd: float
    total_ead: float
    expected_loss: float
    loss_ratio: float


@dataclass(frozen=True)
class StressScenario:
    """Configurable scenario definition used by the stress engine."""

    name: str
    description: str
    lgd_multipliers: dict[int, float] = field(default_factory=dict)
    downgrade_map: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class ScenarioResult:
    """Scenario comparison output for a portfolio year."""

    scenario_name: str
    year: int
    baseline_expected_loss: float
    stressed_expected_loss: float
    change_amount: float
    change_pct: float


@dataclass(frozen=True)
class RepoPaths:
    """Common input/output locations used by the CLI."""

    root: Path
    workbook: Path
    stress_csv: Path
    processed_dir: Path
    report_dir: Path
