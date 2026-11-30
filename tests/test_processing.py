# Pipeline processing: validation, derived features, schema alignment.
import math

import pandas as pd
import pytest

from src.pipeline.processing import clean_dataframe


def _clean(raw_df, **overrides):
    # Apply per-planet overrides ({pl_name: {col: value}}) then run the pipeline.
    df = raw_df.copy()
    for name, values in overrides.items():
        for col, value in values.items():
            df.loc[df["pl_name"] == name, col] = value
    out, meta = clean_dataframe(df)
    return out.set_index("pl_name", drop=False), meta


def test_invalid_physical_values_become_null(raw_df):
    out, _ = _clean(raw_df, **{
        "TRAPPIST-1 b": {"pl_orbper": -1.0, "pl_orbeccen": 1.2, "pl_orbincl": 200.0, "pl_trandep": 150.0},
        "Kepler-22 b": {"pl_radj": 40.0},
    })
    b = out.loc["TRAPPIST-1 b"]
    assert pd.isna(b["pl_orbper"]) and pd.isna(b["pl_orbeccen"])
    assert pd.isna(b["pl_orbincl"]) and pd.isna(b["pl_trandep"])
    k = out.loc["Kepler-22 b"]
    assert pd.isna(k["pl_radj"]) and pd.isna(k["pl_rade"])  # radius outlier nulls both units


def test_rows_without_planet_name_are_dropped(raw_df):
    df = pd.concat([raw_df, pd.DataFrame([{"pl_name": None, "hostname": "X"}])], ignore_index=True)
    out, meta = clean_dataframe(df)
    assert len(out) == 3
    assert meta["input_rows"] == 4 and meta["output_rows"] == 3


@pytest.mark.parametrize(
    "rade, bmasse, expected",
    [
        (1.0, None, "Terrestrial"),
        (1.5, None, "Super-Earth"),
        (3.0, None, "Sub-Neptune"),
        (5.0, None, "Neptune-like"),
        (10.0, None, "Gas Giant"),
        (None, 5.0, "Super-Earth"),
        (None, None, "Unknown"),
    ],
)
def test_planet_class(raw_df, rade, bmasse, expected):
    nan = math.nan
    out, _ = _clean(raw_df, **{"Kepler-22 b": {
        "pl_rade": nan if rade is None else rade,
        "pl_radj": nan,
        "pl_bmasse": nan if bmasse is None else bmasse,
        "pl_masse": nan,
    }})
    assert out.loc["Kepler-22 b", "planet_class"] == expected


@pytest.mark.parametrize(
    "insol, eqt, expected",
    [
        (1.0, None, "Conservative Habitable Zone"),
        (1.5, None, "Optimistic Habitable Zone"),
        (3.0, None, "Hot Zone"),
        (0.1, None, "Cold Zone"),
        (None, 250.0, "Potential Habitable (Equilibrium Temp)"),
        (None, 500.0, "Hot Zone"),
        (None, None, "Unknown"),
    ],
)
def test_habitability_zone(raw_df, insol, eqt, expected):
    nan = math.nan
    out, _ = _clean(raw_df, **{"Kepler-22 b": {
        "pl_insol": nan if insol is None else insol,
        "pl_eqt": nan if eqt is None else eqt,
    }})
    assert out.loc["Kepler-22 b", "habitability_zone_est"] == expected


def test_calc_density_prefers_catalog_value(raw_df):
    out, _ = _clean(raw_df)
    assert out.loc["TRAPPIST-1 b", "calc_density"] == pytest.approx(5.425)
    # Kepler-22 b has no pl_dens: 5.514 * M / R^3 from best mass
    assert out.loc["Kepler-22 b", "calc_density"] == pytest.approx(round(5.514 * 9.1 / 2.1 ** 3, 3))


def test_output_sorted_and_typed(raw_df):
    out, meta = clean_dataframe(raw_df)
    assert list(out["pl_name"]) == ["Kepler-22 b", "TRAPPIST-1 b", "TRAPPIST-1 e"]
    assert list(out.columns[-3:]) == ["planet_class", "habitability_zone_est", "calc_density"]
    assert str(out["disc_year"].dtype) == "Int16"
    assert str(out["tran_flag"].dtype) == "Int8"
    assert out["pl_orbper"].dtype == "float64"
    assert pd.api.types.is_string_dtype(out["pl_name"])
    assert meta["unique_host_stars"] == 2 and meta["multi_planet_systems"] == 1
