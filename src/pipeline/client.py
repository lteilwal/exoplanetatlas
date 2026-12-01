"""
NASA Exoplanet Archive TAP client (synchronous ADQL over HTTP).

Reference: https://exoplanetarchive.ipac.caltech.edu/docs/TAP/TAPclient.html
"""
from __future__ import annotations

import logging
import time
from io import StringIO
from pathlib import Path
from typing import Optional

import pandas as pd
import requests

from src import config
from src.fields import select_clause

logger = logging.getLogger(__name__)


class TAPError(RuntimeError):
    """Raised when the NASA TAP service returns an error or the request fails."""


def build_query(limit: Optional[int] = None) -> str:
    # ADQL for the field-table columns of pscomppars; limit <= 0 or None means all rows.
    top = f"TOP {limit} " if limit and limit > 0 else ""
    return f"SELECT {top}{select_clause()} FROM {config.DEFAULT_TABLE} ORDER BY pl_name"


def fetch_csv(query: str) -> str:
    # POST the query to TAP/sync and return the CSV text; retries network and 5xx errors with backoff.
    retries = config.HTTP_RETRIES
    session = requests.Session()
    session.headers.update({"User-Agent": config.HTTP_USER_AGENT, "Accept": "text/csv, text/plain"})

    for attempt in range(1, retries + 2):
        try:
            start = time.time()
            response = session.post(
                config.NASA_TAP_URL, data={"query": query, "format": "csv"}, timeout=config.HTTP_TIMEOUT_SECONDS
            )
            if response.status_code == 200:
                text = response.text
                # TAP can report an error inside a 200 response as an XML document
                if text.lstrip().startswith("<?xml") and ("<VOTABLE" in text or 'name="QUERY_STATUS" value="ERROR"' in text):
                    raise TAPError(f"TAP service returned an error document: {text[:1000].strip()}")
                logger.info(f"TAP query successful ({len(text) / 1024:.1f} KB in {time.time() - start:.2f}s)")
                return text

            if 500 <= response.status_code < 600 and attempt <= retries:
                sleep = config.HTTP_BACKOFF_SECONDS * 2 ** (attempt - 1)
                logger.warning(f"TAP server error HTTP {response.status_code}. Retrying in {sleep:.1f}s...")
                time.sleep(sleep)
                continue
            raise TAPError(f"TAP request failed with HTTP status {response.status_code}: {response.text[:1000].strip()}")

        except (requests.Timeout, requests.ConnectionError) as exc:
            if attempt > retries:
                raise TAPError(f"TAP query failed after {retries + 1} attempts due to network error: {exc}") from exc
            sleep = config.HTTP_BACKOFF_SECONDS * 2 ** (attempt - 1)
            logger.warning(f"Network error on TAP query (attempt {attempt}/{retries + 1}): {exc}. Retrying in {sleep:.1f}s...")
            time.sleep(sleep)

    raise TAPError("Unexpected exit from TAP query retry loop")


def fetch_raw_data(output_path: Optional[str | Path] = None, limit: Optional[int] = None) -> pd.DataFrame:
    # Query NASA, save the raw CSV and return it as a DataFrame.
    target = Path(output_path) if output_path else config.RAW_CSV_FILE
    query = build_query(limit)
    logger.info("Fetching raw exoplanet data from NASA TAP service")
    logger.debug(f"Executed query: {query}")

    df = pd.read_csv(
        StringIO(fetch_csv(query)),
        low_memory=False,
        na_values=["", "null", "NULL", "NaN", "None"],
    )
    logger.info(f"Loaded DataFrame: {df.shape[0]} rows x {df.shape[1]} columns")

    target.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(target, index=False)
    logger.info(f"Raw data saved to: {target} ({df.shape[0]} rows)")
    return df
