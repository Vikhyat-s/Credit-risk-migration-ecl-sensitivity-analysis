"""CLI for credit migration and ECL sensitivity analysis."""

from __future__ import annotations

import argparse
from pathlib import Path

from credit_migration_lab.analytics import (
    bootstrap_expected_loss,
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
    write_processed_inputs,
)
from credit_migration_lab.reporting import (
    generate_markdown_report,
    write_analysis_outputs,
    write_stress_outputs,
)
from credit_migration_lab.stress import run_stress_tests


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="credit-migration",
        description=(
            "Credit migration, ECL estimation, and stress testing on a ten-year "
            "borrower panel."
        ),
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    ingest = subparsers.add_parser("ingest", help="Normalize raw workbook inputs.")
    _add_common_paths(ingest)
    ingest.add_argument("--output-dir", type=Path, default=Path("data/processed"))
    ingest.set_defaults(func=cmd_ingest)

    analyze = subparsers.add_parser("analyze", help="Run baseline analytics and export outputs.")
    _add_common_paths(analyze)
    analyze.add_argument("--output-dir", type=Path, default=Path("reports/generated/analysis"))
    analyze.add_argument("--bootstrap-iterations", type=int, default=0)
    analyze.set_defaults(func=cmd_analyze)

    stress = subparsers.add_parser("stress", help="Run configured stress scenarios.")
    _add_common_paths(stress)
    stress.add_argument("--output-dir", type=Path, default=Path("reports/generated/stress"))
    stress.set_defaults(func=cmd_stress)

    report = subparsers.add_parser("report", help="Generate the public markdown summary.")
    _add_common_paths(report)
    report.add_argument("--output-dir", type=Path, default=Path("reports/generated"))
    report.add_argument("--bootstrap-iterations", type=int, default=50)
    report.set_defaults(func=cmd_report)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    args.func(args)
    return 0


def cmd_ingest(args: argparse.Namespace) -> None:
    paths = _resolve_paths(args)
    panel = load_portfolio_panel(paths["workbook"])
    scenarios = load_stress_scenarios(paths["stress_csv"])
    outputs = write_processed_inputs(panel, scenarios, args.output_dir)
    for name, path in outputs.items():
        print(f"{name}: {path}")


def cmd_analyze(args: argparse.Namespace) -> None:
    results = run_analysis_pipeline(
        workbook=_resolve_paths(args)["workbook"],
        stress_csv=_resolve_paths(args)["stress_csv"],
        analysis_dir=args.output_dir,
        bootstrap_iterations=args.bootstrap_iterations,
    )
    print(f"annual_summary: {results['analysis_outputs']['annual_summary']}")
    print(f"report_summary: {results['report_path']}")


def cmd_stress(args: argparse.Namespace) -> None:
    results = run_stress_pipeline(
        workbook=_resolve_paths(args)["workbook"],
        stress_csv=_resolve_paths(args)["stress_csv"],
        output_dir=args.output_dir,
    )
    print(f"stress_summary: {results['stress_outputs']['stress_summary']}")


def cmd_report(args: argparse.Namespace) -> None:
    results = run_full_report_pipeline(
        workbook=_resolve_paths(args)["workbook"],
        stress_csv=_resolve_paths(args)["stress_csv"],
        output_dir=args.output_dir,
        bootstrap_iterations=args.bootstrap_iterations,
    )
    print(f"report: {results['report_path']}")


def run_analysis_pipeline(
    workbook: str | Path,
    stress_csv: str | Path,
    analysis_dir: str | Path,
    bootstrap_iterations: int = 0,
) -> dict[str, object]:
    panel = load_portfolio_panel(workbook)
    distribution = compute_rating_distribution(panel)
    transition_matrices = compute_transition_matrices(panel)
    detail_df, annual_summary, default_lookup = compute_expected_loss(panel)
    by_rating = compute_expected_loss_by_rating(detail_df)
    stability = compute_stability_metrics(panel)
    diagnostics, warnings = compute_risk_diagnostics(panel, annual_summary, default_lookup)
    bootstrap_intervals = bootstrap_expected_loss(panel, iterations=bootstrap_iterations)
    analysis_outputs = write_analysis_outputs(
        analysis_dir,
        distribution=distribution,
        annual_summary=annual_summary,
        by_rating=by_rating,
        stability=stability,
        diagnostics=diagnostics,
        warnings=warnings,
        default_lookup=default_lookup,
        transition_matrices=transition_matrices,
        bootstrap_intervals=bootstrap_intervals,
    )
    report_path = Path(analysis_dir) / "analysis_snapshot.md"
    generate_markdown_report(
        report_path,
        annual_summary=annual_summary,
        distribution=distribution,
        stability=stability,
        diagnostics=diagnostics,
        warnings=warnings,
        stress_summary=_empty_stress_summary(annual_summary),
    )
    return {
        "panel": panel,
        "detail_df": detail_df,
        "annual_summary": annual_summary,
        "default_lookup": default_lookup,
        "distribution": distribution,
        "stability": stability,
        "diagnostics": diagnostics,
        "warnings": warnings,
        "analysis_outputs": analysis_outputs,
        "report_path": report_path,
    }


def run_stress_pipeline(
    workbook: str | Path,
    stress_csv: str | Path,
    output_dir: str | Path,
) -> dict[str, object]:
    panel = load_portfolio_panel(workbook)
    scenarios = load_stress_scenarios(stress_csv)
    detail_df, annual_summary, default_lookup = compute_expected_loss(panel)
    stress_detail, stress_summary = run_stress_tests(detail_df, default_lookup, scenarios)
    stress_outputs = write_stress_outputs(output_dir, stress_summary)
    return {
        "annual_summary": annual_summary,
        "stress_detail": stress_detail,
        "stress_summary": stress_summary,
        "stress_outputs": stress_outputs,
    }


def run_full_report_pipeline(
    workbook: str | Path,
    stress_csv: str | Path,
    output_dir: str | Path,
    bootstrap_iterations: int = 50,
) -> dict[str, object]:
    root_output = Path(output_dir)
    analysis_dir = root_output / "analysis"
    stress_dir = root_output / "stress"

    analysis_results = run_analysis_pipeline(
        workbook=workbook,
        stress_csv=stress_csv,
        analysis_dir=analysis_dir,
        bootstrap_iterations=bootstrap_iterations,
    )
    scenarios = load_stress_scenarios(stress_csv)
    stress_detail, stress_summary = run_stress_tests(
        analysis_results["detail_df"],
        analysis_results["default_lookup"],
        scenarios,
    )
    stress_outputs = write_stress_outputs(stress_dir, stress_summary)

    report_path = generate_markdown_report(
        root_output / "public_summary.md",
        annual_summary=analysis_results["annual_summary"],
        distribution=analysis_results["distribution"],
        stability=analysis_results["stability"],
        diagnostics=analysis_results["diagnostics"],
        warnings=analysis_results["warnings"],
        stress_summary=stress_summary,
    )
    return {
        "analysis_results": analysis_results,
        "stress_detail": stress_detail,
        "stress_summary": stress_summary,
        "stress_outputs": stress_outputs,
        "report_path": report_path,
    }


def _add_common_paths(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--workbook", type=Path, default=None)
    parser.add_argument("--stress-csv", type=Path, default=None)


def _resolve_paths(args: argparse.Namespace) -> dict[str, Path]:
    resolved = resolve_repo_paths(args.root)
    return {
        "workbook": args.workbook or resolved.workbook,
        "stress_csv": args.stress_csv or resolved.stress_csv,
    }


def _empty_stress_summary(annual_summary):
    summary = annual_summary.assign(
        scenario_name="baseline_reference",
        baseline_expected_loss=annual_summary["expected_loss"],
        stressed_expected_loss=annual_summary["expected_loss"],
        change_amount=0.0,
        change_pct=0.0,
    )
    return summary[
        [
            "scenario_name",
            "year",
            "baseline_expected_loss",
            "stressed_expected_loss",
            "change_amount",
            "change_pct",
        ]
    ]


if __name__ == "__main__":
    raise SystemExit(main())
