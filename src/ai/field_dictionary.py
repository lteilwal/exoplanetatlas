# Exoplanet Atlas field dictionary.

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
        "longitude_periastron_deg": {"source": "pl_orblper", "meaning": "Argument/longitude of periastron: angular position of closest orbital approach", "unit": "degrees", "notes": "Guide describes the argument relative to the ascending node; verify the selected NASA table convention."},
        "periastron_passage_days": {"source": "pl_orbtper", "meaning": "Time of periastron passage, not an elapsed duration", "unit": "days / BJD", "notes": "Guide identifies this as Barycentric Julian Date; check the time standard such as BJD_TDB when available."},
        "periastron_time_standard": {"source": "pl_orbtper_systemref", "meaning": "Time standard used for the periastron reference", "unit": None, "notes": "Examples include BJD_TDB; only interpret when supplied by the source."},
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
        "transit_depth_percent": {"source": "pl_trandep", "meaning": "Percentage drop in stellar brightness during transit; approximately (planet radius / stellar radius)^2", "unit": "percent (verify)", "notes": "Guide documents percent; verify whether the processed CSV stores a fraction or percentage before interpreting values."},
        "transit_midpoint_days": {"source": "pl_tranmid", "meaning": "Mid-transit epoch, not a duration", "unit": "days / BJD", "notes": "Guide identifies a Barycentric Julian Date time; check the time standard when available."},
        "impact_parameter": {"source": "pl_imppar", "meaning": "Projected separation of planet and star centers at transit midpoint, in stellar-radius units", "unit": "dimensionless", "notes": "Guide gives a transit-geometry definition; the simplified b <= 1 condition assumes the relevant transit geometry and should not be overgeneralized."},
        "ratio_planet_to_star_radius": {"source": "pl_ratror", "meaning": "Planet radius divided by stellar radius (Rp/Rstar)", "unit": "dimensionless"},
        "scaled_semi_major_axis": {"source": "pl_ratdor", "meaning": "Semi-major axis divided by stellar radius (a/Rstar)", "unit": "dimensionless"},
        "occultation_depth_percent": {"source": "pl_occdep", "meaning": "Occultation/secondary-eclipse depth when the planet passes behind its host star", "unit": "percent", "notes": "Confirm the stored scale in the processed data."},
        "projected_obliquity_deg": {"source": "pl_projobliq", "meaning": "Sky-projected angle between stellar rotation and planetary orbital geometry, measured via the Rossiter-McLaughlin effect", "unit": "degrees"},
        "true_obliquity_deg": {"source": "pl_trueobliq", "meaning": "Three-dimensional angle between stellar rotation axis and orbital angular momentum vector", "unit": "degrees"},
        "angular_separation_arcsec": {"source": "pl_angsep", "meaning": "Projected angular separation between planet and host star on the sky", "unit": "arcseconds"},
        "emission_spectra_count": {"source": "pl_nespec", "meaning": "Number of available emission spectra", "unit": "count"},
        "transmission_spectra_count": {"source": "pl_ntranspec", "meaning": "Number of available transmission spectra", "unit": "count"},
        "direct_imaging_spectra_count": {"source": "pl_ndispec", "meaning": "Number of available direct-imaging spectra", "unit": "count"},
        "parameter_publication_date": {"source": "pl_pubdate", "meaning": "Reference publication date for planet parameters", "unit": "YYYY-MM"},
        "radial_velocity_amplitude_m_s": {"source": "pl_rvamp", "meaning": "Radial-velocity semi-amplitude", "unit": "m/s", "notes": "Verify source definition/table availability."},
        "planet_class": {"source": "planet_class", "meaning": "Application's planet classification", "unit": None, "notes": "Derived label; document pipeline rules."},
        "habitability_zone_est": {"source": "habitability_zone_est", "meaning": "Application's estimated habitability-zone category", "unit": None, "notes": "Derived label, not proof of habitability."},
        "tran_flag": {"source": "tran_flag", "meaning": "Transit flag", "unit": None},
        "rv_flag": {"source": "rv_flag", "meaning": "Radial-velocity flag", "unit": None},
        "ttv_flag": {"source": "ttv_flag", "meaning": "Transit-timing-variation flag", "unit": None},
        "ptv_flag": {"source": "ptv_flag", "meaning": "Planet Transit Timing Variations flag", "unit": None},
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
        "v_sin_i_km_s": {"source": "st_vsin", "meaning": "Projected stellar rotational velocity (v sin i)", "unit": "km/s"},
        "radial_velocity_km_s": {"source": "st_radv", "meaning": "Systemic heliocentric radial velocity of the host star", "unit": "km/s", "notes": "Check source sign convention."},
        "chromospheric_activity_log_rhk": {"source": "st_log_rhk", "meaning": "Chromospheric magnetic activity index from Ca II H and K lines", "unit": "dex"},
        "photometry_dataset_count": {"source": "st_nphot", "meaning": "Number of available photometric datasets", "unit": "count"},
        "radial_velocity_dataset_count": {"source": "st_nrvc", "meaning": "Number of available radial-velocity datasets", "unit": "count"},
        "spectroscopy_dataset_count": {"source": "st_nspec", "meaning": "Number of available spectroscopic datasets", "unit": "count"},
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
        "tess_mag": {"source": "sy_tmag", "meaning": "TESS-band apparent magnitude (red-optical/near-infrared bandpass)", "unit": "magnitudes"},
        "kepler_mag": {"source": "sy_kepmag (guide); current ingestion mapping must be checked", "meaning": "Kepler-band apparent magnitude", "unit": "magnitudes", "notes": "POSSIBLE MAPPING BUG: current ingestion.py maps this from sy_kmag, while the guide identifies sy_kepmag. Verify and fix the ingestion mapping before relying on this field."},
        "u_mag": {"source": "sy_umag", "meaning": "SDSS u-band apparent magnitude", "unit": "magnitudes"},
        "r_mag": {"source": "sy_rmag", "meaning": "SDSS r-band apparent magnitude", "unit": "magnitudes"},
        "i_mag": {"source": "sy_imag", "meaning": "SDSS i-band apparent magnitude", "unit": "magnitudes"},
        "z_mag": {"source": "sy_zmag", "meaning": "SDSS z-band apparent magnitude", "unit": "magnitudes"},
        "wise_w1_mag": {"source": "sy_w1mag", "meaning": "WISE W1 mid-infrared apparent magnitude (about 3.4 micrometres)", "unit": "magnitudes"},
        "wise_w2_mag": {"source": "sy_w2mag", "meaning": "WISE W2 mid-infrared apparent magnitude (about 4.6 micrometres)", "unit": "magnitudes"},
        "wise_w3_mag": {"source": "sy_w3mag", "meaning": "WISE W3 mid-infrared apparent magnitude (about 12 micrometres)", "unit": "magnitudes"},
        "wise_w4_mag": {"source": "sy_w4mag", "meaning": "WISE W4 mid-infrared apparent magnitude (about 22 micrometres)", "unit": "magnitudes"},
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
the project's Stage 1 classification rules; use them only if those fields were actually
computed using those rules. Use MCP tools for actual catalog values; never invent missing
measurements. If a mapping or convention is marked verify, explain the uncertainty rather
than making a confident claim. Some mappings in the guide/dictionary may need checking
against ingestion.py, especially the Kepler magnitude mapping.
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