# The single field table drives the NASA query, dtypes, CSV columns, ingestion and AI definitions.
import pandas as pd
import pytest
from sqlalchemy import select

from src import fields
from src.database.ingestion import _process_dataframe
from src.database.models import Discovery, Planet, Star, System

MODELS = {"planet": Planet, "star": Star, "system": System, "discovery": Discovery}


def test_field_counts():
    assert len(fields.FETCHED) == 102 and len(fields.FIELDS) == 105
    assert sum(f.ingest for f in fields.FETCHED) == 79  # 23 fetched but not stored
    assert [f.col for f in fields.FIELDS if f.derived] == ["planet_class", "habitability_zone_est", "calc_density"]


def test_columns_are_unique():
    cols = fields.column_names()
    assert len(cols) == len(set(cols))
    attrs = [(f.entity, f.attr) for f in fields.FIELDS if f.attr]
    assert len(attrs) == len(set(attrs))


def test_select_clause_has_only_fetched_columns():
    assert fields.select_clause().split(", ") == [f.col for f in fields.FETCHED]
    assert "calc_density" not in fields.select_clause()


@pytest.mark.parametrize("f", [f for f in fields.FIELDS if f.attr], ids=lambda f: f"{f.entity}.{f.attr}")
def test_every_mapped_attr_is_a_model_column(f):
    assert f.attr in MODELS[f.entity].__table__.columns


def test_every_mapped_field_reaches_the_database(db_session):
    # One row with a distinct value in every column; each stored attribute must come back.
    row = {}
    for f in fields.FIELDS:
        row[f.col] = {"float64": 2.5, "Int8": 1, "Int16": 1999}.get(f.dtype, f"v_{f.col}")
    row["pl_name"], row["hostname"], row["sy_name"] = "P b", "H", "S"
    _process_dataframe(pd.DataFrame([row]), db_session)

    objs = {
        "planet": db_session.scalar(select(Planet)),
        "star": db_session.scalar(select(Star)),
        "system": db_session.scalar(select(System)),
        "discovery": db_session.scalar(select(Discovery)),
    }
    for f in fields.FIELDS:
        if not f.attr or f.attr == "name":
            continue
        value = getattr(objs[f.entity], f.attr)
        assert value is not None, f"{f.entity}.{f.attr} (from {f.col}) was not ingested"
        if f.dtype == "float64":
            assert value == pytest.approx(2.5), f"{f.col} -> {f.attr}"
        elif f.dtype == "string":
            assert value == row[f.col], f"{f.col} -> {f.attr}"
    # Identity fields come from the right columns.
    assert (objs["planet"].name, objs["star"].name, objs["system"].name) == ("P b", "H", "S")


def test_data_dictionary_lists_every_field():
    d = fields.data_dictionary()
    assert list(d) == fields.column_names()
    assert d["pl_orbper"]["unit"] == "days" and d["pl_orbper"]["attr"] == "orbital_period_days"


def test_definitions_are_one_per_line():
    out = fields.format_definitions("planet", ["name", "orbital_period_days", "no_such_attr"])
    assert (chr(92) + "n") not in out  # no literal backslash-n sent to the model
    lines = out.splitlines()
    assert len(lines) == 2  # unknown attributes are skipped
    assert lines[0].startswith("name:") and lines[1].startswith("orbital_period_days:")
    assert lines[1].endswith("[days]")


def test_science_rules_have_no_developer_notes():
    assert "ingestion.py" not in fields.AI_SCIENCE_RULES
    assert "Stage 1" not in fields.AI_SCIENCE_RULES
