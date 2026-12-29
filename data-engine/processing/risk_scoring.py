
"""
INFRAWISE — Infrastructure Risk Scoring Engine
==============================================

Calculates a preliminary composite infrastructure risk score.

Risk indicators:
- outage_frequency
- outage_duration
- demand_pressure
- generation_shortfall
- renewable_variability

Features:
- Configurable indicator weights
- Input validation
- 0–100 normalization
- Weighted risk scoring
- Risk classification
- Component contribution analysis
- Risk interpretation
- Regional ranking
- Quality reporting
- CSV export

IMPORTANT:
This is a relative prioritization framework.
It does not calculate the probability of a grid failure.

Scores depend on the observations supplied and the
normalization population. They are not calibrated
probabilities or independently validated risk estimates.
"""

from __future__ import annotations

from pathlib import Path
from datetime import datetime, timezone

import json
import numpy as np
import pandas as pd


# ============================================================
# CONFIGURATION
# ============================================================

RISK_WEIGHTS = {
    "outage_frequency": 0.25,
    "outage_duration": 0.25,
    "demand_pressure": 0.20,
    "generation_shortfall": 0.20,
    "renewable_variability": 0.10,
}

RISK_CATEGORIES = [
    "LOW",
    "MODERATE",
    "HIGH",
    "CRITICAL",
]

RISK_THRESHOLDS = [
    -0.000001,
    25,
    50,
    75,
    100.000001,
]

RISK_DESCRIPTIONS = {
    "LOW": "Lower relative risk within the comparison group.",
    "MODERATE": "Moderate relative risk; routine monitoring is appropriate.",
    "HIGH": "Elevated relative risk; investigation is recommended.",
    "CRITICAL": "Very high relative risk; prioritize detailed assessment.",
}


# ============================================================
# HELPERS
# ============================================================

def utc_timestamp() -> str:
    """Return current UTC timestamp."""

    return datetime.now(
        timezone.utc
    ).isoformat()


def validate_weights(
    weights: dict | None = None,
) -> dict:
    """Validate and return risk weights."""

    selected = (
        RISK_WEIGHTS.copy()
        if weights is None
        else dict(weights)
    )

    if set(selected) != set(RISK_WEIGHTS):
        raise ValueError(
            "Weights must contain exactly these indicators: "
            f"{list(RISK_WEIGHTS)}"
        )

    for indicator, weight in selected.items():

        try:
            numeric_weight = float(weight)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"Invalid weight for {indicator}."
            ) from exc

        if not np.isfinite(numeric_weight):
            raise ValueError(
                f"Weight for {indicator} must be finite."
            )

        if numeric_weight < 0:
            raise ValueError(
                f"Weight for {indicator} cannot be negative."
            )

        selected[indicator] = numeric_weight

    total = sum(
        selected.values()
    )

    if not np.isclose(
        total,
        1.0,
        atol=1e-9,
    ):
        raise ValueError(
            f"Risk weights must sum to 1.0; found {total:.6f}."
        )

    return selected


def safe_float(value):
    """Convert a value into a JSON-safe finite float."""

    if pd.isna(value):
        return None

    value = float(value)

    if not np.isfinite(value):
        return None

    return value


# ============================================================
# INPUT VALIDATION
# ============================================================

def validate_risk_data(
    df: pd.DataFrame,
    weights: dict | None = None,
) -> dict:
    """
    Validate risk-scoring input without modifying the DataFrame.
    """

    if not isinstance(
        df,
        pd.DataFrame,
    ):
        raise TypeError(
            "Risk input must be a pandas DataFrame."
        )

    if df.empty:
        raise ValueError(
            "Input dataset is empty."
        )

    if df.columns.duplicated().any():
        raise ValueError(
            "Duplicate column names are not allowed."
        )

    selected_weights = validate_weights(
        weights
    )

    required = list(
        selected_weights.keys()
    )

    missing = [
        column
        for column in required
        if column not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing risk indicators: {missing}"
        )

    numeric_data = df[required].copy()

    for column in required:

        numeric_data[column] = pd.to_numeric(
            numeric_data[column],
            errors="coerce",
        )

        if numeric_data[column].isna().any():
            raise ValueError(
                f"Risk indicator {column} contains "
                "missing or invalid values."
            )

        values = numeric_data[column].to_numpy(
            dtype=float
        )

        if not np.isfinite(values).all():
            raise ValueError(
                f"Risk indicator {column} contains "
                "non-finite values."
            )

        if (values < 0).any():
            raise ValueError(
                f"Risk indicator {column} contains "
                "negative values."
            )

    return {
        "status": "VALID",
        "records": int(len(df)),
        "indicators": required,
        "weights": selected_weights,
        "validated_at": utc_timestamp(),
    }


# ============================================================
# NORMALIZATION
# ============================================================

def normalise_indicator(
    series: pd.Series,
) -> pd.Series:
    """
    Normalize non-negative indicator values to 0–100.

    Formula:
        normalized_value = value / maximum * 100

    This is relative to the supplied comparison population.

    It is not a universal physical risk scale.
    """

    if not isinstance(
        series,
        pd.Series,
    ):
        raise TypeError(
            "Indicator input must be a pandas Series."
        )

    values = pd.to_numeric(
        series,
        errors="coerce",
    )

    if values.empty:
        raise ValueError(
            "Cannot normalize an empty indicator."
        )

    if values.isna().any():
        raise ValueError(
            "Risk indicators contain missing or invalid values."
        )

    numeric_values = values.to_numpy(
        dtype=float
    )

    if not np.isfinite(
        numeric_values
    ).all():

        raise ValueError(
            "Risk indicators must be finite."
        )

    if (
        values < 0
    ).any():

        raise ValueError(
            "Risk indicators cannot be negative."
        )

    maximum = float(
        values.max()
    )

    if maximum == 0:
        return pd.Series(
            0.0,
            index=series.index,
            name=series.name,
        )

    return (
        values
        / maximum
        * 100
    ).astype(float)


# ============================================================
# RISK CLASSIFICATION
# ============================================================

def classify_risk(
    score: float,
) -> str:
    """Convert a composite score into a risk category."""

    if not np.isfinite(score):
        raise ValueError(
            "Risk score must be finite."
        )

    if score < 0 or score > 100:
        raise ValueError(
            "Risk score must be between 0 and 100."
        )

    if score <= 25:
        return "LOW"

    if score <= 50:
        return "MODERATE"

    if score <= 75:
        return "HIGH"

    return "CRITICAL"


# ============================================================
# RISK INTERPRETATION
# ============================================================

def generate_risk_interpretation(
    category: str,
    dominant_indicator: str,
) -> str:
    """Generate a concise explanation of a risk result."""

    if category not in RISK_DESCRIPTIONS:
        raise ValueError(
            f"Unknown risk category: {category}"
        )

    if dominant_indicator == "NO_DOMINANT_INDICATOR":
        return (
            "No positive risk contribution was recorded."
        )

    return (
        f"{RISK_DESCRIPTIONS[category]} "
        f"Main contributing indicator: {dominant_indicator}."
    )


# ============================================================
# CORE RISK SCORING
# ============================================================

def calculate_risk_score(
    df: pd.DataFrame,
    weights: dict | None = None,
) -> pd.DataFrame:
    """
    Calculate a preliminary infrastructure risk score.

    Higher indicator values are assumed to represent higher risk.

    Normalization is performed across the supplied rows.
    Therefore, scores should only be compared when the
    comparison population and methodology are consistent.
    """

    selected_weights = validate_weights(
        weights
    )

    validation = validate_risk_data(
        df,
        selected_weights,
    )

    result = df.copy()

    weighted_score = pd.Series(
        0.0,
        index=result.index,
        dtype=float,
    )

    component_columns = []

    # --------------------------------------------------------
    # Normalize indicators and calculate contributions
    # --------------------------------------------------------

    for indicator, weight in selected_weights.items():

        numeric_values = pd.to_numeric(
            result[indicator],
            errors="raise",
        )

        normalized = normalise_indicator(
            numeric_values
        )

        normalized_column = (
            f"{indicator}_normalised"
        )

        contribution_column = (
            f"{indicator}_contribution"
        )

        result[normalized_column] = normalized

        result[contribution_column] = (
            normalized * weight
        )

        weighted_score += (
            result[contribution_column]
        )

        component_columns.append(
            contribution_column
        )

    # --------------------------------------------------------
    # Composite score
    # --------------------------------------------------------

    result["risk_score"] = (
        weighted_score.clip(0, 100)
    )

    # --------------------------------------------------------
    # Risk classification
    # --------------------------------------------------------

    result["risk_category"] = pd.Categorical(
        result["risk_score"].apply(
            classify_risk
        ),
        categories=RISK_CATEGORIES,
        ordered=True,
    )

    # --------------------------------------------------------
    # Dominant risk factor
    # --------------------------------------------------------

    result["dominant_risk_indicator"] = (
        result[component_columns]
        .idxmax(axis=1)
        .str.replace(
            "_contribution",
            "",
            regex=False,
        )
    )

    no_contribution = (
        result[component_columns]
        .sum(axis=1)
        == 0
    )

    result.loc[
        no_contribution,
        "dominant_risk_indicator",
    ] = "NO_DOMINANT_INDICATOR"

    # --------------------------------------------------------
    # Interpretation
    # --------------------------------------------------------

    result["risk_interpretation"] = [
        generate_risk_interpretation(
            str(category),
            str(indicator),
        )
        for category, indicator in zip(
            result["risk_category"],
            result["dominant_risk_indicator"],
        )
    ]

    # --------------------------------------------------------
    # Methodology metadata
    # --------------------------------------------------------

    result["risk_methodology"] = (
        "WEIGHTED_MAX_NORMALIZATION_RELATIVE"
    )

    result["risk_calibration_status"] = (
        "NOT_CALIBRATED"
    )

    result["risk_validation_status"] = (
        validation["status"]
    )

    return result


# ============================================================
# REGIONAL RISK RANKING
# ============================================================

def rank_risk_records(
    results: pd.DataFrame,
    group_column: str = "region",
) -> pd.DataFrame:
    """Rank risk records by composite score."""

    if group_column not in results.columns:
        raise ValueError(
            f"Ranking column not found: {group_column}"
        )

    if "risk_score" not in results.columns:
        raise ValueError(
            "Risk scores have not been calculated."
        )

    ranked = results.copy()

    ranked["risk_rank"] = (
        ranked["risk_score"]
        .rank(
            method="dense",
            ascending=False,
        )
        .astype(int)
    )

    ranked["risk_priority"] = np.select(
        [
            ranked["risk_rank"] == 1,
            ranked["risk_rank"] <= 3,
        ],
        [
            "PRIORITY_1",
            "PRIORITY_2",
        ],
        default="STANDARD",
    )

    return ranked.sort_values(
        [
            "risk_rank",
            group_column,
        ],
        kind="stable",
    ).reset_index(
        drop=True
    )


# ============================================================
# RISK SUMMARY
# ============================================================

def generate_risk_summary(
    results: pd.DataFrame,
) -> dict:
    """Generate an overall risk distribution summary."""

    required = [
        "risk_score",
        "risk_category",
        "dominant_risk_indicator",
    ]

    missing = [
        column
        for column in required
        if column not in results.columns
    ]

    if missing:
        raise ValueError(
            f"Missing risk result columns: {missing}"
        )

    category_counts = (
        results["risk_category"]
        .astype(str)
        .value_counts()
        .to_dict()
    )

    dominant_counts = (
        results["dominant_risk_indicator"]
        .value_counts()
        .to_dict()
    )

    return {
        "report_name": (
            "INFRAWISE Infrastructure Risk Summary"
        ),

        "generated_at": utc_timestamp(),

        "total_records": int(
            len(results)
        ),

        "mean_risk_score": safe_float(
            results["risk_score"].mean()
        ),

        "maximum_risk_score": safe_float(
            results["risk_score"].max()
        ),

        "minimum_risk_score": safe_float(
            results["risk_score"].min()
        ),

        "risk_category_distribution": {
            str(key): int(value)
            for key, value in category_counts.items()
        },

        "dominant_indicator_distribution": {
            str(key): int(value)
            for key, value in dominant_counts.items()
        },

        "methodology": (
            "Weighted maximum normalization across supplied rows."
        ),

        "calibration_status": (
            "NOT_CALIBRATED"
        ),

        "limitations": [
            (
                "Scores are relative to the input comparison population."
            ),
            (
                "Changing the input population can change normalized scores."
            ),
            (
                "Indicator weights are provisional and not empirically calibrated."
            ),
            (
                "The score is not a probability of failure."
            ),
            (
                "Risk categories are prioritization bands, not regulatory standards."
            ),
        ],
    }


# ============================================================
# EXPORT
# ============================================================

def export_risk_results(
    results: pd.DataFrame,
    output_dir: Path,
) -> dict:
    """Export risk scores, rankings and summary."""

    output_dir = Path(
        output_dir
    )

    output_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    ranked = rank_risk_records(
        results
    )

    summary = generate_risk_summary(
        results
    )

    score_path = (
        output_dir
        / "infrastructure_risk_scores.csv"
    )

    ranking_path = (
        output_dir
        / "infrastructure_risk_ranking.csv"
    )

    summary_path = (
        output_dir
        / "infrastructure_risk_summary.json"
    )

    exports = [
        (
            results,
            score_path,
        ),
        (
            ranked,
            ranking_path,
        ),
    ]

    for dataframe, output_path in exports:

        temporary_path = output_path.with_name(
            output_path.name + ".tmp"
        )

        dataframe.to_csv(
            temporary_path,
            index=False,
        )

        temporary_path.replace(
            output_path
        )

    temporary_json = summary_path.with_name(
        summary_path.name + ".tmp"
    )

    with temporary_json.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            summary,
            file,
            indent=4,
            ensure_ascii=False,
            default=str,
        )

    temporary_json.replace(
        summary_path
    )

    return {
        "scores": str(score_path),
        "ranking": str(ranking_path),
        "summary": str(summary_path),
    }


# ============================================================
# DEMONSTRATION
# ============================================================

def run_demo() -> None:
    """Run the risk engine using illustrative synthetic indicators."""

    sample = pd.DataFrame({
        "region": [
            "Region A",
            "Region B",
            "Region C",
        ],

        "outage_frequency": [
            2,
            5,
            9,
        ],

        "outage_duration": [
            1,
            4,
            8,
        ],

        "demand_pressure": [
            30,
            60,
            90,
        ],

        "generation_shortfall": [
            5,
            20,
            40,
        ],

        "renewable_variability": [
            2,
            5,
            10,
        ],
    })

    results = calculate_risk_score(
        sample
    )

    ranked = rank_risk_records(
        results
    )

    print(
        "\nINFRAWISE INFRASTRUCTURE RISK ENGINE"
    )

    print(
        "=" * 75
    )

    print(
        ranked[
            [
                "region",
                "risk_score",
                "risk_category",
                "risk_rank",
                "dominant_risk_indicator",
            ]
        ].to_string(index=False)
    )

    print(
        "\nRISK WEIGHTS"
    )

    for indicator, weight in RISK_WEIGHTS.items():

        print(
            f"{indicator:<28} {weight:.0%}"
        )

    summary = generate_risk_summary(
        results
    )

    print(
        "\nRISK SUMMARY"
    )

    print(
        json.dumps(
            summary,
            indent=4,
        )
    )

    print(
        "\nSynthetic indicators were used."
    )

    print(
        "Scores are not measured grid performance "
        "or calibrated failure probabilities."
    )


# ============================================================
# EXECUTION
# ============================================================

if __name__ == "__main__":
    run_demo()
