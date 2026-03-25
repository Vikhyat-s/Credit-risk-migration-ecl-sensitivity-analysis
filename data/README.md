# Data Notes

## Files

- `portfolio_data.xlsx`: source borrower panel with 2,000 borrowers across 10 years
- `stress_scenarios.csv`: scenario multipliers and downgrade mapping used by the stress engine

## Schema

The workbook contains:

- yearly `Set` values
- yearly credit `Ratings`
- yearly `Amount in Rs Crore`
- yearly `Loss Given Default`
- yearly `Exposure at Default` multipliers

The code flattens this workbook into one borrower-year row per observation. The `Set` columns are preserved in the normalized panel even though they are not used directly in the expected-loss calculation.

## Publication Assumption

This repo currently treats the workbook as publishable academic sample data. If that changes, replace `portfolio_data.xlsx` with a synthetic workbook that preserves the same headers and basic ranges so the CLI and tests continue to run without code changes.
