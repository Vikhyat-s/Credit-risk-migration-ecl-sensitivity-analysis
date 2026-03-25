from pathlib import Path

from credit_migration_lab.cli import main

ROOT = Path(__file__).resolve().parents[1]


def test_report_cli_generates_outputs(tmp_path):
    output_dir = tmp_path / "generated"
    exit_code = main(
        [
            "report",
            "--root",
            str(ROOT),
            "--output-dir",
            str(output_dir),
            "--bootstrap-iterations",
            "5",
        ]
    )
    assert exit_code == 0
    assert (output_dir / "public_summary.md").exists()
    assert (output_dir / "analysis" / "annual_summary.csv").exists()
    assert (output_dir / "stress" / "stress_summary.csv").exists()
