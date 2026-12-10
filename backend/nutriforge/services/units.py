"""Unit conversions.

Mass units convert exactly. Volume and count measures (cup, tablespoon, 'large', 'slice') are
only convertible through a food-specific portion with a USDA- or user-supplied gram weight;
NutriForge never assumes a density.
"""
from __future__ import annotations

MASS_G = {
    "g": 1.0, "gram": 1.0, "grams": 1.0,
    "kg": 1000.0, "kilogram": 1000.0,
    "mg": 0.001, "ug": 1e-6, "mcg": 1e-6, "µg": 1e-6,
    "oz": 28.349523125, "ounce": 28.349523125,
    "lb": 453.59237, "pound": 453.59237,
}

# FDC nutrient.unit_name -> normalised symbol
FDC_UNIT = {"G": "g", "MG": "mg", "UG": "ug", "KCAL": "kcal", "KJ": "kJ", "kJ": "kJ", "IU": "IU",
            "MG_ATE": "mg", "MG_GAE": "mg", "UMOL_TE": "umol", "SP_GR": "sp_gr", "PH": "pH"}

_NUTRIENT_SCALE = {"g": 1.0, "mg": 1e-3, "ug": 1e-6}


class UnitError(ValueError):
    pass


def normalise_fdc_unit(u: str) -> str:
    return FDC_UNIT.get(u, FDC_UNIT.get(u.upper(), u))


def mass_to_grams(quantity: float, unit: str) -> float:
    u = unit.strip().lower()
    if u not in MASS_G:
        raise UnitError(f"'{unit}' is not a mass unit")
    if quantity < 0:
        raise UnitError("quantity must be non-negative")
    return quantity * MASS_G[u]


def convert_nutrient_amount(value: float, from_unit: str, to_unit: str, nutrient_key: str | None = None) -> float:
    """Convert a nutrient amount between units. Raises UnitError when no exact conversion exists."""
    if from_unit == to_unit:
        return value
    if from_unit in _NUTRIENT_SCALE and to_unit in _NUTRIENT_SCALE:
        return value * _NUTRIENT_SCALE[from_unit] / _NUTRIENT_SCALE[to_unit]
    if {from_unit, to_unit} == {"kcal", "kJ"}:
        return value * 4.184 if from_unit == "kcal" else value / 4.184
    if nutrient_key == "vitamin_d" and from_unit == "IU" and to_unit in _NUTRIENT_SCALE:
        return convert_nutrient_amount(value * 0.025, "ug", to_unit)
    if nutrient_key == "vitamin_d" and to_unit == "IU" and from_unit in _NUTRIENT_SCALE:
        return convert_nutrient_amount(value, from_unit, "ug") / 0.025
    raise UnitError(f"no exact conversion from {from_unit} to {to_unit} for {nutrient_key or 'nutrient'}")


def scale_per_100g(value_per_100g: float | None, grams: float) -> float | None:
    """Scale a per-100 g value to an amount. Unknown stays unknown (None), never 0."""
    if value_per_100g is None:
        return None
    return value_per_100g * grams / 100.0
