
"""
INFRAWISE — Automated Alert Engine
===================================

Rule-based monitoring for electricity infrastructure.

Features:
- Configurable alert thresholds
- Demand and generation pressure monitoring
- Generation shortfall detection
- Outage frequency and duration alerts
- Infrastructure risk alerts
- Severity classification
- Alert summaries and regional prioritisation

IMPORTANT:
Thresholds are configurable and must be calibrated against
verified operational data.

This engine generates analytical alerts, not live grid
protection or dispatch commands.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


# ============================================================
# CONFIGURATION
# ============================================================

REQUIRED_COLUMNS = [
    "region",
    "outage_frequency",
    "outage_duration_minutes",
    "demand_mw",
    "available_generation_mw",
    "risk_score",
]

DEFAULT_THRESHOLDS = {
    "high_outage_frequency": 5,
    "high_outage_duration_minutes": 120,
    "demand_pressure_percent": 90,
    "generation_shortfall_percent": 10,
    "critical_risk_score": 80,
}

ALERT_COLUMNS = [
    "region",
    "alert_type",
    "severity",
    "message",
    "observed_value",
    "threshold_value",
]


# ============================================================
# VALIDATION
# ============================================================

def validate_monitoring_data(
    df: pd.DataFrame,
) -> None:
    """Validate infrastructure monitoring records."""

    if not isinstance(df, pd.DataFrame):
        raise TypeError(
            "Monitoring data must be a pandas DataFrame."
        )

    if df.empty:
        raise ValueError(
            "Monitoring dataset is empty."
        )

    missing = [
        column
        for column in REQUIRED_COLUMNS
        if column not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing required columns: {missing}"
        )

    if df["region"].isna().any():
        raise ValueError(
            "Region cannot contain missing values."
        )

    if (
        df["region"]
        .astype(str)
        .str.strip()
        .eq("")
        .any()
    ):
        raise ValueError(
            "Region cannot contain empty strings."
        )

    numeric_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column != "region"
    ]

    for column in numeric_columns:

        values = pd.to_numeric(
            df[column],
            errors="coerce",
        )

        if values.isna().any():
            raise ValueError(
                f"Invalid or missing values in {column}."
            )

        if not np.isfinite(values.to_numpy()).all():
            raise ValueError(
                f"Non-finite values in {column}."
            )

        if (values < 0).any():
            raise ValueError(
                f"Negative values in {column}."
            )

    if (df["risk_score"] > 100).any():
        raise ValueError(
            "Risk score must not exceed 100."
        )


# ============================================================
# THRESHOLD VALIDATION
# ============================================================

def validate_thresholds(
    thresholds: dict | None = None,
) -> dict:
    """Validate and return effective alert thresholds."""

    limits = DEFAULT_THRESHOLDS.copy()

    if thresholds is not None:

        if not isinstance(thresholds, dict):
            raise TypeError(
                "Thresholds must be provided as a dictionary."
            )

        unknown = set(thresholds) - set(limits)

        if unknown:
            raise ValueError(
                f"Unknown threshold keys: {sorted(unknown)}"
            )

        limits.update(thresholds)

    for key, value in limits.items():

        if isinstance(value, bool):
            raise ValueError(
                f"Threshold {key} must be numeric, not boolean."
            )

        if not isinstance(
            value,
            (int, float, np.integer, np.floating),
        ):
            raise ValueError(
                f"Threshold {key} must be numeric."
            )

        if not np.isfinite(value) or value < 0:
            raise ValueError(
                f"Threshold {key} must be finite and non-negative."
            )

    if limits["demand_pressure_percent"] > 1000:
        raise ValueError(
            "Demand pressure threshold is outside the supported range."
        )

    if limits["generation_shortfall_percent"] > 100:
        raise ValueError(
            "Generation shortfall threshold cannot exceed 100%."
        )

    if limits["critical_risk_score"] > 100:
        raise ValueError(
            "Critical risk score cannot exceed 100."
        )

    return limits


# ============================================================
# ALERT GENERATION
# ============================================================

def generate_alerts(
    df: pd.DataFrame,
    thresholds: dict | None = None,
) -> pd.DataFrame:
    """
    Generate rule-based infrastructure alerts.

    Parameters
    ----------
    df:
        Monitoring DataFrame containing the required columns.

    thresholds:
        Optional dictionary overriding default thresholds.

    Returns
    -------
    pd.DataFrame
        Structured alert records.
    """

    validate_monitoring_data(df)

    limits = validate_thresholds(thresholds)

    # Work on a copy. Never mutate the caller's DataFrame.
    data = df.copy()

    numeric_columns = [
        column
        for column in REQUIRED_COLUMNS
        if column != "region"
    ]

    for column in numeric_columns:
        data[column] = pd.to_numeric(
            data[column],
            errors="raise",
        )

    data["region"] = (
        data["region"]
        .astype(str)
        .str.strip()
    )

    alerts = []

    def add_alert(
        region,
        alert_type,
        severity,
        message,
        observed,
        threshold,
    ):
        alerts.append({
            "region": region,
            "alert_type": alert_type,
            "severity": severity,
            "message": message,
            "observed_value": (
                float(observed)
                if observed is not None
                else None
            ),
            "threshold_value": float(threshold),
        })

    for _, row in data.iterrows():

        region = row["region"]

        outage_frequency = float(
            row["outage_frequency"]
        )

        outage_duration = float(
            row["outage_duration_minutes"]
        )

        demand = float(
            row["demand_mw"]
        )

        available_generation = float(
            row["available_generation_mw"]
        )

        risk_score = float(
            row["risk_score"]
        )

        # ----------------------------------------------------
        # OUTAGE FREQUENCY
        # ----------------------------------------------------

        if (
            outage_frequency
            >= limits["high_outage_frequency"]
        ):

            add_alert(
                region,
                "OUTAGE_FREQUENCY",
                "HIGH",
                (
                    "Outage frequency exceeded "
                    "the configured threshold."
                ),
                outage_frequency,
                limits["high_outage_frequency"],
            )

        # ----------------------------------------------------
        # OUTAGE DURATION
        # ----------------------------------------------------

        if (
            outage_duration
            >= limits["high_outage_duration_minutes"]
        ):

            add_alert(
                region,
                "OUTAGE_DURATION",
                "HIGH",
                (
                    "Outage duration exceeded "
                    "the configured threshold."
                ),
                outage_duration,
                limits["high_outage_duration_minutes"],
            )

        # ----------------------------------------------------
        # DEMAND PRESSURE
        # ----------------------------------------------------

        if demand > 0:

            if available_generation <= 0:

                # Pressure is mathematically undefined/infinite.
                # Store None rather than writing infinity to reports.
                add_alert(
                    region,
                    "DEMAND_PRESSURE",
                    "CRITICAL",
                    (
                        "Demand is positive but no available "
                        "generation has been reported."
                    ),
                    None,
                    limits["demand_pressure_percent"],
                )

            else:

                demand_pressure = (
                    demand
                    / available_generation
                    * 100
                )

                if (
                    demand_pressure
                    >= limits["demand_pressure_percent"]
                ):

                    severity = (
                        "CRITICAL"
                        if demand_pressure >= 100
                        else "HIGH"
                    )

                    add_alert(
                        region,
                        "DEMAND_PRESSURE",
                        severity,
                        (
                            "Demand is high relative "
                            "to available generation."
                        ),
                        demand_pressure,
                        limits["demand_pressure_percent"],
                    )

            # ------------------------------------------------
            # GENERATION SHORTFALL
            # ------------------------------------------------

            shortfall = max(
                0.0,
                (
                    demand
                    - available_generation
                )
                / demand
                * 100,
            )

            if (
                shortfall
                >= limits["generation_shortfall_percent"]
            ):

                add_alert(
                    region,
                    "GENERATION_SHORTFALL",
                    "CRITICAL",
                    (
                        "Available generation is below "
                        "reported demand."
                    ),
                    shortfall,
                    limits["generation_shortfall_percent"],
                )

        # ----------------------------------------------------
        # INFRASTRUCTURE RISK
        # ----------------------------------------------------

        if (
            risk_score
            >= limits["critical_risk_score"]
        ):

            add_alert(
                region,
                "INFRASTRUCTURE_RISK",
                "CRITICAL",
                (
                    "Infrastructure risk score exceeded "
                    "the configured threshold."
                ),
                risk_score,
                limits["critical_risk_score"],
            )

    return pd.DataFrame(
        alerts,
        columns=ALERT_COLUMNS,
    )


# ============================================================
# ALERT SUMMARY
# ============================================================

def get_alert_summary(
    alerts: pd.DataFrame,
) -> dict:
    """Generate a structured summary of alert records."""

    if not isinstance(alerts, pd.DataFrame):
        raise TypeError(
            "Alerts must be a pandas DataFrame."
        )

    if alerts.empty:

        return {
            "total_alerts": 0,
            "critical_alerts": 0,
            "high_alerts": 0,
            "medium_alerts": 0,
            "low_alerts": 0,
            "affected_regions": 0,
            "status": "NO_ALERTS",
            "alert_type_counts": {},
            "severity_counts": {},
        }

    missing = [
        column
        for column in ALERT_COLUMNS
        if column not in alerts.columns
    ]

    if missing:
        raise ValueError(
            f"Alert data is missing columns: {missing}"
        )

    severity_counts = (
        alerts["severity"]
        .value_counts()
        .to_dict()
    )

    alert_type_counts = (
        alerts["alert_type"]
        .value_counts()
        .to_dict()
    )

    critical = int(
        severity_counts.get("CRITICAL", 0)
    )

    high = int(
        severity_counts.get("HIGH", 0)
    )

    medium = int(
        severity_counts.get("MEDIUM", 0)
    )

    low = int(
        severity_counts.get("LOW", 0)
    )

    affected_regions = int(
        alerts["region"].nunique()
    )

    return {
        "total_alerts": int(len(alerts)),
        "critical_alerts": critical,
        "high_alerts": high,
        "medium_alerts": medium,
        "low_alerts": low,
        "affected_regions": affected_regions,
        "status": (
            "CRITICAL"
            if critical > 0
            else "WARNING"
            if high > 0
            else "NORMAL"
        ),
        "alert_type_counts": {
            str(key): int(value)
            for key, value in alert_type_counts.items()
        },
        "severity_counts": {
            str(key): int(value)
            for key, value in severity_counts.items()
        },
    }


# ============================================================
# REGIONAL PRIORITISATION
# ============================================================

def get_regional_alert_priority(
    alerts: pd.DataFrame,
) -> pd.DataFrame:
    """
    Rank regions using alert severity counts.

    This is an operational prioritisation aid, not a calibrated
    measure of outage probability or expected financial loss.
    """

    columns = [
        "region",
        "total_alerts",
        "critical_alerts",
        "high_alerts",
        "medium_alerts",
        "priority_score",
        "priority_class",
    ]

    if alerts.empty:
        return pd.DataFrame(columns=columns)

    summary = (
        alerts
        .groupby("region")
        .agg(
            total_alerts=("alert_type", "count"),
            critical_alerts=(
                "severity",
                lambda values: (values == "CRITICAL").sum(),
            ),
            high_alerts=(
                "severity",
                lambda values: (values == "HIGH").sum(),
            ),
            medium_alerts=(
                "severity",
                lambda values: (values == "MEDIUM").sum(),
            ),
        )
        .reset_index()
    )

    summary["priority_score"] = (
        summary["critical_alerts"] * 100
        + summary["high_alerts"] * 50
        + summary["medium_alerts"] * 20
        + summary["total_alerts"] * 5
    )

    summary["priority_class"] = np.select(
        [
            summary["critical_alerts"] > 0,
            summary["high_alerts"] > 0,
            summary["medium_alerts"] > 0,
        ],
        [
            "CRITICAL",
            "HIGH",
            "MEDIUM",
        ],
        default="LOW",
    )

    return (
        summary[columns]
        .sort_values(
            ["priority_score", "total_alerts"],
            ascending=[False, False],
        )
        .reset_index(drop=True)
    )


# ============================================================
# DISPLAY REPORT
# ============================================================

def display_alert_report(
    alerts: pd.DataFrame,
) -> None:
    """Print a readable alert summary."""

    print("\nINFRAWISE — AUTOMATED ALERT REPORT")
    print("=" * 70)

    if alerts.empty:
        print(
            "No configured alert conditions were triggered."
        )
        return

    summary = get_alert_summary(alerts)

    print(
        f"Total alerts: {summary['total_alerts']}"
    )

    print(
        f"Affected regions: {summary['affected_regions']}"
    )

    print(
        f"Overall status: {summary['status']}"
    )

    print("\nSeverity summary:")

    print(
        alerts["severity"]
        .value_counts()
        .to_string()
    )

    print("\nRegional priority:")

    print(
        get_regional_alert_priority(
            alerts
        ).to_string(index=False)
    )

    print("\nAlert details:")

    print(
        alerts.to_string(index=False)
    )


# ============================================================
# DEMONSTRATION
# ============================================================

def run_demo() -> None:
    """Run the alert engine with synthetic monitoring data."""

    sample = pd.DataFrame({
        "region": [
            "North",
            "South",
            "West",
        ],

        "outage_frequency": [
            2,
            7,
            3,
        ],

        "outage_duration_minutes": [
            45,
            180,
            60,
        ],

        "demand_mw": [
            8000,
            9500,
            6000,
        ],

        "available_generation_mw": [
            9000,
            8500,
            6500,
        ],

        "risk_score": [
            35,
            88,
            52,
        ],
    })

    alerts = generate_alerts(sample)

    display_alert_report(alerts)

    print("\nSynthetic demonstration completed.")

    print(
        "Alerts are rule-based, not live grid notifications."
    )


# ============================================================
# ENTRY POINT
# ============================================================

if __name__ == "__main__":
    run_demo()
