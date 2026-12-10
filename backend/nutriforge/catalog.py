"""NutriForge canonical nutrient catalog.

Maps each tracked nutrient to USDA FoodData Central nutrient ids with an explicit, ordered
resolution rule. Every resolved value carries a provenance label so the UI and optimiser can
tell measured values from conversions, derivations, lower bounds and approximations.

Rules never invent data: if no rule can be satisfied from stored measurements, the canonical
value is absent (unknown), not zero.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

# Provenance labels (ordered from most to least direct)
MEASURED = "measured"  # the preferred FDC nutrient id was present
ALTERNATE = "alternate_id"  # an equivalent FDC id was used (e.g. Atwater energy instead of 1008)
CONVERTED = "unit_converted"  # exact definitional unit conversion (vitamin D IU -> ug)
DERIVED = "derived"  # computed from measured components with an official formula
LOWER_BOUND = "lower_bound"  # a value guaranteed not to overstate the true amount
APPROX = "approximation"  # a close surrogate (e.g. undifferentiated 18:3 used for ALA)
LABEL = "label"  # entered by the user from a product label
USER = "user"  # entered/edited by the user


@dataclass(frozen=True)
class Source:
    ids: tuple[int, ...]
    provenance: str
    combine: Callable[[list[float]], float] | None = None  # for multi-id derivations
    factor: float = 1.0
    note: str = ""


@dataclass(frozen=True)
class CanonicalNutrient:
    key: str
    name: str
    group: str  # energy | macronutrient | fatty_acid | amino_acid | vitamin | mineral | other
    unit: str  # unit of the resolved value (per 100 g)
    sources: tuple[Source, ...]
    core: bool = False  # counted in completeness_core
    parent: str | None = None  # hierarchy used to avoid double counting in scoring
    direction: str = "target"  # target | limit | range | target_and_limit | track
    order: int = 0
    notes: str = ""
    aliases: tuple[str, ...] = field(default_factory=tuple)


def _one(i: int, prov: str = MEASURED, factor: float = 1.0, note: str = "") -> Source:
    return Source((i,), prov, None, factor, note)


_C: list[CanonicalNutrient] = []


def _add(key, name, group, unit, sources, **kw):
    _C.append(CanonicalNutrient(key, name, group, unit, tuple(sources), order=len(_C), **kw))


# --- energy and macronutrients -------------------------------------------------------------
_add("energy_kcal", "Energy", "energy", "kcal",
     [_one(1008), _one(2048, ALTERNATE, note="Atwater specific factors"),
      _one(2047, ALTERNATE, note="Atwater general factors")], core=True, direction="range",
     notes="Foundation Foods often publish only Atwater energy (2047/2048). Never computed by NutriForge.")
_add("protein", "Protein", "macronutrient", "g", [_one(1003)], core=True, direction="range")
_add("fat", "Total fat", "macronutrient", "g", [_one(1004)], core=True, direction="range")
_add("carbohydrate", "Carbohydrate, by difference", "macronutrient", "g",
     [_one(1005), _one(1050, ALTERNATE, note="carbohydrate by summation")], core=True, direction="range")
_add("fiber", "Dietary fiber", "macronutrient", "g", [_one(1079)], core=True, parent="carbohydrate")
_add("total_sugars", "Total sugars", "macronutrient", "g",
     [_one(2000), _one(1063, ALTERNATE, note="Sugars, Total (NLEA)")], parent="carbohydrate", direction="limit")
_add("added_sugars", "Added sugars", "macronutrient", "g", [_one(1235)], parent="total_sugars",
     direction="limit", notes="Not published in SR Legacy or Foundation Foods; label entry only.")
_add("water", "Water", "other", "g", [_one(1051)], core=True, direction="track")
# --- fats ----------------------------------------------------------------------------------
_add("saturated_fat", "Saturated fat", "fatty_acid", "g", [_one(1258)], parent="fat", direction="limit")
_add("monounsaturated_fat", "Monounsaturated fat", "fatty_acid", "g", [_one(1292)], parent="fat")
_add("polyunsaturated_fat", "Polyunsaturated fat", "fatty_acid", "g", [_one(1293)], parent="fat")
_add("trans_fat", "Trans fat", "fatty_acid", "g", [_one(1257)], parent="fat", direction="limit")
_add("omega3_ala", "Omega-3 ALA (18:3 n-3)", "fatty_acid", "g",
     [_one(1404), _one(1270, APPROX, note="18:3 undifferentiated used as ALA")], parent="polyunsaturated_fat")
_add("omega3_epa_dha", "Omega-3 EPA + DHA", "fatty_acid", "g",
     [Source((1278, 1272), DERIVED, sum, note="EPA (20:5 n-3) + DHA (22:6 n-3)")], parent="polyunsaturated_fat")
_add("omega6_la", "Omega-6 linoleic acid (18:2 n-6)", "fatty_acid", "g",
     [_one(1316), _one(1269, APPROX, note="18:2 undifferentiated used as linoleic acid")],
     parent="polyunsaturated_fat")
_add("cholesterol", "Cholesterol", "other", "mg", [_one(1253)], direction="limit")
# --- essential amino acids -----------------------------------------------------------------
for k, n, i in [("histidine", "Histidine", 1221), ("isoleucine", "Isoleucine", 1212),
                ("leucine", "Leucine", 1213), ("lysine", "Lysine", 1214), ("methionine", "Methionine", 1215),
                ("phenylalanine", "Phenylalanine", 1217), ("threonine", "Threonine", 1211),
                ("tryptophan", "Tryptophan", 1210), ("valine", "Valine", 1219)]:
    _add(k, n, "amino_acid", "g", [_one(i)], parent="protein")
_add("cystine", "Cystine", "amino_acid", "g", [_one(1216)], parent="protein", direction="track")
_add("tyrosine", "Tyrosine", "amino_acid", "g", [_one(1218)], parent="protein", direction="track")
# --- vitamins ------------------------------------------------------------------------------
_add("vitamin_a_rae", "Vitamin A (RAE)", "vitamin", "ug", [_one(1106)], core=True, direction="target_and_limit",
     notes="IU values are not converted: the RAE factor depends on the carotenoid source.")
_add("retinol", "Preformed vitamin A (retinol)", "vitamin", "ug", [_one(1105)], direction="limit",
     notes="The vitamin A UL applies to preformed vitamin A only.")
_add("thiamin", "Vitamin B1 (thiamin)", "vitamin", "mg", [_one(1165)], core=True)
_add("riboflavin", "Vitamin B2 (riboflavin)", "vitamin", "mg", [_one(1166)], core=True)
_add("niacin", "Vitamin B3 (niacin)", "vitamin", "mg", [_one(1167)], core=True,
     notes="Preformed niacin; DRIs are niacin equivalents (tryptophan contribution not added).")
_add("pantothenic_acid", "Vitamin B5 (pantothenic acid)", "vitamin", "mg", [_one(1170)], core=True)
_add("vitamin_b6", "Vitamin B6", "vitamin", "mg", [_one(1175)], core=True, direction="target_and_limit")
_add("biotin", "Vitamin B7 (biotin)", "vitamin", "ug", [_one(1176)], core=True)
_add("folate_dfe", "Vitamin B9 (folate, DFE)", "vitamin", "ug",
     [_one(1190),
      Source((1187, 1186), DERIVED, lambda v: v[0] + 1.7 * v[1], note="food folate + 1.7 x folic acid"),
      _one(1177, LOWER_BOUND, note="total folate; never exceeds DFE")], core=True)
_add("vitamin_b12", "Vitamin B12", "vitamin", "ug", [_one(1178)], core=True)
_add("vitamin_c", "Vitamin C", "vitamin", "mg", [_one(1162)], core=True, direction="target_and_limit")
_add("vitamin_d", "Vitamin D (D2 + D3)", "vitamin", "ug",
     [_one(1114), _one(1110, CONVERTED, factor=0.025, note="1 IU = 0.025 ug")], core=True,
     direction="target_and_limit")
_add("vitamin_e", "Vitamin E (alpha-tocopherol)", "vitamin", "mg", [_one(1109)], core=True)
_add("vitamin_k", "Vitamin K (phylloquinone)", "vitamin", "ug", [_one(1185)], core=True)
_add("choline", "Choline", "other", "mg", [_one(1180)], core=True, direction="target_and_limit")
# --- minerals ------------------------------------------------------------------------------
for k, n, i, u, d in [("calcium", "Calcium", 1087, "mg", "target_and_limit"), ("iron", "Iron", 1089, "mg", "target_and_limit"),
                      ("magnesium", "Magnesium", 1090, "mg", "target"), ("phosphorus", "Phosphorus", 1091, "mg", "target_and_limit"),
                      ("potassium", "Potassium", 1092, "mg", "target"), ("sodium", "Sodium", 1093, "mg", "target_and_limit"),
                      ("zinc", "Zinc", 1095, "mg", "target_and_limit"), ("copper", "Copper", 1098, "mg", "target_and_limit"),
                      ("manganese", "Manganese", 1101, "mg", "target_and_limit"), ("selenium", "Selenium", 1103, "ug", "target_and_limit"),
                      ("iodine", "Iodine", 1100, "ug", "target_and_limit"), ("chromium", "Chromium", 1096, "ug", "target"),
                      ("molybdenum", "Molybdenum", 1102, "ug", "target_and_limit"), ("chloride", "Chloride", 1088, "mg", "target_and_limit")]:
    _add(k, n, "mineral", u, [_one(i)], core=True, direction=d)

CATALOG: dict[str, CanonicalNutrient] = {c.key: c for c in _C}
CORE_KEYS: tuple[str, ...] = tuple(c.key for c in _C if c.core)
# Every FDC nutrient id referenced by any rule (used by tests and by the importer report)
REFERENCED_IDS: frozenset[int] = frozenset(i for c in _C for s in c.sources for i in s.ids)


def resolve(raw: dict[int, float]) -> dict[str, tuple[float, str, str]]:
    """Resolve canonical values from raw {fdc_nutrient_id: amount_per_100g}.

    Returns {key: (value, provenance, source_ids)}. Keys with no satisfiable rule are omitted.
    """
    out: dict[str, tuple[float, str, str]] = {}
    for c in _C:
        for s in c.sources:
            if all(i in raw for i in s.ids):
                vals = [raw[i] for i in s.ids]
                v = s.combine(vals) if s.combine else vals[0] * s.factor
                out[c.key] = (float(v), s.provenance, "+".join(str(i) for i in s.ids))
                break
    return out


def completeness(resolved_keys) -> float:
    present = sum(1 for k in CORE_KEYS if k in resolved_keys)
    return round(present / len(CORE_KEYS), 4)
