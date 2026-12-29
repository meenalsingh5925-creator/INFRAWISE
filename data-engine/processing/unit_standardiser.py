
"""
INFRAWISE — Electricity Unit Standardisation Engine

Converts supported electricity measurement units
into consistent base units.
"""

from typing import Optional


UNIT_CONVERSIONS = {
    # Power → MW
    "kw": ("power", 0.001, "MW"),
    "mw": ("power", 1.0, "MW"),
    "gw": ("power", 1000.0, "MW"),

    # Energy → MWh
    "kwh": ("energy", 0.001, "MWh"),
    "mwh": ("energy", 1.0, "MWh"),
    "gwh": ("energy", 1000.0, "MWh"),
    "twh": ("energy", 1_000_000.0, "MWh"),
}


def standardise_unit(
    value: float,
    unit: str,
    target_unit: Optional[str] = None,
) -> dict:
    """
    Convert a measurement into a standard unit.

    Power measurements are standardised to MW.
    Energy measurements are standardised to MWh.
    """

    source = unit.strip().lower()

    if source not in UNIT_CONVERSIONS:
        raise ValueError(f"Unsupported unit: {unit}")

    category, factor, base_unit = UNIT_CONVERSIONS[source]

    if target_unit is None:
        target = base_unit
    else:
        target = target_unit.strip().upper()

    target_key = target.lower()

    if target_key not in UNIT_CONVERSIONS:
        raise ValueError(f"Unsupported target unit: {target_unit}")

    target_category, target_factor, _ = UNIT_CONVERSIONS[target_key]

    if category != target_category:
        raise ValueError(
            f"Cannot convert {category} into {target_category}"
        )

    standard_value = value * factor / target_factor

    return {
        "original_value": value,
        "original_unit": unit,
        "standardised_value": standard_value,
        "standardised_unit": target.upper(),
        "measurement_type": category,
    }


if __name__ == "__main__":
    print("\nINFRAWISE | UNIT STANDARDISATION")
    print("=" * 45)

    examples = [
        (5000, "kW"),
        (2.5, "GW"),
        (1500, "GWh"),
        (2, "TWh"),
    ]

    for value, unit in examples:
        result = standardise_unit(value, unit)

        print(
            f"{value} {unit}  →  "
            f"{result['standardised_value']:,.3f} "
            f"{result['standardised_unit']}"
        )

    print("\nUNIT STANDARDISATION COMPLETED")
