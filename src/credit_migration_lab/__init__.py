"""Core package for the credit migration and ECL analysis repo."""

from credit_migration_lab.analytics import (
    bootstrap_expected_loss,
    compute_default_lookup,
    compute_expected_loss,
    compute_expected_loss_by_rating,
    compute_rating_distribution,
    compute_risk_diagnostics,
    compute_stability_metrics,
    compute_transition_matrices,
)
from credit_migration_lab.data import (
    load_portfolio_panel,
    load_stress_scenarios,
    resolve_repo_paths,
)
from credit_migration_lab.stress import run_stress_tests

__all__ = [
    "bootstrap_expected_loss",
    "compute_default_lookup",
    "compute_expected_loss",
    "compute_expected_loss_by_rating",
    "compute_rating_distribution",
    "compute_risk_diagnostics",
    "compute_stability_metrics",
    "compute_transition_matrices",
    "load_portfolio_panel",
    "load_stress_scenarios",
    "resolve_repo_paths",
    "run_stress_tests",
]
