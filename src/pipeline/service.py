"""
Pipeline orchestration: NASA TAP -> raw CSV -> cleaned CSV + metadata + data dictionary.
"""
from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any, Optional

import pandas as pd

from src import config
from .client import fetch_raw_data
from .processing import clean_dataframe, save_processed

logger = logging.getLogger(__name__)


def run_pipeline(
    limit: Optional[int] = None,  # number of rows to download (None = all)
    raw_csv_path: Optional[str | Path] = None,
    processed_csv_path: Optional[str | Path] = None,
    metadata_json_path: Optional[str | Path] = None,
    dict_path: Optional[str | Path] = None,
    use_existing_raw: bool = False,  # process the raw CSV on disk instead of calling NASA
) -> dict[str, Any]:
    # Run the full pipeline and return a summary with the output paths.
    start = time.time()
    raw_path = Path(raw_csv_path) if raw_csv_path else config.RAW_CSV_FILE

    if use_existing_raw and raw_path.exists():
        logger.info(f"Step 1: loading existing raw data from {raw_path}")
        raw_df = pd.read_csv(raw_path, low_memory=False)
    else:
        logger.info(f"Step 1: fetching data from NASA TAP service{f' (limit={limit})' if limit else ''}")
        raw_df = fetch_raw_data(output_path=raw_path, limit=limit)

    logger.info("Step 2: cleaning, validating and deriving features")
    processed_df, metadata = clean_dataframe(raw_df)

    logger.info("Step 3: saving cleaned dataset, metadata and data dictionary")
    saved_csv, saved_json, saved_dict = save_processed(
        df=processed_df,
        metadata=metadata,
        csv_path=processed_csv_path,
        json_path=metadata_json_path,
        dict_path=dict_path,
    )

    elapsed = round(time.time() - start, 2)
    logger.info(f"Pipeline completed in {elapsed}s")
    return {
        "input_rows": metadata["input_rows"],
        "output_rows": metadata["output_rows"],
        "columns_count": metadata["columns_count"],
        "unique_host_stars": metadata["unique_host_stars"],
        "multi_planet_systems": metadata["multi_planet_systems"],
        "completeness_overall_pct": metadata["completeness_overall_pct"],
        "raw_csv_path": str(raw_path),
        "processed_csv_path": saved_csv,
        "metadata_json_path": saved_json,
        "data_dictionary_path": saved_dict,
        "total_elapsed_seconds": elapsed,
    }
