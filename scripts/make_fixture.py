"""Build the small, real-data USDA test fixture from full FDC CSV downloads.

Usage: python scripts/make_fixture.py /path/to/sr_legacy_dir /path/to/foundation_dir

Copies only the rows for a hand-picked set of foods (plus all reference tables) so the test
suite runs offline on genuine USDA values. Output: backend/tests/fixtures/.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "backend" / "tests" / "fixtures"
SR_IDS = {
    171287,  # Egg, whole, raw, fresh
    173424,  # Egg, whole, cooked, hard-boiled
    171077,  # Chicken breast, raw
    171477,  # Chicken breast, cooked, roasted
    170379,  # Broccoli, raw
    169967,  # Broccoli, cooked, boiled
    168462,  # Spinach, raw
    170026,  # Potatoes, raw
    170093,  # Potatoes, baked
    168877,  # Rice, white, raw
    168878,  # Rice, white, cooked
    175167,  # Salmon, Atlantic, farmed, raw
    171413,  # Oil, olive
    173468,  # Salt, table
}
FOUNDATION_IDS = {
    747447,  # Broccoli, raw (Foundation)
    321505,  # Salt, table, iodized (has iodine)
    335245,  # Beans, dark red kidney (no energy value published)
    748608,  # Oil, olive, extra virgin
}
REFERENCE = ("nutrient.csv", "measure_unit.csv", "food_category.csv", "food_attribute_type.csv")
FILTERED = ("food.csv", "food_nutrient.csv", "food_portion.csv", "food_attribute.csv",
            "sr_legacy_food.csv", "foundation_food.csv")


def copy(src: Path, dest: Path, ids: set[int]) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    keep = {str(i) for i in ids}
    for name in REFERENCE + FILTERED:
        p = src / name
        if not p.exists():
            continue
        with p.open(newline="", encoding="utf-8-sig") as fh, (dest / name).open("w", newline="", encoding="utf-8") as out:
            r = csv.DictReader(fh)
            w = csv.DictWriter(out, fieldnames=r.fieldnames, quoting=csv.QUOTE_ALL)
            w.writeheader()
            for row in r:
                if name in REFERENCE or row.get("fdc_id") in keep:
                    w.writerow(row)


def main() -> None:
    sr, fnd = Path(sys.argv[1]), Path(sys.argv[2])
    copy(sr, OUT / "FoodData_Central_sr_legacy_food_csv_2018-04", SR_IDS)
    copy(fnd, OUT / "FoodData_Central_foundation_food_csv_2026-10-29", FOUNDATION_IDS)
    print("fixture written to", OUT)


if __name__ == "__main__":
    main()
