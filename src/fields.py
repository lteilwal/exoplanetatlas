# Single field table: NASA column -> entity, database attribute, dtype, unit, description.
# The NASA query, dtypes, CSV column order, ingestion mapping, data dictionary and AI definitions all read FIELDS.
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class Field:
    col: str  # NASA column, or derived column produced by the pipeline
    entity: str  # planet | star | system | discovery
    attr: str | None  # database attribute; None = not stored in the database
    dtype: str  # pandas nullable dtype
    unit: str
    desc: str
    note: str = ""
    derived: bool = False  # computed by the pipeline, not fetched from NASA

    @property
    def ingest(self) -> bool:
        return self.attr is not None


def F(*args: Any, derived: bool = False) -> Field:
    return Field(*args, derived=derived)


FIELDS: list[Field] = [
    F("pl_name", "planet", "name", "string", "", "Planet name as listed in the NASA Exoplanet Archive. Typically formatted as '<star> <letter>' (e.g. TRAPPIST-1 e, Kepler-186 f)."),
    F("pl_letter", "planet", "planet_letter", "string", "", "Planet letter suffix (b, c, d, e, etc.) assigned in order of discovery."),
    F("pl_controv_flag", "planet", "is_controversial", "Int8", "", "Controversy flag: 1 = planet confirmation is debated/questioned in literature; 0 = confirmed."),
    F("tran_flag", "planet", "tran_flag", "Int8", "", "Transit flag: 1 = planet transits its host star as observed from Earth; 0 = no transit detected."),
    F("rv_flag", "planet", "rv_flag", "Int8", "", "Radial velocity flag: 1 = planet detected via Doppler/RV spectroscopy; 0 = not detected via RV."),
    F("ttv_flag", "planet", "ttv_flag", "Int8", "", "Transit Timing Variation flag: 1 = timing variations confirmed; 0 = no confirmed TTVs."),
    F("ptv_flag", "planet", "ptv_flag", "Int8", "", "Planet Transit Timing Variations flag: 1 = timing variations detected in planetary transits."),
    F("ast_flag", "planet", "ast_flag", "Int8", "", "Astrometry flag: 1 = planet detected via astrometric wobble of the host star."),
    F("micro_flag", "planet", "micro_flag", "Int8", "", "Microlensing flag: 1 = planet detected via gravitational microlensing."),
    F("ima_flag", "planet", "ima_flag", "Int8", "", "Direct imaging flag: 1 = planet detected via direct optical/infrared imaging."),
    F("pl_orbper", "planet", "orbital_period_days", "float64", "days", "Orbital period: the time required for the planet to complete one full revolution around its star."),
    F("pl_orbsmax", "planet", "semi_major_axis_au", "float64", "AU", "Semi-major axis: the longest semi-diameter of the planet's elliptical orbit."),
    F("pl_orbeccen", "planet", "eccentricity", "float64", "", "Orbital eccentricity: deviation of the orbit from a perfect circle (0 = circular, 0 < e < 1 = elliptical)."),
    F("pl_orbincl", "planet", "inclination_deg", "float64", "deg", "Orbital inclination: angle of the orbital plane relative to the plane of the sky (90 deg = edge-on)."),
    F("pl_orblper", "planet", "longitude_periastron_deg", "float64", "deg", "Longitude / argument of periastron: angular distance of the periastron from the ascending node.", "Guide describes the argument relative to the ascending node; verify the selected NASA table convention."),
    F("pl_orbtper", "planet", "periastron_passage_days", "float64", "days", "Time of periastron passage: Barycentric Julian Date at closest approach.", "Guide identifies this as Barycentric Julian Date; check the time standard such as BJD_TDB when available."),
    F("pl_orbtper_systemref", "planet", None, "string", "", "Time reference system used for the periastron passage ephemeris (e.g. BJD_TDB).", "Examples include BJD_TDB; only interpret when supplied by the source."),
    F("pl_rade", "planet", "radius_earth", "float64", "R_Earth", "Planet equatorial radius measured in Earth radii (1 R_Earth = 6,378.137 km)."),
    F("pl_radj", "planet", "radius_jupiter", "float64", "R_Jupiter", "Planet equatorial radius measured in Jupiter radii (1 R_Jupiter = 71,492 km)."),
    F("pl_masse", "planet", "mass_earth", "float64", "M_Earth", "Planet mass measured in Earth masses (1 M_Earth = 5.9722 x 10^24 kg).", "Interpret according to source measurement/provenance."),
    F("pl_massj", "planet", "mass_jupiter", "float64", "M_Jupiter", "Planet mass measured in Jupiter masses (1 M_Jupiter = 1.89813 x 10^27 kg = 317.8 M_Earth).", "Interpret according to source measurement/provenance."),
    F("pl_bmasse", "planet", "best_mass_earth", "float64", "M_Earth", "Best-estimate planet mass in Earth masses (true mass or m*sin(i) lower limit).", "May be true mass or minimum-mass estimate; inspect mass_provenance."),
    F("pl_bmassj", "planet", "best_mass_jupiter", "float64", "M_Jupiter", "Best-estimate planet mass in Jupiter masses (true mass or m*sin(i) lower limit).", "May be true mass or minimum-mass estimate; inspect mass_provenance."),
    F("pl_bmassprov", "planet", "mass_provenance", "string", "", "Provenance of the best-estimate mass: 'Mass' (true mass), 'Msini' (minimum mass), etc."),
    F("pl_msinie", "planet", "msini_earth", "float64", "M_Earth", "Minimum mass (m * sin(i)) in Earth masses derived from radial velocity measurements.", "Not necessarily the true mass."),
    F("pl_msinij", "planet", "msini_jupiter", "float64", "M_Jupiter", "Minimum mass (m * sin(i)) in Jupiter masses derived from radial velocity measurements.", "Not necessarily the true mass."),
    F("pl_dens", "planet", "density_g_cm3", "float64", "g/cm³", "Mean bulk density of the planet computed from mass and radius.", "Missing values are filled from calc_density at ingestion."),
    F("pl_eqt", "planet", "equilibrium_temp_k", "float64", "K", "Equilibrium temperature: blackbody surface temperature assuming uniform heat redistribution and zero albedo.", "Not a measured surface temperature."),
    F("pl_insol", "planet", "insolation_earth", "float64", "F_Earth", "Insolation flux: stellar irradiance received at the top of the atmosphere relative to Earth solar flux.", "Does not alone establish habitability."),
    F("pl_trandur", "planet", "transit_duration_hours", "float64", "hours", "Transit duration: total elapsed time from transit ingress to egress."),
    F("pl_trandep", "planet", "transit_depth_percent", "float64", "%", "Transit depth: percentage decrease in stellar flux during mid-transit.", "Guide documents percent; verify whether the processed CSV stores a fraction or percentage before interpreting values."),
    F("pl_tranmid", "planet", "transit_midpoint_days", "float64", "days", "Transit mid-point epoch in Barycentric Julian Date.", "Guide identifies a Barycentric Julian Date time; check the time standard when available."),
    F("pl_tranmid_systemref", "planet", None, "string", "", "Time standard reference for the transit midpoint (e.g. BJD_TDB)."),
    F("pl_ratror", "planet", "ratio_planet_to_star_radius", "float64", "", "Ratio of planet radius to stellar radius (Rp / R_star)."),
    F("pl_ratdor", "planet", None, "float64", "", "Ratio of orbital semi-major axis to stellar radius (a / R_star)."),
    F("pl_imppar", "planet", "impact_parameter", "float64", "", "Impact parameter (b): projected distance between planet and stellar centers at transit center in stellar radii.", "Guide gives a transit-geometry definition; the simplified b <= 1 condition assumes the relevant transit geometry and should not be overgeneralized."),
    F("pl_occdep", "planet", None, "float64", "%", "Occultation / secondary eclipse depth: fractional brightness decrease when planet passes behind the host star.", "Confirm the stored scale in the processed data."),
    F("pl_rvamp", "planet", "radial_velocity_amplitude_m_s", "float64", "m/s", "Radial velocity semi-amplitude (K) induced on the host star by the orbiting planet.", "Verify source definition/table availability."),
    F("pl_projobliq", "planet", None, "float64", "deg", "Projected sky obliquity (lambda): angle between stellar spin axis and planetary orbital axis."),
    F("pl_trueobliq", "planet", None, "float64", "deg", "True 3D stellar obliquity (psi): true angle between stellar spin and orbital angular momentum vectors."),
    F("pl_angsep", "planet", None, "float64", "arcsec", "Angular separation between planet and host star on the plane of the sky."),
    F("pl_nespec", "planet", None, "Int16", "", "Number of emission / secondary eclipse spectra available in the archive."),
    F("pl_ntranspec", "planet", None, "Int16", "", "Number of transmission spectra available in the archive."),
    F("pl_ndispec", "planet", None, "Int16", "", "Number of direct-imaging spectra available in the archive."),
    F("pl_pubdate", "planet", None, "string", "", "Publication date of the planet's reference parameters (YYYY-MM)."),
    F("hostname", "star", "name", "string", "", "Canonical primary name of the host star."),
    F("hd_name", "star", "hd_id", "string", "", "Henry Draper Catalog identifier for the host star."),
    F("hip_name", "star", "hip_id", "string", "", "Hipparcos Catalog identifier for the host star."),
    F("tic_id", "star", "tic_id", "string", "", "TESS Input Catalog (TIC) source identifier for the host star."),
    F("gaia_dr2_id", "star", "gaia_dr2_id", "string", "", "Gaia Data Release 2 (DR2) source identifier for the host star."),
    F("gaia_dr3_id", "star", "gaia_dr3_id", "string", "", "Gaia Data Release 3 (DR3) source identifier for the host star."),
    F("st_spectype", "star", "spectral_type", "string", "", "Stellar spectral classification (e.g. G2V, M3.5V, K1IV)."),
    F("st_teff", "star", "effective_temp_k", "float64", "K", "Stellar effective temperature (photospheric blackbody temperature)."),
    F("st_rad", "star", "radius_solar", "float64", "R_Sun", "Stellar photospheric radius in solar radii (1 R_Sun = 695,700 km)."),
    F("st_mass", "star", "mass_solar", "float64", "M_Sun", "Stellar mass in solar masses (1 M_Sun = 1.98847 x 10^30 kg)."),
    F("st_met", "star", "metallicity_dex", "float64", "dex", "Stellar metallicity [Fe/H]: logarithmic ratio of iron-to-hydrogen relative to the Sun.", "Confirm exact source definition."),
    F("st_logg", "star", "surface_gravity_logg", "float64", "log10(cm/s²)", "Stellar surface gravity in base-10 logarithmic cgs units (log10(cm/s²))."),
    F("st_lum", "star", "luminosity_log_solar", "float64", "log10(L_Sun)", "Stellar bolometric luminosity in base-10 logarithmic solar luminosities (log10(L_Sun))."),
    F("st_age", "star", "age_gyr", "float64", "Gyr", "Estimated stellar age since zero-age main sequence (ZAMS).", "Often model-dependent and uncertain."),
    F("st_dens", "star", "density_g_cm3", "float64", "g/cm³", "Mean bulk density of the host star."),
    F("st_rotp", "star", "rotation_period_days", "float64", "days", "Stellar equatorial rotation period."),
    F("st_vsin", "star", "v_sin_i_km_s", "float64", "km/s", "Projected stellar rotational velocity (v * sin(i_star))."),
    F("st_radv", "star", "radial_velocity_km_s", "float64", "km/s", "Systemic heliocentric radial velocity of the host star.", "Check source sign convention."),
    F("st_log_rhk", "star", None, "float64", "dex", "Chromospheric activity index log10(R'_HK) derived from Ca II H & K lines."),
    F("st_nphot", "star", None, "Int16", "", "Number of photometric time-series records available for this star in the archive."),
    F("st_nrvc", "star", None, "Int16", "", "Number of radial velocity time-series records available for this star."),
    F("st_nspec", "star", None, "Int16", "", "Number of stellar spectra available in the archive."),
    F("sy_name", "system", "name", "string", "", "System designation (usually matches hostname or discovery system name)."),
    F("ra", "system", "ra", "float64", "deg", "Right Ascension of the system in decimal degrees (ICRS J2000 epoch)."),
    F("dec", "system", "dec", "float64", "deg", "Declination of the system in decimal degrees (ICRS J2000 epoch)."),
    F("sy_dist", "system", "distance_pc", "float64", "pc", "Distance from the Solar System to the planetary system.", "1 pc is about 3.26 light-years."),
    F("sy_plx", "system", "parallax_mas", "float64", "mas", "Trigonometric parallax of the host star measured by Gaia/Hipparcos."),
    F("sy_pm", "system", "proper_motion_mas_yr", "float64", "mas/yr", "Total proper motion vector magnitude on the celestial sphere."),
    F("sy_pmra", "system", "proper_motion_ra", "float64", "mas/yr", "Proper motion in Right Ascension (pmRA * cos(Dec))."),
    F("sy_pmdec", "system", "proper_motion_dec", "float64", "mas/yr", "Proper motion in Declination."),
    F("sy_snum", "system", "star_count", "Int8", "", "Total number of confirmed stars in the planetary system.", "Ingestion defaults missing/zero-like values to 1."),
    F("sy_pnum", "system", "planet_count", "Int8", "", "Total number of confirmed planets in the planetary system.", "Ingestion defaults missing/zero-like values to 1."),
    F("sy_mnum", "system", "moon_count", "Int8", "", "Total number of confirmed moons in the planetary system.", "Ingestion defaults missing/zero-like values to 0; zero may mean unknown."),
    F("cb_flag", "system", "is_circumbinary", "Int8", "", "Circumbinary flag: 1 = planet orbits two or more stars (P-type orbit); 0 = single star host.", "Verify whether applying this row-level flag to the system is appropriate."),
    F("sy_vmag", "system", "v_mag", "float64", "mag", "Johnson V-band apparent magnitude (~550 nm)."),
    F("sy_bmag", "system", "b_mag", "float64", "mag", "Johnson B-band apparent magnitude (~440 nm)."),
    F("sy_jmag", "system", "j_mag", "float64", "mag", "2MASS J-band apparent infrared magnitude (~1.25 µm)."),
    F("sy_hmag", "system", "h_mag", "float64", "mag", "2MASS H-band apparent infrared magnitude (~1.65 µm)."),
    F("sy_kmag", "system", "k_mag", "float64", "mag", "2MASS Ks-band apparent infrared magnitude (~2.16 µm)."),
    F("sy_gaiamag", "system", "gaia_mag", "float64", "mag", "Gaia G-band broad apparent optical magnitude (~330-1050 nm)."),
    F("sy_tmag", "system", "tess_mag", "float64", "mag", "TESS passband apparent magnitude (~600-1000 nm)."),
    F("sy_kepmag", "system", "kepler_mag", "float64", "mag", "Kepler passband apparent magnitude (~420-900 nm)."),
    F("sy_umag", "system", None, "float64", "mag", "SDSS u-band apparent ultraviolet magnitude."),
    F("sy_rmag", "system", None, "float64", "mag", "SDSS r-band apparent red magnitude."),
    F("sy_imag", "system", None, "float64", "mag", "SDSS i-band apparent near-infrared magnitude."),
    F("sy_zmag", "system", None, "float64", "mag", "SDSS z-band apparent infrared magnitude."),
    F("sy_w1mag", "system", None, "float64", "mag", "WISE W1 band mid-infrared apparent magnitude (~3.4 µm)."),
    F("sy_w2mag", "system", None, "float64", "mag", "WISE W2 band mid-infrared apparent magnitude (~4.6 µm)."),
    F("sy_w3mag", "system", None, "float64", "mag", "WISE W3 band mid-infrared apparent magnitude (~12 µm)."),
    F("sy_w4mag", "system", None, "float64", "mag", "WISE W4 band mid-infrared apparent magnitude (~22 µm)."),
    F("discoverymethod", "discovery", "discovery_method", "string", "", "Primary detection technique (e.g. Transit, Radial Velocity, Microlensing, Direct Imaging)."),
    F("disc_year", "discovery", "discovery_year", "Int16", "yr", "Year in which the planet was published as a confirmed exoplanet."),
    F("disc_facility", "discovery", "discovery_facility", "string", "", "Observatory, space telescope mission, or survey facility that discovered the planet."),
    F("disc_instrument", "discovery", "discovery_instrument", "string", "", "Primary astronomical instrument / spectrograph / camera used for discovery."),
    F("disc_locale", "discovery", "discovery_locale", "string", "", "Discovery platform location: 'Space' or 'Ground'."),
    F("disc_pubdate", "discovery", "publication_date", "string", "", "Date of discovery announcement publication (YYYY-MM).", "Stored as a string by ingestion."),
    F("disc_refname", "discovery", "reference_name", "string", "", "Bibliographical ADS reference string for the discovery paper."),
    # Derived by the pipeline (not in the NASA query)
    F("planet_class", "planet", "planet_class", "string", "", "Planet size class derived by the pipeline from radius (or mass when radius is missing): Terrestrial, Super-Earth, Sub-Neptune, Neptune-like, Gas Giant or Unknown.", "Derived label, not an archive value.", derived=True),
    F("habitability_zone_est", "planet", "habitability_zone_est", "string", "", "Estimated habitability-zone category derived from insolation (Kopparapu-style limits), or from equilibrium temperature when insolation is missing.", "Derived label, not proof of habitability.", derived=True),
    F("calc_density", "planet", None, "float64", "g/cm^3", "Bulk density: pl_dens when published, otherwise computed from best mass and radius.", "Pipeline-derived; used to fill planet density when pl_dens is missing.", derived=True),
]

BY_COL: dict[str, Field] = {f.col: f for f in FIELDS}
_BY_ATTR: dict[tuple[str, str], Field] = {(f.entity, f.attr): f for f in FIELDS if f.attr}

FETCHED = [f for f in FIELDS if not f.derived]
ENTITIES = ("system", "star", "planet", "discovery")


def column_names() -> list[str]:
    # Canonical CSV order: fetched columns, then derived ones.
    return [f.col for f in FIELDS]


def select_clause() -> str:
    return ", ".join(f.col for f in FETCHED)


def dtype_map() -> dict[str, str]:
    return {f.col: f.dtype for f in FIELDS}


def ingested(entity: str) -> list[Field]:
    # Fields stored on `entity`, excluding the identifying name (handled by ingestion).
    return [f for f in FIELDS if f.entity == entity and f.attr and f.attr != "name"]


def data_dictionary() -> dict[str, dict[str, Any]]:
    return {
        f.col: {"name": f.col, "description": f.desc, "unit": f.unit, "domain": f.entity,
                "dtype": f.dtype, "attr": f.attr, "note": f.note}
        for f in FIELDS
    }


def format_definitions(entity: str, attrs: list[str], prefix: str = "") -> str:
    # One compact line per documented database attribute, for the AI prompt.
    # `prefix` labels nested objects (e.g. "star."); undocumented attributes are skipped.
    lines = []
    for attr in attrs:
        f = _BY_ATTR.get((entity, attr))
        if f:
            line = f"{prefix}{attr}: {f.desc.split('. ')[0].rstrip('.')}"
            line += f" [{f.unit}]" if f.unit else ""
            line += f". Note: {f.note}" if f.note else ""
            lines.append(line)
    return "\n".join(lines)


AI_SCIENCE_RULES = """

Use this field dictionary to interpret Exoplanet Atlas records. Respect each field's
documented unit and distinguish dimensionless ratios, counts, dates, and physical units.
Do not treat missing values as zero, and do not assume a value is available just because
its field is documented. Do not silently convert units.

Planet mass fields pl_masse/pl_massj use Earth/Jupiter masses. Best-mass fields may
represent true mass or minimum mass (M sin(i)); inspect mass_provenance. Radius fields
use Earth/Jupiter radii. Orbital period is a duration in days, but periastron/transit
midpoint values are epochs (commonly BJD-based), not durations. Check time standards
before comparing epochs. Eccentricity is dimensionless; orbital angles are in degrees.
Equilibrium temperature is a theoretical estimate, not measured surface temperature.
Insolation is normalized to Earth's received solar flux and does not establish habitability.
Transit depth is described as a percentage in the guide, but verify the processed-data
scale before interpreting a raw value. Apparent magnitudes use astronomical magnitude
scales: smaller or more negative values indicate brighter apparent sources.

Do not treat a habitability-zone classification as proof of habitability. Distinguish
catalog fields from pipeline-derived fields such as calc_density, planet_class, and
habitability_zone_est. The guide's planet-class and habitability-zone thresholds describe
the project's pipeline classification rules; use them only if those fields were actually
computed using those rules. Use MCP tools for actual catalog values; never invent missing
measurements. If a convention is uncertain, explain the uncertainty rather than making a confident claim.
""".strip()
