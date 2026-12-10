"""Database schema for v0.1 (see SPEC.md section 6 for the full multi-version schema).

Core invariant: a nutrient that was not measured has NO row. A stored row always holds a
measured (or label-entered) value, which may legitimately be 0. Code must never insert a
placeholder 0 for a missing measurement.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DataSource(Base):
    """One imported dataset release (or the 'custom' pseudo-source)."""

    __tablename__ = "data_source"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(80), unique=True)  # e.g. fdc_sr_legacy_2018-04
    dataset: Mapped[str] = mapped_column(String(40))  # sr_legacy | foundation | custom
    release: Mapped[str | None] = mapped_column(String(40))
    archive_name: Mapped[str | None] = mapped_column(String(200))
    archive_sha256: Mapped[str | None] = mapped_column(String(64))
    url: Mapped[str | None] = mapped_column(String(400))
    license: Mapped[str | None] = mapped_column(String(200))
    citation: Mapped[str | None] = mapped_column(Text)
    imported_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    food_count: Mapped[int] = mapped_column(Integer, default=0)
    value_count: Mapped[int] = mapped_column(Integer, default=0)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True)


class ImportRun(Base):
    __tablename__ = "import_run"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dataset: Mapped[str] = mapped_column(String(40))
    archive_name: Mapped[str | None] = mapped_column(String(200))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20), default="running")  # running|ok|failed
    message: Mapped[str | None] = mapped_column(Text)
    foods_added: Mapped[int] = mapped_column(Integer, default=0)
    foods_updated: Mapped[int] = mapped_column(Integer, default=0)
    foods_superseded: Mapped[int] = mapped_column(Integer, default=0)
    source_id: Mapped[int | None] = mapped_column(ForeignKey("data_source.id"))


class Nutrient(Base):
    """Raw nutrient definitions as published by FDC (nutrient.csv). id == FDC nutrient.id."""

    __tablename__ = "nutrient"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(200))
    unit: Mapped[str] = mapped_column(String(20))  # normalised: g, mg, ug, kcal, kJ, IU, ...
    nutrient_nbr: Mapped[str | None] = mapped_column(String(20))
    rank: Mapped[float | None] = mapped_column(Float)


class FoodCategory(Base):
    __tablename__ = "food_category"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    code: Mapped[str | None] = mapped_column(String(20))
    description: Mapped[str] = mapped_column(String(200))


class Food(Base):
    """One ingredient record. Each USDA record is kept separately (raw and cooked never merged)."""

    __tablename__ = "food"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    fdc_id: Mapped[int | None] = mapped_column(Integer, unique=True)
    ndb_number: Mapped[str | None] = mapped_column(String(20))
    data_type: Mapped[str] = mapped_column(String(30))  # foundation_food | sr_legacy_food | custom
    name: Mapped[str] = mapped_column(String(400))
    category_id: Mapped[int | None] = mapped_column(ForeignKey("food_category.id"))
    source_id: Mapped[int | None] = mapped_column(ForeignKey("data_source.id"))
    # raw | cooked | unknown. Derived from the USDA description unless state_basis == 'user'.
    preparation_state: Mapped[str] = mapped_column(String(20), default="unknown")
    preparation_method: Mapped[str | None] = mapped_column(String(120))
    state_basis: Mapped[str] = mapped_column(String(30), default="usda_description")
    publication_date: Mapped[str | None] = mapped_column(String(20))
    is_custom: Mapped[bool] = mapped_column(Boolean, default=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True)  # False = superseded by newer release
    notes: Mapped[str | None] = mapped_column(Text)
    # fraction (0..1) of the tracked core nutrients that have a stored value for this food
    completeness_core: Mapped[float] = mapped_column(Float, default=0.0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    category: Mapped[FoodCategory | None] = relationship()
    source: Mapped[DataSource | None] = relationship()
    aliases: Mapped[list["FoodAlias"]] = relationship(cascade="all, delete-orphan", back_populates="food")
    portions: Mapped[list["FoodPortion"]] = relationship(cascade="all, delete-orphan", back_populates="food")

    __table_args__ = (
        CheckConstraint("preparation_state in ('raw','cooked','unknown')", name="ck_food_state"),
        CheckConstraint("completeness_core >= 0 and completeness_core <= 1", name="ck_food_completeness"),
        Index("ix_food_category", "category_id"),
        Index("ix_food_name", "name"),
    )


class FoodAlias(Base):
    __tablename__ = "food_alias"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    food_id: Mapped[int] = mapped_column(ForeignKey("food.id", ondelete="CASCADE"))
    alias: Mapped[str] = mapped_column(String(300))
    origin: Mapped[str] = mapped_column(String(30), default="user")  # usda_attribute | user
    food: Mapped[Food] = relationship(back_populates="aliases")
    __table_args__ = (UniqueConstraint("food_id", "alias", name="uq_alias"),)


class FoodNutrient(Base):
    """Raw nutrient value per 100 g edible portion. Absence of a row == not measured."""

    __tablename__ = "food_nutrient"
    food_id: Mapped[int] = mapped_column(ForeignKey("food.id", ondelete="CASCADE"), primary_key=True)
    nutrient_id: Mapped[int] = mapped_column(ForeignKey("nutrient.id"), primary_key=True)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    data_points: Mapped[int | None] = mapped_column(Integer)
    derivation_id: Mapped[int | None] = mapped_column(Integer)
    min: Mapped[float | None] = mapped_column(Float)
    max: Mapped[float | None] = mapped_column(Float)
    origin: Mapped[str] = mapped_column(String(20), default="usda")  # usda | label | user
    __table_args__ = (Index("ix_food_nutrient_nutrient", "nutrient_id"),)


class FoodCanonical(Base):
    """Resolved value for each NutriForge canonical nutrient key (see catalog.py), per 100 g.

    Materialised at import/edit time so filtering, sorting and later optimisation read one
    consistent value with provenance. Absence of a row == unknown for this food.
    """

    __tablename__ = "food_canonical"
    food_id: Mapped[int] = mapped_column(ForeignKey("food.id", ondelete="CASCADE"), primary_key=True)
    key: Mapped[str] = mapped_column(String(40), primary_key=True)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    # measured | alternate_id | unit_converted | derived | lower_bound | approximation | label | user
    provenance: Mapped[str] = mapped_column(String(20))
    source_nutrient_ids: Mapped[str] = mapped_column(String(80))  # e.g. "1008" or "1187+1186"
    __table_args__ = (Index("ix_food_canonical_key_value", "key", "value"),)


class MeasureUnit(Base):
    __tablename__ = "measure_unit"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(80))


class FoodPortion(Base):
    """A household or serving measure with its gram weight."""

    __tablename__ = "food_portion"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    food_id: Mapped[int] = mapped_column(ForeignKey("food.id", ondelete="CASCADE"))
    amount: Mapped[float] = mapped_column(Float, default=1.0)
    unit_name: Mapped[str | None] = mapped_column(String(80))  # e.g. cup, tablespoon; None for 'undetermined'
    modifier: Mapped[str | None] = mapped_column(String(200))  # e.g. 'large', 'cup, chopped'
    description: Mapped[str | None] = mapped_column(String(300))
    gram_weight: Mapped[float] = mapped_column(Float, nullable=False)
    seq: Mapped[int | None] = mapped_column(Integer)
    origin: Mapped[str] = mapped_column(String(20), default="usda")  # usda | label | user
    is_countable: Mapped[bool] = mapped_column(Boolean, default=False)  # e.g. '1 large' egg
    food: Mapped[Food] = relationship(back_populates="portions")
    __table_args__ = (
        CheckConstraint("gram_weight > 0", name="ck_portion_grams"),
        Index("ix_food_portion_food", "food_id"),
    )


class DriValue(Base):
    """Dietary Reference Intake reference values (NASEM summary tables, 2019 edition)."""

    __tablename__ = "dri_value"
    life_stage: Mapped[str] = mapped_column(String(30), primary_key=True)
    nutrient_key: Mapped[str] = mapped_column(String(40), primary_key=True)
    kind: Mapped[str] = mapped_column(String(10), primary_key=True)  # RDA | AI | UL | CDRR
    value: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(10))
    # For UL rows: total | supplemental_only | synthetic_only | preformed_only
    scope: Mapped[str | None] = mapped_column(String(30))
    note: Mapped[str | None] = mapped_column(Text)
