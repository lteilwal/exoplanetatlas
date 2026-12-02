# Pydantic response models shared by the REST API and the MCP server.
from __future__ import annotations

from datetime import datetime
from typing import Generic, List, Literal, Optional, TypeVar

from pydantic import BaseModel, ConfigDict, Field


T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    """Standard generic envelope for paginated list responses."""
    model_config = ConfigDict(from_attributes=True)

    items: List[T] = Field(..., description="List of items for the current page")
    total: int = Field(..., description="Total number of items matching filter criteria")
    page: int = Field(..., description="Current page number (1-indexed)")
    page_size: int = Field(..., description="Number of items per page")
    total_pages: int = Field(..., description="Total number of available pages")


class StatsResponse(BaseModel):
    """Overall dataset summary statistics."""
    total_planets: int
    total_systems: int
    total_stars: int
    multi_planet_systems: int
    planet_class_distribution: dict[str, int]
    habitability_zone_distribution: dict[str, int]
    discovery_method_distribution: dict[str, int]
    discovery_timeline: dict[int, int]


class DiscoveryBase(BaseModel):
    """Base fields for Discovery."""
    discovery_method: str = Field(..., description="Detection technique (e.g. Transit, Radial Velocity)")
    discovery_year: Optional[int] = Field(None, description="Year of publication")
    discovery_facility: Optional[str] = Field(None, description="Observatory / Mission facility")
    discovery_instrument: Optional[str] = Field(None, description="Instrument name")
    discovery_locale: Optional[str] = Field(None, description="'Space' or 'Ground'")
    publication_date: Optional[str] = Field(None, description="Publication date (YYYY-MM)")
    reference_name: Optional[str] = Field(None, description="Bibliographic ADS reference")


class DiscoveryRead(DiscoveryBase):
    """Schema for returning Discovery information."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    planet_id: int
    created_at: datetime
    updated_at: datetime


class StarBase(BaseModel):
    """Base fields for Star."""
    name: str = Field(..., description="Canonical host star name")
    spectral_type: Optional[str] = Field(None, description="MK Spectral type")
    effective_temp_k: Optional[float] = Field(None, description="Effective temperature (K)")
    radius_solar: Optional[float] = Field(None, description="Radius (R_Sun)")
    mass_solar: Optional[float] = Field(None, description="Mass (M_Sun)")
    metallicity_dex: Optional[float] = Field(None, description="Metallicity [Fe/H] (dex)")
    surface_gravity_logg: Optional[float] = Field(None, description="log(g) surface gravity (cgs)")
    luminosity_log_solar: Optional[float] = Field(None, description="log10(L_Sun)")
    age_gyr: Optional[float] = Field(None, description="Age (Gyr)")
    density_g_cm3: Optional[float] = Field(None, description="Density (g/cm³)")
    rotation_period_days: Optional[float] = Field(None, description="Rotation period (days)")
    v_sin_i_km_s: Optional[float] = Field(None, description="Projected rotational velocity (km/s)")
    radial_velocity_km_s: Optional[float] = Field(None, description="Radial velocity (km/s)")
    hd_id: Optional[str] = Field(None, description="HD catalog identifier")
    hip_id: Optional[str] = Field(None, description="Hipparcos identifier")
    tic_id: Optional[str] = Field(None, description="TESS Input Catalog ID")
    gaia_dr2_id: Optional[str] = Field(None, description="Gaia DR2 ID")
    gaia_dr3_id: Optional[str] = Field(None, description="Gaia DR3 ID")


class StarSummary(StarBase):
    """Concise star schema for lists and embedded views."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    system_id: int


class StarDetail(StarBase):
    """Full detail star view including orbiting planets."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    system_id: int
    created_at: datetime
    updated_at: datetime
    planets: List["PlanetSummary"] = Field(default_factory=list)


class SystemBase(BaseModel):
    """Base fields for System."""
    name: str = Field(..., description="Canonical system identifier")

    # Coordinates & Kinematics
    ra: Optional[float] = Field(None, description="Right Ascension (deg)")
    dec: Optional[float] = Field(None, description="Declination (deg)")
    distance_pc: Optional[float] = Field(None, description="Distance from Earth (pc)")
    parallax_mas: Optional[float] = Field(None, description="Trigonometric parallax (mas)")
    proper_motion_mas_yr: Optional[float] = Field(None, description="Proper motion (mas/yr)")
    proper_motion_ra: Optional[float] = Field(None, description="Proper motion in RA (mas/yr)")
    proper_motion_dec: Optional[float] = Field(None, description="Proper motion in Dec (mas/yr)")

    # Architecture & Counts
    star_count: Optional[int] = Field(1, description="Number of stars")
    planet_count: Optional[int] = Field(1, description="Number of confirmed planets")
    moon_count: Optional[int] = Field(0, description="Number of confirmed moons")
    is_circumbinary: Optional[bool] = Field(False, description="Circumbinary flag")

    # Multi-band Photometry
    v_mag: Optional[float] = Field(None, description="Johnson V magnitude")
    b_mag: Optional[float] = Field(None, description="Johnson B magnitude")
    j_mag: Optional[float] = Field(None, description="2MASS J magnitude")
    h_mag: Optional[float] = Field(None, description="2MASS H magnitude")
    k_mag: Optional[float] = Field(None, description="2MASS Ks magnitude")
    gaia_mag: Optional[float] = Field(None, description="Gaia G magnitude")
    tess_mag: Optional[float] = Field(None, description="TESS magnitude")
    kepler_mag: Optional[float] = Field(None, description="Kepler magnitude")


class SystemSummary(SystemBase):
    """Concise system representation for list views and nested references."""
    model_config = ConfigDict(from_attributes=True)

    id: int


class SystemDetail(SystemBase):
    """Full detail view of a system with all its stars and orbiting planets."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime

    stars: List["StarSummary"] = Field(default_factory=list)
    planets: List["PlanetSummary"] = Field(default_factory=list)


class PlanetBase(BaseModel):
    """Core fields for Planet."""
    name: str = Field(..., description="Canonical exoplanet name")
    planet_letter: Optional[str] = Field(None, description="Letter suffix (b, c, d...)")
    is_controversial: bool = Field(False, description="Controversy flag")

    # Orbital Dynamics
    orbital_period_days: Optional[float] = Field(None, description="Orbital period in days")
    semi_major_axis_au: Optional[float] = Field(None, description="Semi-major axis in AU")
    eccentricity: Optional[float] = Field(None, description="Orbital eccentricity")
    inclination_deg: Optional[float] = Field(None, description="Orbital inclination in degrees")
    longitude_periastron_deg: Optional[float] = Field(None, description="Argument of periastron in degrees")
    periastron_passage_days: Optional[float] = Field(None, description="Time of periastron passage (BJD)")

    # Physical Dimensions & Mass
    radius_earth: Optional[float] = Field(None, description="Planet radius in Earth radii")
    radius_jupiter: Optional[float] = Field(None, description="Planet radius in Jupiter radii")
    mass_earth: Optional[float] = Field(None, description="Planet mass in Earth masses")
    mass_jupiter: Optional[float] = Field(None, description="Planet mass in Jupiter masses")
    best_mass_earth: Optional[float] = Field(None, description="Best-estimate mass in Earth masses")
    best_mass_jupiter: Optional[float] = Field(None, description="Best-estimate mass in Jupiter masses")
    mass_provenance: Optional[str] = Field(None, description="Mass provenance ('Mass' or 'Msini')")
    msini_earth: Optional[float] = Field(None, description="Minimum mass M*sin(i) in Earth masses")
    msini_jupiter: Optional[float] = Field(None, description="Minimum mass M*sin(i) in Jupiter masses")
    density_g_cm3: Optional[float] = Field(None, description="Mean bulk density in g/cm³")

    # Thermodynamics & Insolation
    equilibrium_temp_k: Optional[float] = Field(None, description="Equilibrium temperature in Kelvin")
    insolation_earth: Optional[float] = Field(None, description="Stellar insolation flux in Earth units")

    # Transit & Observables
    transit_duration_hours: Optional[float] = Field(None, description="Transit duration in hours")
    transit_depth_percent: Optional[float] = Field(None, description="Transit depth in percent")
    transit_midpoint_days: Optional[float] = Field(None, description="Transit midpoint in BJD")
    impact_parameter: Optional[float] = Field(None, description="Impact parameter b")
    ratio_planet_to_star_radius: Optional[float] = Field(None, description="Rp / R_star ratio")
    radial_velocity_amplitude_m_s: Optional[float] = Field(None, description="RV semi-amplitude K in m/s")

    # Derived Classifications
    planet_class: Optional[str] = Field(None, description="Classification (Terrestrial, Super-Earth, etc.)")
    habitability_zone_est: Optional[str] = Field(None, description="Habitability regime")

    # Detection Flags
    tran_flag: bool = Field(False, description="Transit detection flag")
    rv_flag: bool = Field(False, description="Radial velocity detection flag")
    ttv_flag: bool = Field(False, description="TTV flag")
    ptv_flag: bool = Field(False, description="PTV flag")
    ast_flag: bool = Field(False, description="Astrometry flag")
    micro_flag: bool = Field(False, description="Microlensing flag")
    ima_flag: bool = Field(False, description="Direct imaging flag")


class PlanetSummary(PlanetBase):
    """Concise planet representation for lists and embedded relations."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    system_id: int
    star_id: Optional[int] = None
    discovery: Optional[DiscoveryRead] = None


class PlanetDetail(PlanetBase):
    """Complete exoplanet view with nested star, system, and discovery records."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    system_id: int
    star_id: Optional[int] = None
    created_at: datetime
    updated_at: datetime

    discovery: Optional[DiscoveryRead] = None
    star: Optional[StarSummary] = None
    system: Optional[SystemSummary] = None


class AIChatRequest(BaseModel): # Question about current exoplanet
    message: str = Field(..., min_length=2, max_length=1000)
    planet_name: str = Field(..., description="Currently selected planet")
    provider: Optional[Literal["local", "cloud"]] = Field(None, description="LLM to use; omitted = server default")


class AIUsage(BaseModel):
    # None = the provider did not report it (not the same as 0).
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    cost_usd: Optional[float] = Field(None, description="Estimated API cost; needs LLM_PRICING and reported usage")
    cost_basis: str = Field("usage_unavailable", description="priced | no_pricing_configured | usage_unavailable | local")


class AIChatResponse(BaseModel): # Conversational answer generated via MCP database tools
    message: str = Field(..., description="Original user message")
    response: str = Field(..., description="Grounded response")
    provider: Optional[str] = Field(None, description="Provider that answered (local or cloud)")
    model: Optional[str] = Field(None, description="Model name used by that provider")
    usage: Optional[AIUsage] = Field(None, description="Token usage and cost of this question (all model calls)")
    latency_ms: Optional[float] = Field(None, description="Total time to produce the answer")


class AIProviderInfo(BaseModel):
    id: Literal["local", "cloud"]
    label: str
    model: str
    available: bool = Field(..., description="Configured and usable (no network check)")


class AIProvidersResponse(BaseModel):
    default: Optional[str] = Field(None, description="Provider used when a request names none")
    providers: List[AIProviderInfo]


# Resolve forward references (StarDetail and SystemDetail nest PlanetSummary / StarSummary)
StarDetail.model_rebuild()
SystemDetail.model_rebuild()
