"""Project-wide constants for the credit migration and ECL analysis repo."""

from __future__ import annotations

RATING_SCALE: tuple[str, ...] = ("AAA", "AA", "A", "BBB", "BB", "B", "C", "D")
RATING_ORDER: dict[str, int] = {rating: index for index, rating in enumerate(RATING_SCALE, start=1)}
INVESTMENT_GRADE: set[str] = {"AAA", "AA", "A", "BBB"}
DEFAULT_RATING = "D"

DEFAULT_DOWNGRADE_MAP: dict[str, str] = {
    "AAA": "AA",
    "AA": "BBB",
    "A": "B",
    "BBB": "B",
    "BB": "C",
    "B": "D",
    "C": "D",
    "D": "D",
}

PORTFOLIO_WORKBOOK_NAME = "portfolio_data.xlsx"
STRESS_SCENARIO_FILE_NAME = "stress_scenarios.csv"
