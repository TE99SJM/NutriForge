"""Dietary Reference Intakes (DRIs) transcribed from the NASEM summary tables.

Source: National Academies of Sciences, Engineering, and Medicine (2019). Dietary Reference
Intakes for Sodium and Potassium, Appendix J: Dietary Reference Intakes Summary Tables.
https://www.nationalacademies.org/read/25353/chapter/28  (doi:10.17226/25353)

Values are general-population reference values, not personalised prescriptions. Infants are
intentionally excluded in v0.1 (NutriForge does not plan infant feeding).

All values are stored in the canonical unit of the nutrient (catalog.py), so table values
published in other units are converted here (e.g. copper ug -> mg, chloride g -> mg).
"""
from __future__ import annotations

from dataclasses import dataclass

LIFE_STAGES: list[tuple[str, str]] = [
    ("child_1_3", "Children 1-3 y"), ("child_4_8", "Children 4-8 y"),
    ("male_9_13", "Males 9-13 y"), ("male_14_18", "Males 14-18 y"), ("male_19_30", "Males 19-30 y"),
    ("male_31_50", "Males 31-50 y"), ("male_51_70", "Males 51-70 y"), ("male_71_plus", "Males >70 y"),
    ("female_9_13", "Females 9-13 y"), ("female_14_18", "Females 14-18 y"), ("female_19_30", "Females 19-30 y"),
    ("female_31_50", "Females 31-50 y"), ("female_51_70", "Females 51-70 y"), ("female_71_plus", "Females >70 y"),
    ("pregnancy_14_18", "Pregnancy 14-18 y"), ("pregnancy_19_30", "Pregnancy 19-30 y"),
    ("pregnancy_31_50", "Pregnancy 31-50 y"),
    ("lactation_14_18", "Lactation 14-18 y"), ("lactation_19_30", "Lactation 19-30 y"),
    ("lactation_31_50", "Lactation 31-50 y"),
]
STAGE_KEYS = [k for k, _ in LIFE_STAGES]

# Recommended intakes (RDA or AI) in table order of STAGE_KEYS: (kind, unit, factor, values)
# kind 'RDA' or 'AI' as marked in the source tables (AIs carry an asterisk there).
_RI: dict[str, tuple[str, str, float, list[float]]] = {
    "vitamin_a_rae": ("RDA", "ug", 1, [300, 400, 600, 900, 900, 900, 900, 900, 600, 700, 700, 700, 700, 700, 750, 770, 770, 1200, 1300, 1300]),
    "vitamin_c": ("RDA", "mg", 1, [15, 25, 45, 75, 90, 90, 90, 90, 45, 65, 75, 75, 75, 75, 80, 85, 85, 115, 120, 120]),
    "vitamin_d": ("RDA", "ug", 1, [15, 15, 15, 15, 15, 15, 15, 20, 15, 15, 15, 15, 15, 20, 15, 15, 15, 15, 15, 15]),
    "vitamin_e": ("RDA", "mg", 1, [6, 7, 11, 15, 15, 15, 15, 15, 11, 15, 15, 15, 15, 15, 15, 15, 15, 19, 19, 19]),
    "vitamin_k": ("AI", "ug", 1, [30, 55, 60, 75, 120, 120, 120, 120, 60, 75, 90, 90, 90, 90, 75, 90, 90, 75, 90, 90]),
    "thiamin": ("RDA", "mg", 1, [0.5, 0.6, 0.9, 1.2, 1.2, 1.2, 1.2, 1.2, 0.9, 1.0, 1.1, 1.1, 1.1, 1.1, 1.4, 1.4, 1.4, 1.4, 1.4, 1.4]),
    "riboflavin": ("RDA", "mg", 1, [0.5, 0.6, 0.9, 1.3, 1.3, 1.3, 1.3, 1.3, 0.9, 1.0, 1.1, 1.1, 1.1, 1.1, 1.4, 1.4, 1.4, 1.6, 1.6, 1.6]),
    "niacin": ("RDA", "mg", 1, [6, 8, 12, 16, 16, 16, 16, 16, 12, 14, 14, 14, 14, 14, 18, 18, 18, 17, 17, 17]),
    "vitamin_b6": ("RDA", "mg", 1, [0.5, 0.6, 1.0, 1.3, 1.3, 1.3, 1.7, 1.7, 1.0, 1.2, 1.3, 1.3, 1.5, 1.5, 1.9, 1.9, 1.9, 2.0, 2.0, 2.0]),
    "folate_dfe": ("RDA", "ug", 1, [150, 200, 300, 400, 400, 400, 400, 400, 300, 400, 400, 400, 400, 400, 600, 600, 600, 500, 500, 500]),
    "vitamin_b12": ("RDA", "ug", 1, [0.9, 1.2, 1.8, 2.4, 2.4, 2.4, 2.4, 2.4, 1.8, 2.4, 2.4, 2.4, 2.4, 2.4, 2.6, 2.6, 2.6, 2.8, 2.8, 2.8]),
    "pantothenic_acid": ("AI", "mg", 1, [2, 3, 4, 5, 5, 5, 5, 5, 4, 5, 5, 5, 5, 5, 6, 6, 6, 7, 7, 7]),
    "biotin": ("AI", "ug", 1, [8, 12, 20, 25, 30, 30, 30, 30, 20, 25, 30, 30, 30, 30, 30, 30, 30, 35, 35, 35]),
    "choline": ("AI", "mg", 1, [200, 250, 375, 550, 550, 550, 550, 550, 375, 400, 425, 425, 425, 425, 450, 450, 450, 550, 550, 550]),
    "calcium": ("RDA", "mg", 1, [700, 1000, 1300, 1300, 1000, 1000, 1000, 1200, 1300, 1300, 1000, 1000, 1200, 1200, 1300, 1000, 1000, 1300, 1000, 1000]),
    "chromium": ("AI", "ug", 1, [11, 15, 25, 35, 35, 35, 30, 30, 21, 24, 25, 25, 20, 20, 29, 30, 30, 44, 45, 45]),
    "copper": ("RDA", "mg", 0.001, [340, 440, 700, 890, 900, 900, 900, 900, 700, 890, 900, 900, 900, 900, 1000, 1000, 1000, 1300, 1300, 1300]),
    "iodine": ("RDA", "ug", 1, [90, 90, 120, 150, 150, 150, 150, 150, 120, 150, 150, 150, 150, 150, 220, 220, 220, 290, 290, 290]),
    "iron": ("RDA", "mg", 1, [7, 10, 8, 11, 8, 8, 8, 8, 8, 15, 18, 18, 8, 8, 27, 27, 27, 10, 9, 9]),
    "magnesium": ("RDA", "mg", 1, [80, 130, 240, 410, 400, 420, 420, 420, 240, 360, 310, 320, 320, 320, 400, 350, 360, 360, 310, 320]),
    "manganese": ("AI", "mg", 1, [1.2, 1.5, 1.9, 2.2, 2.3, 2.3, 2.3, 2.3, 1.6, 1.6, 1.8, 1.8, 1.8, 1.8, 2.0, 2.0, 2.0, 2.6, 2.6, 2.6]),
    "molybdenum": ("RDA", "ug", 1, [17, 22, 34, 43, 45, 45, 45, 45, 34, 43, 45, 45, 45, 45, 50, 50, 50, 50, 50, 50]),
    "phosphorus": ("RDA", "mg", 1, [460, 500, 1250, 1250, 700, 700, 700, 700, 1250, 1250, 700, 700, 700, 700, 1250, 700, 700, 1250, 700, 700]),
    "selenium": ("RDA", "ug", 1, [20, 30, 40, 55, 55, 55, 55, 55, 40, 55, 55, 55, 55, 55, 60, 60, 60, 70, 70, 70]),
    "zinc": ("RDA", "mg", 1, [3, 5, 8, 11, 11, 11, 11, 11, 8, 9, 8, 8, 8, 8, 12, 11, 11, 13, 12, 12]),
    "potassium": ("AI", "mg", 1, [2000, 2300, 2500, 3000, 3400, 3400, 3400, 3400, 2300, 2300, 2600, 2600, 2600, 2600, 2600, 2900, 2900, 2500, 2800, 2800]),
    "sodium": ("AI", "mg", 1, [800, 1000, 1200, 1500, 1500, 1500, 1500, 1500, 1200, 1500, 1500, 1500, 1500, 1500, 1500, 1500, 1500, 1500, 1500, 1500]),
    "chloride": ("AI", "mg", 1000, [1.5, 1.9, 2.3, 2.3, 2.3, 2.3, 2.0, 1.8, 2.3, 2.3, 2.3, 2.3, 2.0, 1.8, 2.3, 2.3, 2.3, 2.3, 2.3, 2.3]),
    "carbohydrate": ("RDA", "g", 1, [130] * 14 + [175] * 3 + [210] * 3),
    "fiber": ("AI", "g", 1, [19, 25, 31, 38, 38, 38, 30, 30, 26, 26, 25, 25, 21, 21, 28, 28, 28, 29, 29, 29]),
    "omega6_la": ("AI", "g", 1, [7, 10, 12, 16, 17, 17, 14, 14, 10, 11, 12, 12, 11, 11, 13, 13, 13, 13, 13, 13]),
    "omega3_ala": ("AI", "g", 1, [0.7, 0.9, 1.2, 1.6, 1.6, 1.6, 1.6, 1.6, 1.0, 1.1, 1.1, 1.1, 1.1, 1.1, 1.4, 1.4, 1.4, 1.3, 1.3, 1.3]),
    "protein": ("RDA", "g", 1, [13, 19, 34, 52, 56, 56, 56, 56, 34, 46, 46, 46, 46, 46, 71, 71, 71, 71, 71, 71]),
}

# Tolerable Upper Intake Levels: (unit, factor, scope, values). Scope explains what intake the UL
# covers. Only scope == 'total' may be enforced against total food intake.
_UL: dict[str, tuple[str, float, str, list[float]]] = {
    "retinol": ("ug", 1, "preformed_only", [600, 900, 1700, 2800, 3000, 3000, 3000, 3000, 1700, 2800, 3000, 3000, 3000, 3000, 2800, 3000, 3000, 2800, 3000, 3000]),
    "vitamin_c": ("mg", 1, "total", [400, 650, 1200, 1800, 2000, 2000, 2000, 2000, 1200, 1800, 2000, 2000, 2000, 2000, 1800, 2000, 2000, 1800, 2000, 2000]),
    "vitamin_d": ("ug", 1, "total", [63, 75] + [100] * 18),
    "vitamin_e": ("mg", 1, "synthetic_only", [200, 300, 600, 800, 1000, 1000, 1000, 1000, 600, 800, 1000, 1000, 1000, 1000, 800, 1000, 1000, 800, 1000, 1000]),
    "niacin": ("mg", 1, "synthetic_only", [10, 15, 20, 30, 35, 35, 35, 35, 20, 30, 35, 35, 35, 35, 30, 35, 35, 30, 35, 35]),
    "vitamin_b6": ("mg", 1, "total", [30, 40, 60, 80, 100, 100, 100, 100, 60, 80, 100, 100, 100, 100, 80, 100, 100, 80, 100, 100]),
    "folate_dfe": ("ug", 1, "synthetic_only", [300, 400, 600, 800, 1000, 1000, 1000, 1000, 600, 800, 1000, 1000, 1000, 1000, 800, 1000, 1000, 800, 1000, 1000]),
    "choline": ("mg", 1000, "total", [1.0, 1.0, 2.0, 3.0, 3.5, 3.5, 3.5, 3.5, 2.0, 3.0, 3.5, 3.5, 3.5, 3.5, 3.0, 3.5, 3.5, 3.0, 3.5, 3.5]),
    "calcium": ("mg", 1, "total", [2500, 2500, 3000, 3000, 2500, 2500, 2000, 2000, 3000, 3000, 2500, 2500, 2000, 2000, 3000, 2500, 2500, 3000, 2500, 2500]),
    "copper": ("mg", 0.001, "total", [1000, 3000, 5000, 8000, 10000, 10000, 10000, 10000, 5000, 8000, 10000, 10000, 10000, 10000, 8000, 10000, 10000, 8000, 10000, 10000]),
    "iodine": ("ug", 1, "total", [200, 300, 600, 900, 1100, 1100, 1100, 1100, 600, 900, 1100, 1100, 1100, 1100, 900, 1100, 1100, 900, 1100, 1100]),
    "iron": ("mg", 1, "total", [40, 40, 40, 45, 45, 45, 45, 45, 40, 45, 45, 45, 45, 45, 45, 45, 45, 45, 45, 45]),
    "magnesium": ("mg", 1, "supplemental_only", [65, 110, 350, 350, 350, 350, 350, 350, 350, 350, 350, 350, 350, 350, 350, 350, 350, 350, 350, 350]),
    "manganese": ("mg", 1, "total", [2, 3, 6, 9, 11, 11, 11, 11, 6, 9, 11, 11, 11, 11, 9, 11, 11, 9, 11, 11]),
    "molybdenum": ("ug", 1, "total", [300, 600, 1100, 1700, 2000, 2000, 2000, 2000, 1100, 1700, 2000, 2000, 2000, 2000, 1700, 2000, 2000, 1700, 2000, 2000]),
    "phosphorus": ("mg", 1000, "total", [3, 3, 4, 4, 4, 4, 4, 3, 4, 4, 4, 4, 4, 3, 3.5, 3.5, 3.5, 4, 4, 4]),
    "selenium": ("ug", 1, "total", [90, 150, 280, 400, 400, 400, 400, 400, 280, 400, 400, 400, 400, 400, 400, 400, 400, 400, 400, 400]),
    "zinc": ("mg", 1, "total", [7, 12, 23, 34, 40, 40, 40, 40, 23, 34, 40, 40, 40, 40, 34, 40, 40, 34, 40, 40]),
    "chloride": ("mg", 1000, "total", [2.3, 2.9, 3.4, 3.6, 3.6, 3.6, 3.6, 3.6, 3.4, 3.6, 3.6, 3.6, 3.6, 3.6, 3.6, 3.6, 3.6, 3.6, 3.6, 3.6]),
}

# Sodium Chronic Disease Risk Reduction intake ("reduce intakes if above"), mg/day
_SODIUM_CDRR = [1200, 1500, 1800, 2300, 2300, 2300, 2300, 2300, 1800, 2300, 2300, 2300, 2300, 2300, 2300, 2300, 2300, 2300, 2300, 2300]

# Acceptable Macronutrient Distribution Ranges (% of energy), by age band
AMDR = {
    "child_1_3": {"fat": (30, 40), "carbohydrate": (45, 65), "protein": (5, 20), "omega6_la": (5, 10), "omega3_ala": (0.6, 1.2)},
    "child_4_18": {"fat": (25, 35), "carbohydrate": (45, 65), "protein": (10, 30), "omega6_la": (5, 10), "omega3_ala": (0.6, 1.2)},
    "adult": {"fat": (20, 35), "carbohydrate": (45, 65), "protein": (10, 35), "omega6_la": (5, 10), "omega3_ala": (0.6, 1.2)},
}
ADDED_SUGARS_MAX_PCT_ENERGY = 25  # "limit to no more than 25% of total energy" (not a recommended intake)

UL_NOTES = {
    "preformed_only": "UL applies to preformed vitamin A (retinol) only, not carotenoids.",
    "synthetic_only": "UL applies to synthetic forms from supplements/fortified foods, not food-bound forms.",
    "supplemental_only": "UL applies to pharmacological/supplemental intake only, not food and water.",
    "total": "UL applies to total intake from food, water and supplements.",
}


def amdr_band(stage: str) -> str:
    if stage == "child_1_3":
        return "child_1_3"
    if stage in ("child_4_8", "male_9_13", "male_14_18", "female_9_13", "female_14_18",
                 "pregnancy_14_18", "lactation_14_18"):
        return "child_4_18"
    return "adult"


@dataclass(frozen=True)
class DriRow:
    life_stage: str
    nutrient_key: str
    kind: str
    value: float
    unit: str
    scope: str | None
    note: str | None


def rows() -> list[DriRow]:
    out: list[DriRow] = []
    for key, (kind, unit, factor, vals) in _RI.items():
        assert len(vals) == len(STAGE_KEYS), key
        for stage, v in zip(STAGE_KEYS, vals):
            out.append(DriRow(stage, key, kind, round(v * factor, 6), unit, None, None))
    for key, (unit, factor, scope, vals) in _UL.items():
        assert len(vals) == len(STAGE_KEYS), key
        for stage, v in zip(STAGE_KEYS, vals):
            out.append(DriRow(stage, key, "UL", round(v * factor, 6), unit, scope, UL_NOTES[scope]))
    for stage, v in zip(STAGE_KEYS, _SODIUM_CDRR):
        out.append(DriRow(stage, "sodium", "CDRR", v, "mg", None, "Reduce intakes if above this level."))
    return out
