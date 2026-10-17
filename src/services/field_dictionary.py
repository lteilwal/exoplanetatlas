"""
Exoplanet Atlas field dictionary.

Mappings reflect src/ingestion.py. Units/definitions are based on the supplied
NASA Archive field documentation where known. "Verify" notes mark mappings or
conventions that should be checked against the processing pipeline.
"""

from typing import Any

FIELD_DICTIONARY: dict[str, dict[str, dict[str, Any]]] = {
    "planet": {
        "name": {"source": "pl_name", "meaning": "Canonical exoplanet designation", "unit": None},
        "planet_letter": {"source": "pl_letter", "meaning": "Planet suffix within a system", "unit": None},
        "is_controversial": {"source": "pl_controv_flag", "meaning": "Controversial-planet flag", "unit": None},
        "orbital_period_days": {"source": "pl_orbper", "meaning": "Time to complete one orbit", "unit": "days"},
        "semi_major_axis_au": {"source": "pl_orbsmax", "meaning": "Semi-major axis of the orbit", "unit": "AU"},
        "eccentricity": {"source": "pl_orbeccen", "meaning": "Orbital eccentricity", "unit": "dimensionless"},
        "inclination_deg": {"source": "pl_orbincl", "meaning": "Orbital inclination", "unit": "degrees"},
        "longitude_periastron_deg": {"source": "pl_orblper", "meaning": "Periastron longitude/argument as represented by source", "unit": "degrees", "notes": "Verify exact convention in selected NASA table."},
        "periastron_passage_days": {"source": "pl_orbtper", "meaning": "Time of periastron passage", "unit": "catalog time standard", "notes": "Not an elapsed duration; commonly a BJD-based time."},
        "radius_earth": {"source": "pl_rade", "meaning": "Planet radius relative to Earth", "unit": "Earth radii"},
        "radius_jupiter": {"source": "pl_radj", "meaning": "Planet radius relative to Jupiter", "unit": "Jupiter radii"},
        "mass_earth": {"source": "pl_masse", "meaning": "Planet mass in Earth-mass units", "unit": "Earth masses", "notes": "Interpret according to source measurement/provenance."},
        "mass_jupiter": {"source": "pl_massj", "meaning": "Planet mass in Jupiter-mass units", "unit": "Jupiter masses", "notes": "Interpret according to source measurement/provenance."},
        "best_mass_earth": {"source": "pl_bmasse", "meaning": "Best available mass estimate", "unit": "Earth masses", "notes": "May be true mass or minimum-mass estimate; inspect mass_provenance."},
        "best_mass_jupiter": {"source": "pl_bmassj", "meaning": "Best available mass estimate", "unit": "Jupiter masses", "notes": "May be true mass or minimum-mass estimate; inspect mass_provenance."},
        "mass_provenance": {"source": "pl_bmassprov", "meaning": "Provenance/type of best-mass estimate", "unit": None},
        "msini_earth": {"source": "pl_msinie", "meaning": "Minimum mass M sin(i)", "unit": "Earth masses", "notes": "Not necessarily the true mass."},
        "msini_jupiter": {"source": "pl_msinij", "meaning": "Minimum mass M sin(i)", "unit": "Jupiter masses", "notes": "Not necessarily the true mass."},
        "density_g_cm3": {"source": "pl_dens; fallback calc_density", "meaning": "Mean bulk density", "unit": "g/cm^3", "notes": "calc_density is pipeline-derived; verify formula and units."},
        "equilibrium_temp_k": {"source": "pl_eqt", "meaning": "Estimated planetary equilibrium temperature", "unit": "K", "notes": "Not a measured surface temperature."},
        "insolation_earth": {"source": "pl_insol", "meaning": "Incident stellar flux relative to Earth", "unit": "Earth fluxes", "notes": "Does not alone establish habitability."},
        "transit_duration_hours": {"source": "pl_trandur", "meaning": "Duration of a transit", "unit": "hours"},
        "transit_depth_percent": {"source": "pl_trandep", "meaning": "Transit depth", "unit": "percent (verify)", "notes": "Verify whether processed CSV stores a fraction or percent."},
        "transit_midpoint_days": {"source": "pl_tranmid", "meaning": "Midpoint time of transit", "unit": "catalog time standard", "notes": "Commonly BJD-based; timestamp, not duration."},
        "impact_parameter": {"source": "pl_imppar", "meaning": "Transit impact parameter", "unit": "dimensionless (verify source convention)"},
        "ratio_planet_to_star_radius": {"source": "pl_ratror", "meaning": "Planet radius divided by stellar radius", "unit": "dimensionless"},
        "radial_velocity_amplitude_m_s": {"source": "pl_rvamp", "meaning": "Radial-velocity semi-amplitude", "unit": "m/s", "notes": "Verify source definition/table availability."},
        "planet_class": {"source": "planet_class", "meaning": "Application's planet classification", "unit": None, "notes": "Derived label; document pipeline rules."},
        "habitability_zone_est": {"source": "habitability_zone_est", "meaning": "Application's estimated habitability-zone category", "unit": None, "notes": "Derived label, not proof of habitability."},
        "tran_flag": {"source": "tran_flag", "meaning": "Transit flag", "unit": None},
        "rv_flag": {"source": "rv_flag", "meaning": "Radial-velocity flag", "unit": None},
        "ttv_flag": {"source": "ttv_flag", "meaning": "Transit-timing-variation flag", "unit": None},
        "ptv_flag": {"source": "ptv_flag", "meaning": "Application PTV flag", "unit": None, "notes": "Expand PTV from pipeline documentation."},
        "ast_flag": {"source": "ast_flag", "meaning": "Astrometry flag", "unit": None},
        "micro_flag": {"source": "micro_flag", "meaning": "Microlensing flag", "unit": None},
        "ima_flag": {"source": "ima_flag", "meaning": "Direct-imaging flag", "unit": None},
        "id": {"source": "database", "meaning": "Internal primary key", "unit": None},
        "system_id": {"source": "database relationship", "meaning": "Internal system foreign key", "unit": None},
        "star_id": {"source": "database relationship", "meaning": "Internal star foreign key", "unit": None},
        "created_at": {"source": "database", "meaning": "Record creation timestamp", "unit": "datetime"},
        "updated_at": {"source": "database", "meaning": "Record update timestamp", "unit": "datetime"},
        "discovery": {"source": "related Discovery record", "meaning": "Nested discovery metadata", "unit": None},
        "star": {"source": "related Star record", "meaning": "Nested host-star data", "unit": None},
        "system": {"source": "related System record", "meaning": "Nested planetary-system data", "unit": None},
    },
    "star": {
        "name": {"source": "hostname (fallback: system name)", "meaning": "Host-star name", "unit": None},
        "spectral_type": {"source": "st_spectype", "meaning": "Stellar spectral classification", "unit": None},
        "effective_temp_k": {"source": "st_teff", "meaning": "Stellar effective temperature", "unit": "K"},
        "radius_solar": {"source": "st_rad", "meaning": "Stellar radius relative to the Sun", "unit": "solar radii"},
        "mass_solar": {"source": "st_mass", "meaning": "Stellar mass relative to the Sun", "unit": "solar masses"},
        "metallicity_dex": {"source": "st_met", "meaning": "Stellar metallicity, commonly [Fe/H]", "unit": "dex", "notes": "Confirm exact source definition."},
        "surface_gravity_logg": {"source": "st_logg", "meaning": "Logarithmic stellar surface gravity", "unit": "log10(cm/s^2)"},
        "luminosity_log_solar": {"source": "st_lum", "meaning": "Log luminosity relative to the Sun", "unit": "log10(L/L_sun)"},
        "age_gyr": {"source": "st_age", "meaning": "Estimated stellar age", "unit": "Gyr", "notes": "Often model-dependent and uncertain."},
        "density_g_cm3": {"source": "st_dens", "meaning": "Mean stellar density", "unit": "g/cm^3"},
        "rotation_period_days": {"source": "st_rotp", "meaning": "Stellar rotation period", "unit": "days"},
        "v_sin_i_km_s": {"source": "st_vsin", "meaning": "Projected stellar rotational velocity", "unit": "km/s"},
        "radial_velocity_km_s": {"source": "st_radv", "meaning": "Stellar radial velocity", "unit": "km/s", "notes": "Check source sign convention."},
        "hd_id": {"source": "hd_name", "meaning": "Henry Draper catalog identifier", "unit": None},
        "hip_id": {"source": "hip_name", "meaning": "Hipparcos catalog identifier", "unit": None},
        "tic_id": {"source": "tic_id", "meaning": "TESS Input Catalog identifier", "unit": None},
        "gaia_dr2_id": {"source": "gaia_dr2_id", "meaning": "Gaia DR2 identifier", "unit": None},
        "gaia_dr3_id": {"source": "gaia_dr3_id", "meaning": "Gaia DR3 identifier", "unit": None},
        "id": {"source": "database", "meaning": "Internal primary key", "unit": None},
        "system_id": {"source": "database relationship", "meaning": "Internal system foreign key", "unit": None},
        "created_at": {"source": "database", "meaning": "Record creation timestamp", "unit": "datetime"},
        "updated_at": {"source": "database", "meaning": "Record update timestamp", "unit": "datetime"},
        "planets": {"source": "related Planet records", "meaning": "Planets associated with this star", "unit": None},
    },
    "system": {
        "name": {"source": "sy_name (fallbacks: hostname, pl_name)", "meaning": "Canonical system identifier", "unit": None},
        "ra": {"source": "ra", "meaning": "Right ascension", "unit": "degrees (verify processed CSV)"},
        "dec": {"source": "dec", "meaning": "Declination", "unit": "degrees (verify processed CSV)"},
        "distance_pc": {"source": "sy_dist", "meaning": "Distance to the system", "unit": "parsecs", "notes": "1 pc is about 3.26 light-years."},
        "parallax_mas": {"source": "sy_plx", "meaning": "Astrometric parallax", "unit": "milliarcseconds"},
        "proper_motion_mas_yr": {"source": "sy_pm", "meaning": "Total proper motion on the sky", "unit": "milliarcseconds/year"},
        "proper_motion_ra": {"source": "sy_pmra", "meaning": "Proper-motion right-ascension component", "unit": "milliarcseconds/year (verify convention)"},
        "proper_motion_dec": {"source": "sy_pmdec", "meaning": "Proper-motion declination component", "unit": "milliarcseconds/year (verify convention)"},
        "star_count": {"source": "sy_snum", "meaning": "Number of stars in system", "unit": "count", "notes": "Ingestion defaults missing/zero-like values to 1."},
        "planet_count": {"source": "sy_pnum", "meaning": "Number of confirmed planets in system", "unit": "count", "notes": "Ingestion defaults missing/zero-like values to 1."},
        "moon_count": {"source": "sy_mnum", "meaning": "Number of known moons", "unit": "count", "notes": "Ingestion defaults missing/zero-like values to 0; zero may mean unknown."},
        "is_circumbinary": {"source": "cb_flag", "meaning": "Circumbinary flag", "unit": None, "notes": "Verify whether applying this row-level flag to the system is appropriate."},
        "v_mag": {"source": "sy_vmag", "meaning": "Johnson V-band apparent magnitude", "unit": "magnitudes"},
        "b_mag": {"source": "sy_bmag", "meaning": "Johnson B-band apparent magnitude", "unit": "magnitudes"},
        "j_mag": {"source": "sy_jmag", "meaning": "2MASS J-band apparent magnitude", "unit": "magnitudes"},
        "h_mag": {"source": "sy_hmag", "meaning": "2MASS H-band apparent magnitude", "unit": "magnitudes"},
        "k_mag": {"source": "sy_kmag", "meaning": "2MASS Ks-band apparent magnitude", "unit": "magnitudes"},
        "gaia_mag": {"source": "sy_gaiamag", "meaning": "Gaia G-band apparent magnitude", "unit": "magnitudes"},
        "tess_mag": {"source": "sy_tmag", "meaning": "TESS-band apparent magnitude", "unit": "magnitudes"},
        "kepler_mag": {"source": "sy_kmag in current ingestion.py", "meaning": "Kepler-band apparent magnitude field", "unit": "magnitudes", "notes": "POSSIBLE MAPPING BUG: this currently uses the same source as k_mag. Check processed CSV for the intended Kepler magnitude column."},
        "id": {"source": "database", "meaning": "Internal primary key", "unit": None},
        "created_at": {"source": "database", "meaning": "Record creation timestamp", "unit": "datetime"},
        "updated_at": {"source": "database", "meaning": "Record update timestamp", "unit": "datetime"},
        "stars": {"source": "related Star records", "meaning": "Stars associated with the system", "unit": None},
        "planets": {"source": "related Planet records", "meaning": "Planets associated with the system", "unit": None},
    },
    "discovery": {
        "discovery_method": {"source": "discoverymethod", "meaning": "Planet detection/discovery method", "unit": None},
        "discovery_year": {"source": "disc_year", "meaning": "Discovery year as supplied by processed data", "unit": "year"},
        "discovery_facility": {"source": "disc_facility", "meaning": "Discovery facility or mission", "unit": None},
        "discovery_instrument": {"source": "disc_instrument", "meaning": "Discovery instrument", "unit": None},
        "discovery_locale": {"source": "disc_locale", "meaning": "Discovery location category, e.g. Space or Ground", "unit": None},
        "publication_date": {"source": "disc_pubdate", "meaning": "Publication date", "unit": "string/date", "notes": "Stored as a string by ingestion."},
        "reference_name": {"source": "disc_refname", "meaning": "Bibliographic reference", "unit": None},
        "id": {"source": "database", "meaning": "Internal primary key", "unit": None},
        "planet_id": {"source": "database relationship", "meaning": "Internal planet foreign key", "unit": None},
        "created_at": {"source": "database", "meaning": "Record creation timestamp", "unit": "datetime"},
        "updated_at": {"source": "database", "meaning": "Record update timestamp", "unit": "datetime"},
    },
}

AI_SCIENCE_RULES = """
Use this field dictionary to interpret Exoplanet Atlas records. Respect each field's
unit. Do not treat missing values as zero. A planet's equilibrium temperature is not
a measured surface temperature, and a habitability-zone classification is not proof
of habitability. For best_mass_earth/best_mass_jupiter, inspect mass_provenance because
the estimate may be a true mass or a minimum-mass estimate. Distinguish source-catalog
values from pipeline-derived fields such as calc_density, planet_class, and
habitability_zone_est. Use MCP tools for actual catalog values; never invent missing
measurements. If a mapping or convention is marked verify, avoid confident interpretation.
""".strip()


def get_field_definition(entity: str, field_name: str) -> dict[str, Any] | None:
    """Return one documented field definition."""
    return FIELD_DICTIONARY.get(entity, {}).get(field_name)


def format_field_definitions(entity: str, field_names: list[str]) -> str:
    """Format selected field definitions for an AI prompt."""
    lines = []
    fields = FIELD_DICTIONARY.get(entity, {})
    for name in field_names:
        item = fields.get(name)
        if item:
            lines.append(
                f"{name}: {item['meaning']}; source={item['source']}; "
                f"unit={item.get('unit') or 'not applicable'}; "
                f"notes={item.get('notes', 'none')}"
            )
    return "\\n".join(lines)
