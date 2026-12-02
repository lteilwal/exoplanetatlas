# REST API v1: planets, systems, stars, stats and AI Q&A.
from dataclasses import asdict, dataclass
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from src.ai import providers
from src.ai.service import answer_planet_question
from src.config import settings
from src.database import catalog
from src.database.connection import get_db
from src.schemas import (
    AIChatRequest,
    AIChatResponse,
    AIProvidersResponse,
    PaginatedResponse,
    PlanetDetail,
    PlanetSummary,
    StarDetail,
    StarSummary,
    StatsResponse,
    SystemDetail,
    SystemSummary,
)

api_router = APIRouter()
planets = APIRouter(prefix="/planets", tags=["Planets"])
systems = APIRouter(prefix="/systems", tags=["Systems"])
stars = APIRouter(prefix="/stars", tags=["Stars"])
stats = APIRouter(prefix="/stats", tags=["Statistics"])
ai = APIRouter(prefix="/ai", tags=["AI Service"])

Q_PAGE = Query(1, ge=1, description="Page number (1-indexed)")
Q_SIZE = Query(settings.DEFAULT_PAGE_SIZE, ge=1, le=settings.MAX_PAGE_SIZE, description="Items per page")
Q_ORDER = Query("asc", pattern="^(asc|desc)$", description="Sort direction: asc or desc")


def _page(items, total, page, page_size, total_pages, schema):
    return PaginatedResponse[schema](
        items=items, total=total, page=page, page_size=page_size, total_pages=total_pages
    )


def _or_404(row, kind: str, identifier: str):
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{kind} '{identifier}' not found.")
    return row


# Planets
@dataclass
class PlanetFilters:
    # Query parameters of GET /planets, passed to the catalog as keyword arguments.
    page: int = Q_PAGE
    page_size: int = Q_SIZE
    search: Optional[str] = Query(None, description="Search text across planet, system, and star names")
    planet_class: Optional[str] = Query(None, description="Planet classification (Terrestrial, Super-Earth, etc.)")
    habitability_zone_est: Optional[str] = Query(None, description="Habitability regime")
    discovery_method: Optional[str] = Query(None, description="Detection method (Transit, Radial Velocity, etc.)")
    discovery_year: Optional[int] = Query(None, description="Discovery year")
    discovery_facility: Optional[str] = Query(None, description="Observatory / Facility")
    min_radius_earth: Optional[float] = Query(None, description="Minimum radius in Earth radii")
    max_radius_earth: Optional[float] = Query(None, description="Maximum radius in Earth radii")
    min_mass_earth: Optional[float] = Query(None, description="Minimum mass in Earth masses")
    max_mass_earth: Optional[float] = Query(None, description="Maximum mass in Earth masses")
    min_period_days: Optional[float] = Query(None, description="Minimum orbital period in days")
    max_period_days: Optional[float] = Query(None, description="Maximum orbital period in days")
    min_equilibrium_temp_k: Optional[float] = Query(None, description="Minimum equilibrium temperature in Kelvin")
    max_equilibrium_temp_k: Optional[float] = Query(None, description="Maximum equilibrium temperature in Kelvin")
    min_distance_pc: Optional[float] = Query(None, description="Minimum distance from Earth in parsecs")
    max_distance_pc: Optional[float] = Query(None, description="Maximum distance from Earth in parsecs")
    system_name: Optional[str] = Query(None, description="Host system name filter")
    star_name: Optional[str] = Query(None, description="Host star name filter")
    sort_by: Literal["name", "period", "radius", "mass", "temp", "distance", "year"] = Query("name")
    order: str = Q_ORDER


@planets.get("", response_model=PaginatedResponse[PlanetSummary], summary="List and filter exoplanets")
def list_planets(filters: PlanetFilters = Depends(), db: Session = Depends(get_db)):
    """
    Retrieve a paginated, filterable, and sortable collection of confirmed exoplanets.
    """
    items, total, pages = catalog.get_planets(db=db, **asdict(filters))
    return _page(items, total, filters.page, filters.page_size, pages, PlanetSummary)


@planets.get("/{id_or_name}", response_model=PlanetDetail, summary="Get individual planet details")
def get_planet(id_or_name: str, db: Session = Depends(get_db)):
    """
    Retrieve full details for a single planet by integer ID or unique name.
    Includes nested relations for host star, system, and discovery records.
    """
    return _or_404(catalog.get_planet_by_id_or_name(db=db, identifier=id_or_name), "Planet", id_or_name)


# Systems
@systems.get("", response_model=PaginatedResponse[SystemSummary], summary="List and filter planetary systems")
def list_systems(
    page: int = Q_PAGE,
    page_size: int = Q_SIZE,
    search: Optional[str] = Query(None, description="Search text by system name"),
    min_planets: Optional[int] = Query(None, description="Minimum number of confirmed planets"),
    max_distance_pc: Optional[float] = Query(None, description="Maximum distance from Earth in parsecs"),
    is_circumbinary: Optional[bool] = Query(None, description="Circumbinary filter"),
    sort_by: Literal["name", "distance", "planets", "stars"] = Query("name"),
    order: str = Q_ORDER,
    db: Session = Depends(get_db),
):
    """
    Retrieve paginated and filterable planetary systems.
    """
    items, total, pages = catalog.get_systems(
        db=db, page=page, page_size=page_size, search=search, min_planets=min_planets,
        max_distance_pc=max_distance_pc, is_circumbinary=is_circumbinary, sort_by=sort_by, order=order,
    )
    return _page(items, total, page, page_size, pages, SystemSummary)


@systems.get("/{id_or_name}", response_model=SystemDetail, summary="Get individual system details")
def get_system(id_or_name: str, db: Session = Depends(get_db)):
    """
    Retrieve full details of a planetary system with all constituent stars and orbiting planets.
    """
    return _or_404(catalog.get_system_by_id_or_name(db=db, identifier=id_or_name), "System", id_or_name)


# Stars
@stars.get("", response_model=PaginatedResponse[StarSummary], summary="List and filter host stars")
def list_stars(
    page: int = Q_PAGE,
    page_size: int = Q_SIZE,
    search: Optional[str] = Query(None, description="Search star by name"),
    spectral_type: Optional[str] = Query(None, description="Spectral class filter prefix (e.g. 'M', 'G', 'K')"),
    min_mass_solar: Optional[float] = Query(None, description="Minimum mass in Solar masses"),
    max_mass_solar: Optional[float] = Query(None, description="Maximum mass in Solar masses"),
    min_temp_k: Optional[float] = Query(None, description="Minimum effective temperature in Kelvin"),
    max_temp_k: Optional[float] = Query(None, description="Maximum effective temperature in Kelvin"),
    sort_by: Literal["name", "teff", "mass", "radius"] = Query("name"),
    order: str = Q_ORDER,
    db: Session = Depends(get_db),
):
    """
    Retrieve paginated host stars with astrophysical properties.
    """
    items, total, pages = catalog.get_stars(
        db=db, page=page, page_size=page_size, search=search, spectral_type=spectral_type,
        min_mass_solar=min_mass_solar, max_mass_solar=max_mass_solar,
        min_temp_k=min_temp_k, max_temp_k=max_temp_k, sort_by=sort_by, order=order,
    )
    return _page(items, total, page, page_size, pages, StarSummary)


@stars.get("/{id_or_name}", response_model=StarDetail, summary="Get individual star details")
def get_star(id_or_name: str, db: Session = Depends(get_db)):
    """
    Retrieve full details for a single host star including all orbiting planets.
    """
    return _or_404(catalog.get_star_by_id_or_name(db=db, identifier=id_or_name), "Star", id_or_name)


# Stats
@stats.get("", response_model=StatsResponse, summary="Get catalog aggregate metrics")
def get_stats(db: Session = Depends(get_db)):
    """
    Retrieve comprehensive aggregate metrics, class distributions,
    habitability counts, detection methods, and discovery timeline.
    """
    return catalog.get_aggregate_stats(db=db)


# AI Q&A
@ai.post("/chat", response_model=AIChatResponse)
async def chat_exoplanet_ai(request: AIChatRequest) -> AIChatResponse:
    """
    Answer an independent factual question about a specific exoplanet.
    Restricted to the selected planet and its associated star, system, and discovery records.
    """
    answer = await answer_planet_question(
        message=request.message, planet_name=request.planet_name, provider=request.provider
    )
    used = providers.describe(request.provider)
    return AIChatResponse(
        message=request.message,
        response=answer,
        provider=request.provider or providers.list_providers()["default"],
        model=used["model"] or None,
    )


@ai.get("/providers", response_model=AIProvidersResponse, summary="List selectable AI providers")
def list_ai_providers() -> dict:
    """Local and cloud providers with their models and availability, plus the server default. No secrets."""
    return providers.list_providers()


for _router in (planets, systems, stars, stats, ai):
    api_router.include_router(_router)
