# MCP server: read-only catalog tools over stdio (python -m src.ai.mcp.server).
# Tool descriptions are the docstrings of the registered functions.
from __future__ import annotations

import json
import logging
import time
from typing import Any, Callable, Dict, List, Optional

from mcp.server import MCPServer
from sqlalchemy.orm import Session

import src.database.connection as db_session
from src.database.catalog import (
    get_planet_by_id_or_name,
    get_planets,
    get_star_by_id_or_name,
    get_system_by_id_or_name,
)
from src.schemas import PlanetDetail, PlanetSummary, StarDetail, SystemDetail

logger = logging.getLogger("exoplanet.mcp")

mcp_server = MCPServer("exoplanet-atlas")

MAX_COMPARE = 6
MAX_SEARCH = 50


def _run(tool: str, detail: str, fn: Callable[[Session], Dict[str, Any]]) -> str:
    # Open a session, run the tool, log timing and close; returns the JSON text MCP sends back.
    start = time.perf_counter()
    db = db_session.SessionLocal()
    try:
        result = fn(db)
        logger.info("MCP tool: %s | %s | duration_ms=%.2f", tool, detail, (time.perf_counter() - start) * 1000.0)
        return json.dumps(result)
    except Exception as exc:
        logger.error("MCP tool error: %s | %s | error=%s", tool, detail, exc)
        raise
    finally:
        db.close()


def _entity(db: Session, finder: Callable, schema: type, name: str, label: str) -> Dict[str, Any]:
    # One record as the API's detail JSON plus found=True, or {"found": False, ...}.
    row = finder(db, name)
    if row is None:
        return {"found": False, "name": name, "message": f"{label} '{name}' was not found in the database."}
    data = schema.model_validate(row).model_dump(mode="json")
    data["found"] = True
    return data


def _blank_to_none(value: Optional[str]) -> Optional[str]:
    return value if value and value.strip() else None


@mcp_server.tool()
def get_planet(name: str) -> str:
    """Retrieve comprehensive scientific parameters for an exoplanet by name."""
    return _run("get_planet", f"name='{name}'", lambda db: _entity(db, get_planet_by_id_or_name, PlanetDetail, name, "Exoplanet"))


@mcp_server.tool()
def get_system(name: str) -> str:
    """Retrieve planetary system architecture and stellar multiplicity by name."""
    return _run("get_system", f"name='{name}'", lambda db: _entity(db, get_system_by_id_or_name, SystemDetail, name, "Planetary system"))


@mcp_server.tool()
def get_star(name: str) -> str:
    """Retrieve host star astrophysical properties and spectral type by name."""
    return _run("get_star", f"name='{name}'", lambda db: _entity(db, get_star_by_id_or_name, StarDetail, name, "Host star"))


@mcp_server.tool()
def search_planets(
    query: str = "",
    planet_class: Optional[str] = None,
    habitability_zone: Optional[str] = None,
    discovery_method: Optional[str] = None,
    limit: int = 10,
) -> str:
    """Search confirmed exoplanets with optional morphology and habitability filtering."""

    def search(db: Session) -> Dict[str, Any]:
        items, total, _ = get_planets(
            db=db,
            page=1,
            page_size=max(1, min(limit, MAX_SEARCH)),
            search=_blank_to_none(query),
            planet_class=_blank_to_none(planet_class),
            habitability_zone_est=_blank_to_none(habitability_zone),
            discovery_method=_blank_to_none(discovery_method),
        )
        planets = [PlanetSummary.model_validate(p).model_dump(mode="json") for p in items]
        return {"total_matches": total, "returned_count": len(planets), "planets": planets}

    return _run("search_planets", f"query='{query}' class='{planet_class}' hz='{habitability_zone}'", search)


@mcp_server.tool()
def compare_planets(planet_names: List[str]) -> str:
    """Compare multiple exoplanets side-by-side by name (up to 6 planets)."""

    def compare(db: Session) -> Dict[str, Any]:
        results = [
            _entity(db, get_planet_by_id_or_name, PlanetDetail, n, "Exoplanet") for n in planet_names[:MAX_COMPARE]
        ]
        return {"comparison_count": len(results), "planets": results}

    return _run("compare_planets", f"count={len(planet_names)}", compare)


def run_mcp_server() -> None:
    """Run the MCP server via standard stdio transport."""
    mcp_server.run()


if __name__ == "__main__":
    run_mcp_server()
