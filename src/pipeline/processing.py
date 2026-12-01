"""
Raw NASA table -> cleaned, typed dataset.

Steps: sanitize nulls, validate physical bounds, derive classes and density,
align to the field table (src/fields.py), enforce dtypes, sort, report metadata.
"""
from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd

from src import config, fields

logger = logging.getLogger(__name__)

MAX_REASONABLE_PLANET_RADIUS_RJ: float = 30.0  # brown dwarfs reach ~3 R_J; anything above is a data error

# Columns that must be strictly positive
POSITIVE_COLS = [
    "pl_orbper", "pl_orbsmax", "pl_rade", "pl_radj",
    "pl_masse", "pl_massj", "pl_bmasse", "pl_bmassj",
    "pl_dens", "st_rad", "st_mass", "st_teff", "sy_dist", "pl_trandur",
]
# column -> (low, high, high_inclusive): values outside the range become NaN
RANGE_COLS = {
    "pl_orbeccen": (0.0, 1.0, False),  # bound orbits only
    "pl_orbincl": (0.0, 180.0, True),
    "pl_trandep": (0.0, 100.0, True),  # percent
}
NULL_STRINGS = {"nan": np.nan, "NaN": np.nan, "null": np.nan, "NULL": np.nan, "None": np.nan, "": np.nan}


def sanitize_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    # Strip column names and turn null-like strings into NaN.
    out = df.copy()
    out.columns = out.columns.str.strip()
    for col in out.select_dtypes(include=["object", "string"]).columns:
        out[col] = out[col].astype(str).str.strip().replace(NULL_STRINGS)
    return out


def filter_and_validate(df: pd.DataFrame) -> pd.DataFrame:
    # Drop unnamed planets and null physically impossible values.
    out = df.copy()
    initial = len(out)
    if "pl_name" in out.columns:
        out = out[out["pl_name"].notna() & (out["pl_name"].str.len() > 0)]
        if initial - len(out):
            logger.info(f"Dropped {initial - len(out)} records with missing planet name")

    for col in POSITIVE_COLS:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")
            invalid = out[col] <= 0
            if invalid.any():
                out.loc[invalid, col] = np.nan
                logger.info(f"Replaced {int(invalid.sum())} non-positive values in '{col}' with NaN")

    for col, (low, high, high_inclusive) in RANGE_COLS.items():
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")
            invalid = (out[col] < low) | ((out[col] > high) if high_inclusive else (out[col] >= high))
            if invalid.any():
                out.loc[invalid, col] = np.nan
                logger.info(f"Replaced {int(invalid.sum())} values of '{col}' outside [{low}, {high}] with NaN")

    if "pl_radj" in out.columns:
        outliers = out["pl_radj"] > MAX_REASONABLE_PLANET_RADIUS_RJ
        if outliers.any():
            out.loc[outliers, "pl_radj"] = np.nan
            if "pl_rade" in out.columns:
                out.loc[outliers, "pl_rade"] = np.nan
            logger.info(f"Nullified {int(outliers.sum())} extreme radius outliers (> {MAX_REASONABLE_PLANET_RADIUS_RJ} R_J)")
    return out


def classify_planet(row: pd.Series) -> str:
    # Size class from radius, or from best mass when the radius is missing.
    rade = row.get("pl_rade")
    masse = row.get("pl_bmasse") if pd.notna(row.get("pl_bmasse")) else row.get("pl_masse")

    if pd.notna(rade):
        if rade < 1.25:
            return "Terrestrial"
        if rade < 2.0:
            return "Super-Earth"
        if rade < 4.0:
            return "Sub-Neptune"
        if rade < 6.0:
            return "Neptune-like"
        return "Gas Giant"
    if pd.notna(masse):
        if masse < 2.0:
            return "Terrestrial"
        if masse < 10.0:
            return "Super-Earth"
        if masse < 50.0:
            return "Neptune-like"
        return "Gas Giant"
    return "Unknown"


def classify_habitability(row: pd.Series) -> str:
    # Insolation regime (Kopparapu et al. limits); equilibrium temperature when insolation is missing.
    # Conservative HZ: 0.35 <= S <= 1.11. Optimistic HZ: 0.32 <= S < 0.35 or 1.11 < S <= 1.78.
    insol = row.get("pl_insol")
    if pd.isna(insol):
        eqt = row.get("pl_eqt")
        if pd.notna(eqt):
            if 200 <= eqt <= 320:
                return "Potential Habitable (Equilibrium Temp)"
            return "Hot Zone" if eqt > 320 else "Cold Zone"
        return "Unknown"

    insol = float(insol)
    if 0.35 <= insol <= 1.11:
        return "Conservative Habitable Zone"
    if (0.32 <= insol < 0.35) or (1.11 < insol <= 1.78):
        return "Optimistic Habitable Zone"
    return "Hot Zone" if insol > 1.78 else "Cold Zone"


def add_derived_features(df: pd.DataFrame) -> pd.DataFrame:
    # Adds calc_density (g/cm^3), planet_class and habitability_zone_est.
    out = df.copy()

    # Earth bulk density = 5.514 g/cm^3: rho = 5.514 * M / R^3, capped to plausible values.
    if "pl_rade" in out.columns and ("pl_bmasse" in out.columns or "pl_masse" in out.columns):
        mass_col = "pl_bmasse" if "pl_bmasse" in out.columns else "pl_masse"
        mass = pd.to_numeric(out[mass_col], errors="coerce")
        radius = pd.to_numeric(out["pl_rade"], errors="coerce")
        computed = 5.514 * mass / (radius ** 3)
        computed = computed.where((computed >= 0.01) & (computed <= 30.0), np.nan).round(3)
        out["calc_density"] = out["pl_dens"].fillna(computed) if "pl_dens" in out.columns else computed

    out["planet_class"] = out.apply(classify_planet, axis=1).astype("string")
    out["habitability_zone_est"] = out.apply(classify_habitability, axis=1).astype("string")
    return out


def enforce_dtypes(df: pd.DataFrame) -> pd.DataFrame:
    # Apply the pandas nullable dtypes from the field table.
    typed = df.copy()
    for col, dtype in fields.dtype_map().items():
        if col not in typed.columns:
            continue
        try:
            if dtype in ("Int8", "Int16", "Int32", "Int64"):
                typed[col] = pd.to_numeric(typed[col], errors="coerce").astype(dtype)
            elif dtype == "float64":
                typed[col] = pd.to_numeric(typed[col], errors="coerce").astype("float64")
            elif dtype == "string":
                typed[col] = typed[col].astype("string")
        except Exception as exc:
            logger.debug(f"Could not convert column '{col}' to {dtype}: {exc}")
    return typed


def select_schema_columns(df: pd.DataFrame) -> pd.DataFrame:
    # Keep exactly the field-table columns in canonical order (fetched first, then derived).
    aligned = pd.DataFrame(index=df.index)
    for f in fields.FIELDS:
        if f.col in df.columns:
            aligned[f.col] = df[f.col]
        elif not f.derived:
            aligned[f.col] = np.nan  # missing from the source query
    return aligned


def clean_dataframe(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    # Full cleaning pipeline. Returns the cleaned frame and a metadata report.
    start = time.time()
    input_rows = len(df)

    out = sanitize_dataframe(df)
    out = filter_and_validate(out)
    out = add_derived_features(out)
    out = enforce_dtypes(select_schema_columns(out))

    # Deterministic order
    sort_cols = [c for c in ["hostname", "pl_letter", "pl_name"] if c in out.columns]
    if sort_cols:
        out = out.sort_values(by=sort_cols, ascending=True).reset_index(drop=True)

    metadata = compute_dataset_metadata(out, input_rows, len(out), time.time() - start)
    logger.info(
        f"Data cleaning complete: {input_rows} input -> {len(out)} output rows "
        f"({metadata['completeness_overall_pct']:.1f}% overall cell completeness)"
    )
    return out, metadata


def compute_dataset_metadata(
    df: pd.DataFrame, input_rows: int, output_rows: int, elapsed_seconds: float
) -> dict[str, Any]:
    # Counts, distributions and per-column coverage of the cleaned dataset.
    total_cells = df.shape[0] * df.shape[1]
    nan_cells = int(df.isna().sum().sum())
    completeness = round(100.0 * (total_cells - nan_cells) / total_cells, 2) if total_cells else 0.0

    def counts(col: str) -> dict:
        return df[col].value_counts().to_dict() if col in df.columns else {}

    host_counts = df["hostname"].value_counts() if "hostname" in df.columns else pd.Series(dtype=int)
    has_year = "disc_year" in df.columns and df["disc_year"].notna().any()

    coverage: dict[str, dict[str, Any]] = {}
    for col in df.columns:
        non_null = int(df[col].notna().sum())
        coverage[col] = {
            "non_null_count": non_null,
            "null_count": int(df[col].isna().sum()),
            "coverage_pct": round(100.0 * non_null / len(df), 2) if len(df) else 0.0,
            "dtype": str(df[col].dtype),
        }

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_archive": "NASA Exoplanet Archive (TAP API)",
        "source_table": config.DEFAULT_TABLE,
        "input_rows": input_rows,
        "output_rows": output_rows,
        "rows_removed": input_rows - output_rows,
        "unique_host_stars": int(len(host_counts)),
        "multi_planet_systems": int((host_counts > 1).sum()),
        "discovery_year_range": [int(df["disc_year"].min()), int(df["disc_year"].max())] if has_year else [None, None],
        "completeness_overall_pct": completeness,
        "planet_classification_distribution": counts("planet_class"),
        "habitability_zone_distribution": counts("habitability_zone_est"),
        "discovery_method_distribution": counts("discoverymethod"),
        "processing_time_seconds": round(elapsed_seconds, 3),
        "columns_count": df.shape[1],
        "column_coverage": coverage,
    }


def save_processed(
    df: pd.DataFrame,
    metadata: dict[str, Any],
    csv_path: Optional[str | Path] = None,
    json_path: Optional[str | Path] = None,
    dict_path: Optional[str | Path] = None,
) -> tuple[str, str, str]:
    # Write the CSV, the metadata JSON and the data dictionary; returns their paths.
    target_csv = Path(csv_path) if csv_path else config.PROCESSED_PLANETS_FILE
    target_json = Path(json_path) if json_path else config.PROCESSED_METADATA_FILE
    target_dict = Path(dict_path) if dict_path else config.DATA_DICTIONARY_FILE

    for target in (target_csv, target_json, target_dict):
        target.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(target_csv, index=False)
    logger.info(f"Saved processed dataset: {target_csv} ({len(df)} rows, {df.shape[1]} columns)")

    with open(target_json, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2, default=str)
    logger.info(f"Saved dataset metadata report: {target_json}")

    with open(target_dict, "w", encoding="utf-8") as f:
        json.dump(fields.data_dictionary(), f, indent=2, default=str)
    logger.info(f"Saved data dictionary: {target_dict}")

    return str(target_csv), str(target_json), str(target_dict)
