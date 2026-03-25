# Credit Risk Migration & ECL Sensitivity Analysis

This repository packages up a credit-risk assignment into a small Python project so the calculations are easy to rerun and inspect. It works off a 10-year borrower panel and covers rating migration, one-year default lookups, expected loss, and a few simple stress scenarios.

## What The Project Does

- normalizes the workbook into a borrower-year panel
- builds annual transition matrices across the full rating scale
- estimates one-year default probabilities by prior-year rating
- calculates expected loss using `PD x LGD x EAD`
- runs LGD, downgrade, and combined stress scenarios
- writes CSV outputs, charts, and a short markdown summary

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
make check
make report
```

If you prefer calling the CLI directly:

```bash
credit-migration ingest
credit-migration analyze --bootstrap-iterations 50
credit-migration stress
credit-migration report --bootstrap-iterations 50
```

## Baseline Check

With the workbook in this repo, the current baseline numbers are:

- year-10 annual PD: `13.15%`
- year-10 cumulative PD: `74.06%`
- year-10 base expected loss: `Rs 3,105.66 crore`
- year-10 downgrade-shock uplift: `7.67%`

The test suite asserts these values, so it is easy to see when a model change moves the results.

## Modeling Choices

- annual PD is reported as the share of borrowers in rating `D` each year
- expected loss for years 2 to 10 uses a one-year default lookup keyed by the prior-year rating
- year 1 uses the observed default indicator because there is no year 0 transition
- this is a compact panel model for the supplied workbook, not a full IFRS 9 or Basel engine

More detail lives in [`docs/methodology.md`](docs/methodology.md).

## Repository Layout

```text
src/credit_migration_lab/      package code and CLI
data/raw/                      workbook and scenario definitions
docs/                          methodology and project notes
notebooks/                     quick checks against the packaged code
tests/                         unit and regression tests
archive/private_submission/    local-only copy of the original PDF
```

## Data And Privacy

- the submitted PDF is not in version control because it contains identifying information
- the workbook is currently treated as publishable sample data for this project
- if that changes, the easiest replacement is a synthetic workbook with the same schema

## Possible Follow-Up Work

- rating-level calibration checks against a benchmark curve
- scenario inputs in YAML instead of a single CSV layout
- richer borrower and cohort breakdowns in the generated report
- a small Streamlit front end for portfolio exploration
