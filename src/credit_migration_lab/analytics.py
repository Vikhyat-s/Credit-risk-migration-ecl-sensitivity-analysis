"""Core portfolio analytics and model calculations."""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import pandas as pd

from credit_migration_lab.constants import (
    DEFAULT_RATING,
    INVESTMENT_GRADE,
    RATING_ORDER,
    RATING_SCALE,
)
from credit_migration_lab.types import TransitionMatrix


def compute_rating_distribution(panel: pd.DataFrame) -> pd.DataFrame:
    """Compute borrower counts and exposure share by rating and year."""

    distribution = (
        panel.groupby(["year", "rating"], as_index=False)
        .agg(borrowers=("borrower_id", "count"), total_ead=("ead", "sum"))
        .sort_values(["year", "rating"], key=lambda col: _sort_ratings(col))
    )
    distribution["borrower_share"] = distribution.groupby("year")["borrowers"].transform(
        lambda values: values / values.sum()
    )
    distribution["exposure_share"] = distribution.groupby("year")["total_ead"].transform(
        lambda values: values / values.sum()
    )
    distribution["grade_bucket"] = np.where(
        distribution["rating"].isin(INVESTMENT_GRADE),
        "Investment Grade",
        "Speculative Grade",
    )
    return distribution


def compute_transition_matrices(panel: pd.DataFrame) -> dict[str, TransitionMatrix]:
    """Estimate annual transition matrices from consecutive yearly ratings."""

    matrices: dict[str, TransitionMatrix] = {}
    for start_year, end_year, merged in iter_transition_pairs(panel):
        counts = pd.crosstab(merged["rating_from"], merged["rating_to"]).reindex(
            index=RATING_SCALE,
            columns=RATING_SCALE,
            fill_value=0,
        )
        probabilities = counts.div(counts.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
        matrices[f"{start_year}_{end_year}"] = TransitionMatrix(
            start_year=start_year,
            end_year=end_year,
            frame=probabilities,
        )
    return matrices


def compute_default_lookup(panel: pd.DataFrame) -> pd.DataFrame:
    """Compute one-year default probabilities by prior-year rating."""

    rows: list[dict[str, float | int | str]] = []
    for start_year, end_year, merged in iter_transition_pairs(panel):
        counts = merged.groupby("rating_from")["borrower_id"].count()
        defaults = (
            merged.loc[merged["rating_to"] == DEFAULT_RATING]
            .groupby("rating_from")["borrower_id"]
            .count()
        )
        for rating in RATING_SCALE:
            total = int(counts.get(rating, 0))
            default_count = int(defaults.get(rating, 0))
            rows.append(
                {
                    "year": end_year,
                    "source_year": start_year,
                    "source_rating": rating,
                    "default_probability": (default_count / total) if total else 0.0,
                    "observations": total,
                    "defaults": default_count,
                }
            )
    return pd.DataFrame(rows)


def compute_expected_loss(panel: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Compute borrower-level expected loss details and annual summaries."""

    default_lookup = compute_default_lookup(panel)
    lookup_map = {
        (int(row.year), str(row.source_rating)): float(row.default_probability)
        for row in default_lookup.itertuples(index=False)
    }

    details: list[pd.DataFrame] = []
    years = sorted(panel["year"].unique())

    for year in years:
        current = panel.loc[panel["year"] == year].copy()
        current["observed_default"] = (current["rating"] == DEFAULT_RATING).astype(float)
        if year == years[0]:
            current["previous_rating"] = current["rating"]
            current["pd_source_rating"] = current["rating"]
            current["pd_applied"] = current["observed_default"]
        else:
            previous = panel.loc[panel["year"] == year - 1, ["borrower_id", "rating"]].rename(
                columns={"rating": "previous_rating"}
            )
            current = current.merge(previous, on="borrower_id", how="left", validate="one_to_one")
            current["pd_source_rating"] = current["previous_rating"]
            rating_map = {rating: lookup_map[(year, rating)] for rating in RATING_SCALE}
            current["pd_applied"] = current["pd_source_rating"].map(rating_map)
        current["expected_loss"] = current["pd_applied"] * current["lgd"] * current["ead"]
        details.append(current)

    detail_df = pd.concat(details, ignore_index=True)
    annual_summary = (
        detail_df.groupby("year", as_index=False)
        .agg(
            annual_pd=("observed_default", "mean"),
            total_ead=("ead", "sum"),
            expected_loss=("expected_loss", "sum"),
        )
        .sort_values("year")
    )
    annual_summary["cumulative_pd"] = _compound_probabilities(annual_summary["annual_pd"].tolist())
    annual_summary["loss_ratio"] = annual_summary["expected_loss"] / annual_summary["total_ead"]

    return detail_df, annual_summary, default_lookup


def compute_expected_loss_by_rating(detail_df: pd.DataFrame) -> pd.DataFrame:
    """Break expected loss out by the rating used for PD assignment."""

    by_rating = (
        detail_df.groupby(["year", "pd_source_rating"], as_index=False)["expected_loss"]
        .sum()
        .rename(columns={"pd_source_rating": "rating"})
    )
    by_rating["share_of_portfolio_loss"] = by_rating.groupby("year")["expected_loss"].transform(
        lambda values: values / values.sum()
    )
    return by_rating.sort_values(["year", "rating"], key=lambda col: _sort_ratings(col))


def compute_stability_metrics(panel: pd.DataFrame) -> pd.DataFrame:
    """Estimate rating self-retention across all annual transitions."""

    merged_pairs = [
        merged.assign(same_rating=(merged["rating_from"] == merged["rating_to"]).astype(float))
        for _, _, merged in iter_transition_pairs(panel)
    ]
    merged_all = pd.concat(merged_pairs, ignore_index=True)
    stability = (
        merged_all.groupby("rating_from", as_index=False)
        .agg(transitions=("borrower_id", "count"), stability_rate=("same_rating", "mean"))
        .rename(columns={"rating_from": "rating"})
    )
    return stability.sort_values("rating", key=lambda col: _sort_ratings(col))


def compute_risk_diagnostics(
    panel: pd.DataFrame,
    annual_summary: pd.DataFrame,
    default_lookup: pd.DataFrame,
) -> tuple[pd.DataFrame, list[str]]:
    """Generate year-level diagnostics and human-readable warning flags."""

    bucket_summary = (
        panel.assign(
            investment_grade=panel["rating"].isin(INVESTMENT_GRADE),
            rating_score=panel["rating"].map(RATING_ORDER),
        )
        .groupby("year", as_index=False)
        .agg(
            investment_grade_share=("investment_grade", "mean"),
            mean_rating_score=("rating_score", "mean"),
        )
    )
    diagnostics = annual_summary.merge(bucket_summary, on="year", how="left", validate="one_to_one")
    diagnostics["pd_zscore"] = _zscore(diagnostics["annual_pd"])
    diagnostics["loss_zscore"] = _zscore(diagnostics["expected_loss"])
    diagnostics["risk_shift_flag"] = (
        (diagnostics["pd_zscore"] > 1.0) | (diagnostics["loss_zscore"] > 1.0)
    )

    pd_spread = (
        default_lookup.groupby("year", as_index=False)["default_probability"]
        .std()
        .rename(columns={"default_probability": "default_probability_spread"})
    )
    diagnostics = diagnostics.merge(pd_spread, on="year", how="left", validate="one_to_one")

    warnings: list[str] = []
    for row in diagnostics.itertuples(index=False):
        if bool(row.risk_shift_flag):
            warnings.append(
                f"Year {row.year}: annual PD or expected loss broke above its "
                "historical z-score threshold."
            )
        if float(row.default_probability_spread) < 0.015:
            warnings.append(
                f"Year {row.year}: rating-level default probabilities were unusually "
                "flat, suggesting weak risk separation."
            )

    ig_lookup = default_lookup.loc[default_lookup["source_rating"].isin(INVESTMENT_GRADE)]
    sg_lookup = default_lookup.loc[~default_lookup["source_rating"].isin(INVESTMENT_GRADE)]
    ig_mean = ig_lookup.groupby("year")["default_probability"].mean()
    sg_mean = sg_lookup.groupby("year")["default_probability"].mean()
    for year in sorted(set(ig_mean.index).intersection(sg_mean.index)):
        if float(ig_mean.loc[year]) >= float(sg_mean.loc[year]):
            warnings.append(
                f"Year {year}: investment-grade PD matched or exceeded "
                "speculative-grade PD, indicating rating anomaly."
            )

    return diagnostics, warnings


def bootstrap_expected_loss(
    panel: pd.DataFrame,
    iterations: int = 200,
    seed: int = 42,
) -> pd.DataFrame:
    """Estimate expected-loss confidence intervals via borrower-level bootstrap."""

    if iterations <= 0:
        return pd.DataFrame(columns=["year", "metric", "lower", "median", "upper"])

    borrower_groups = [frame.copy() for _, frame in panel.groupby("borrower_id", sort=True)]
    rng = np.random.default_rng(seed)
    expected_loss_samples: list[pd.Series] = []
    annual_pd_samples: list[pd.Series] = []

    for _ in range(iterations):
        sampled_indexes = rng.integers(0, len(borrower_groups), size=len(borrower_groups))
        replicated_frames: list[pd.DataFrame] = []
        for replica_id, index in enumerate(sampled_indexes, start=1):
            frame = borrower_groups[int(index)].copy()
            frame["borrower_id"] = replica_id
            replicated_frames.append(frame)
        sample_panel = pd.concat(replicated_frames, ignore_index=True)
        _, annual_summary, _ = compute_expected_loss(sample_panel)
        expected_loss_samples.append(annual_summary.set_index("year")["expected_loss"])
        annual_pd_samples.append(annual_summary.set_index("year")["annual_pd"])

    expected_loss_frame = pd.concat(expected_loss_samples, axis=1)
    annual_pd_frame = pd.concat(annual_pd_samples, axis=1)

    intervals = []
    metric_frames = (
        ("expected_loss", expected_loss_frame),
        ("annual_pd", annual_pd_frame),
    )
    for metric_name, frame in metric_frames:
        for year, values in frame.iterrows():
            intervals.append(
                {
                    "year": int(year),
                    "metric": metric_name,
                    "lower": float(values.quantile(0.05)),
                    "median": float(values.quantile(0.50)),
                    "upper": float(values.quantile(0.95)),
                }
            )

    return pd.DataFrame(intervals)


def iter_transition_pairs(panel: pd.DataFrame) -> Iterable[tuple[int, int, pd.DataFrame]]:
    """Yield borrower-aligned consecutive annual rating pairs."""

    years = sorted(panel["year"].unique())
    for start_year, end_year in zip(years[:-1], years[1:], strict=True):
        left = panel.loc[panel["year"] == start_year, ["borrower_id", "rating"]].rename(
            columns={"rating": "rating_from"}
        )
        right = panel.loc[panel["year"] == end_year, ["borrower_id", "rating"]].rename(
            columns={"rating": "rating_to"}
        )
        merged = left.merge(right, on="borrower_id", how="inner", validate="one_to_one")
        yield start_year, end_year, merged


def _compound_probabilities(probabilities: list[float]) -> list[float]:
    survival = 1.0
    cumulative = []
    for probability in probabilities:
        survival *= 1.0 - probability
        cumulative.append(1.0 - survival)
    return cumulative


def _sort_ratings(values: pd.Series) -> pd.Series:
    if values.name in {"rating", "pd_source_rating"}:
        return values.map(RATING_ORDER)
    return values


def _zscore(values: pd.Series) -> pd.Series:
    std = values.std(ddof=0)
    if std == 0:
        return pd.Series(0.0, index=values.index)
    return (values - values.mean()) / std
