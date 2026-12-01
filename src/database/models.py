# ORM models: Base (id, created_at, updated_at on every table), System, Star, Planet, Discovery.
from __future__ import annotations

from datetime import datetime, timezone
from typing import List

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    # Base class for all SQLAlchemy ORM models

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class System(Base):
    """
    Planetary System entity.
    Represents a host system containing one or more stars and orbiting planets.
    """
    __tablename__ = "systems"

    # Primary identification
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)

    # Coordinates & Kinematics (ICRS J2000)
    ra: Mapped[float | None] = mapped_column(Float, index=True, nullable=True, doc="Right Ascension (deg)")
    dec: Mapped[float | None] = mapped_column(Float, index=True, nullable=True, doc="Declination (deg)")
    distance_pc: Mapped[float | None] = mapped_column(Float, index=True, nullable=True, doc="Distance from Sun (pc)")
    parallax_mas: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Trigonometric parallax (mas)")
    proper_motion_mas_yr: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Total proper motion (mas/yr)")
    proper_motion_ra: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Proper motion in RA (mas/yr)")
    proper_motion_dec: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Proper motion in Dec (mas/yr)")

    # System Multiplicity & Architecture
    star_count: Mapped[int | None] = mapped_column(Integer, default=1, nullable=True, doc="Number of stars in system")
    planet_count: Mapped[int | None] = mapped_column(Integer, default=1, index=True, nullable=True, doc="Number of confirmed planets")
    moon_count: Mapped[int | None] = mapped_column(Integer, default=0, nullable=True, doc="Number of confirmed moons")
    is_circumbinary: Mapped[bool | None] = mapped_column(Boolean, default=False, index=True, nullable=True, doc="Circumbinary flag")

    # Multi-band Photometry (apparent magnitudes)
    v_mag: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Johnson V magnitude")
    b_mag: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Johnson B magnitude")
    j_mag: Mapped[float | None] = mapped_column(Float, nullable=True, doc="2MASS J magnitude")
    h_mag: Mapped[float | None] = mapped_column(Float, nullable=True, doc="2MASS H magnitude")
    k_mag: Mapped[float | None] = mapped_column(Float, nullable=True, doc="2MASS Ks magnitude")
    gaia_mag: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Gaia G magnitude")
    tess_mag: Mapped[float | None] = mapped_column(Float, nullable=True, doc="TESS magnitude")
    kepler_mag: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Kepler magnitude")

    # Relationships
    stars: Mapped[List[Star]] = relationship(
        "Star",
        back_populates="system",
        cascade="all, delete-orphan",
        order_by="Star.name",
    )
    planets: Mapped[List[Planet]] = relationship(
        "Planet",
        back_populates="system",
        cascade="all, delete-orphan",
        order_by="Planet.name",
    )

    def __repr__(self) -> str:
        return f"<System id={self.id} name='{self.name}' planets={self.planet_count} dist={self.distance_pc}pc>"


class Star(Base):
    """
    Host Star entity.
    Represents an individual star belonging to a planetary system.
    """
    __tablename__ = "stars"

    # System Foreign Key
    system_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("systems.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )

    # Identifiers
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    hd_id: Mapped[str | None] = mapped_column(String(50), nullable=True, doc="Henry Draper ID")
    hip_id: Mapped[str | None] = mapped_column(String(50), nullable=True, doc="Hipparcos ID")
    tic_id: Mapped[str | None] = mapped_column(String(50), nullable=True, doc="TESS Input Catalog ID")
    gaia_dr2_id: Mapped[str | None] = mapped_column(String(50), nullable=True, doc="Gaia DR2 Source ID")
    gaia_dr3_id: Mapped[str | None] = mapped_column(String(50), nullable=True, doc="Gaia DR3 Source ID")

    # Astrophysical Properties
    spectral_type: Mapped[str | None] = mapped_column(String(50), index=True, nullable=True, doc="Spectral Type (e.g. G2V)")
    effective_temp_k: Mapped[float | None] = mapped_column(Float, index=True, nullable=True, doc="Effective Temperature (K)")
    radius_solar: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Radius (R_Sun)")
    mass_solar: Mapped[float | None] = mapped_column(Float, index=True, nullable=True, doc="Mass (M_Sun)")
    metallicity_dex: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Metallicity [Fe/H] (dex)")
    surface_gravity_logg: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Surface gravity log(g) (cgs)")
    luminosity_log_solar: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Luminosity log10(L_Sun)")
    age_gyr: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Stellar age (Gyr)")
    density_g_cm3: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Mean stellar density (g/cm³)")

    # Kinematics & Rotation
    rotation_period_days: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Rotation period (days)")
    v_sin_i_km_s: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Rotational velocity v*sin(i) (km/s)")
    radial_velocity_km_s: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Radial velocity (km/s)")

    # Relationships
    system: Mapped[System] = relationship("System", back_populates="stars")
    planets: Mapped[List[Planet]] = relationship(
        "Planet",
        back_populates="star",
        order_by="Planet.name",
    )

    def __repr__(self) -> str:
        return f"<Star id={self.id} name='{self.name}' spec='{self.spectral_type}' teff={self.effective_temp_k}K>"


class Planet(Base):
    """
    Exoplanet entity.
    Represents a confirmed planet, its orbital parameters, physical properties,
    and observational signatures.
    """
    __tablename__ = "planets"

    # Foreign Keys
    system_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("systems.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    star_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("stars.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    # Identifiers
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    planet_letter: Mapped[str | None] = mapped_column(String(10), nullable=True, doc="Letter suffix (b, c, d...)")
    is_controversial: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Orbital Dynamics
    orbital_period_days: Mapped[float | None] = mapped_column(Float, index=True, nullable=True, doc="Orbital period (days)")
    semi_major_axis_au: Mapped[float | None] = mapped_column(Float, index=True, nullable=True, doc="Semi-major axis (AU)")
    eccentricity: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Orbital eccentricity")
    inclination_deg: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Inclination (deg)")
    longitude_periastron_deg: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Argument of periastron (deg)")
    periastron_passage_days: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Time of periastron (days/BJD)")

    # Physical Dimensions & Mass
    radius_earth: Mapped[float | None] = mapped_column(Float, index=True, nullable=True, doc="Radius (R_Earth)")
    radius_jupiter: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Radius (R_Jupiter)")
    mass_earth: Mapped[float | None] = mapped_column(Float, index=True, nullable=True, doc="Mass (M_Earth)")
    mass_jupiter: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Mass (M_Jupiter)")
    best_mass_earth: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Best mass estimate (M_Earth)")
    best_mass_jupiter: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Best mass estimate (M_Jupiter)")
    mass_provenance: Mapped[str | None] = mapped_column(String(50), nullable=True, doc="Mass provenance ('Mass', 'Msini')")
    msini_earth: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Minimum mass (M*sin(i)) in Earth masses")
    msini_jupiter: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Minimum mass (M*sin(i)) in Jupiter masses")
    density_g_cm3: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Mean bulk density (g/cm³)")

    # Thermodynamics & Insolation
    equilibrium_temp_k: Mapped[float | None] = mapped_column(Float, index=True, nullable=True, doc="Equilibrium Temp (K)")
    insolation_earth: Mapped[float | None] = mapped_column(Float, index=True, nullable=True, doc="Insolation Flux (F_Earth)")

    # Transit & Radial Velocity Observables
    transit_duration_hours: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Transit duration (hours)")
    transit_depth_percent: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Transit depth (%)")
    transit_midpoint_days: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Mid-transit epoch (BJD)")
    impact_parameter: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Impact parameter b")
    ratio_planet_to_star_radius: Mapped[float | None] = mapped_column(Float, nullable=True, doc="Rp / R_star")
    radial_velocity_amplitude_m_s: Mapped[float | None] = mapped_column(Float, nullable=True, doc="RV semi-amplitude K (m/s)")

    # Derived Classifications
    planet_class: Mapped[str | None] = mapped_column(
        String(50),
        index=True,
        nullable=True,
        doc="Morphological class (Terrestrial, Super-Earth, Sub-Neptune, Neptune-like, Gas Giant)",
    )
    habitability_zone_est: Mapped[str | None] = mapped_column(
        String(50),
        index=True,
        nullable=True,
        doc="Insolation regime (Conservative HZ, Optimistic HZ, Hot Zone, Cold Zone)",
    )

    # Detection Flags
    tran_flag: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    rv_flag: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    ttv_flag: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    ptv_flag: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    ast_flag: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    micro_flag: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    ima_flag: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)

    # Relationships
    system: Mapped[System] = relationship("System", back_populates="planets")
    star: Mapped[Star | None] = relationship("Star", back_populates="planets")
    discovery: Mapped[Discovery | None] = relationship(
        "Discovery",
        back_populates="planet",
        uselist=False,
        cascade="all, delete-orphan",
    )

    def __repr__(self) -> str:
        return f"<Planet id={self.id} name='{self.name}' class='{self.planet_class}' period={self.orbital_period_days}d>"


class Discovery(Base):
    """
    Discovery metadata entity.
    Stores how, when, and where a planet was detected.
    """
    __tablename__ = "discoveries"

    # Planet Foreign Key (1-to-1 relationship)
    planet_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("planets.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )

    # Discovery Details
    discovery_method: Mapped[str] = mapped_column(
        String(100),
        index=True,
        nullable=False,
        doc="Detection method (e.g. Transit, Radial Velocity)",
    )
    discovery_year: Mapped[int | None] = mapped_column(
        Integer,
        index=True,
        nullable=True,
        doc="Year of confirmation publication",
    )
    discovery_facility: Mapped[str | None] = mapped_column(
        String(200),
        index=True,
        nullable=True,
        doc="Observatory / Space Telescope",
    )
    discovery_instrument: Mapped[str | None] = mapped_column(
        String(200),
        nullable=True,
        doc="Detecting instrument / spectrograph",
    )
    discovery_locale: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        doc="'Space' or 'Ground'",
    )
    publication_date: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True,
        doc="Publication date (YYYY-MM)",
    )
    reference_name: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        doc="Bibliographic ADS reference key",
    )

    # Relationship
    planet: Mapped[Planet] = relationship("Planet", back_populates="discovery")

    def __repr__(self) -> str:
        return f"<Discovery planet_id={self.planet_id} method='{self.discovery_method}' year={self.discovery_year}>"
