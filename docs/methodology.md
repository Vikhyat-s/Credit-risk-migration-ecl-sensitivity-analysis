# Methodology

This note spells out the choices used in the code. The aim is to keep the calculations easy to check, not to present this as a production credit engine.

## Data Model

The workbook is converted into a normalized borrower-year panel with these fields:

- `borrower_id`
- `year`
- `set_value`
- `rating`
- `amount_crore`
- `lgd`
- `ead_multiplier`
- `ead = amount_crore * ead_multiplier`

All analytics and stress tests run off this panel.

## Transition Matrices

For each consecutive year pair `(t, t+1)`, the code computes:

`P(rating_(t+1) = j | rating_t = i)`

using borrower-aligned transition counts and row-wise normalization.

## Probability of Default

- Annual PD for reporting is the share of borrowers in rating `D` in each year.
- Rating-level one-year PD for expected-loss modeling is estimated from the transition probability into `D` conditional on the prior-year rating.

This follows the original assignment logic and keeps the expected-loss calculation easy to trace.

## Expected Loss

For year `t`:

`EL_t = sum(PD_t * LGD_t * EAD_t)`

Implementation details:

- for year 1, `PD` is proxied by the observed default indicator because no prior transition exists
- for years 2-10, `PD` comes from the one-year default lookup keyed by prior-year rating
- `EAD = amount_crore * ead_multiplier`

## Cumulative PD

Cumulative PD is compounded from annual PD:

`CPD_t = 1 - product(1 - PD_k)` for `k <= t`

This gives the same long-horizon default profile used in the original write-up.

## Stress Scenarios

### LGD Shock

- multiplies each year's LGD by the scenario factor from the provided CSV
- caps stressed LGD at `100%`
- preserves the baseline PD assignment

### Downgrade Shock

- remaps the prior-year rating through the stress downgrade map
- re-queries the default lookup with the worsened rating
- preserves baseline LGD and EAD

### Combined Shock

- applies both LGD multipliers and the downgrade map

## Diagnostics

The diagnostics step flags:

- years where PD or expected loss exceed historical z-score thresholds
- years where rating-level PDs become too flat
- years where investment-grade PD is not materially better than speculative-grade PD

These checks are meant as simple review flags, not governance thresholds.

## Scope Boundary

The project stops there. It does not try to estimate a full term-structure PD model, macro-linked scenarios, discounting, or regulatory capital. The focus is the borrower panel in the workbook and the portfolio behavior that can be derived directly from it.
