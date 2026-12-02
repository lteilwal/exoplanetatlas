# REST API contract on a small in-memory dataset.
import importlib

import pytest
from fastapi.testclient import TestClient

from src.database.connection import get_db
from src.main import app

API = "/api/v1"

DISCOVERY_KEYS = {
    "id", "planet_id", "created_at", "updated_at", "discovery_method", "discovery_year",
    "discovery_facility", "discovery_instrument", "discovery_locale", "publication_date", "reference_name",
}
PLANET_SUMMARY_KEYS = {
    "id", "system_id", "star_id", "discovery", "name", "planet_letter", "is_controversial",
    "orbital_period_days", "semi_major_axis_au", "eccentricity", "inclination_deg",
    "longitude_periastron_deg", "periastron_passage_days", "radius_earth", "radius_jupiter",
    "mass_earth", "mass_jupiter", "best_mass_earth", "best_mass_jupiter", "mass_provenance",
    "msini_earth", "msini_jupiter", "density_g_cm3", "equilibrium_temp_k", "insolation_earth",
    "transit_duration_hours", "transit_depth_percent", "transit_midpoint_days", "impact_parameter",
    "ratio_planet_to_star_radius", "radial_velocity_amplitude_m_s", "planet_class",
    "habitability_zone_est", "tran_flag", "rv_flag", "ttv_flag", "ptv_flag", "ast_flag",
    "micro_flag", "ima_flag",
}
STAR_SUMMARY_KEYS = {
    "id", "system_id", "name", "spectral_type", "effective_temp_k", "radius_solar", "mass_solar",
    "metallicity_dex", "surface_gravity_logg", "luminosity_log_solar", "age_gyr", "density_g_cm3",
    "rotation_period_days", "v_sin_i_km_s", "radial_velocity_km_s", "hd_id", "hip_id", "tic_id",
    "gaia_dr2_id", "gaia_dr3_id",
}
SYSTEM_SUMMARY_KEYS = {
    "id", "name", "ra", "dec", "distance_pc", "parallax_mas", "proper_motion_mas_yr",
    "proper_motion_ra", "proper_motion_dec", "star_count", "planet_count", "moon_count",
    "is_circumbinary", "v_mag", "b_mag", "j_mag", "h_mag", "k_mag", "gaia_mag", "tess_mag", "kepler_mag",
}
TIMESTAMPS = {"created_at", "updated_at"}


@pytest.fixture
def client(loaded_db):
    app.dependency_overrides[get_db] = lambda: loaded_db
    yield TestClient(app)
    app.dependency_overrides.clear()


def _names(resp):
    return [item["name"] for item in resp.json()["items"]]


def test_root(client):
    body = client.get("/").json()
    assert body["status"] == "ONLINE" and body["api_v1_prefix"] == API


def test_list_planets_envelope_and_keys(client):
    r = client.get(f"{API}/planets")
    assert r.status_code == 200
    body = r.json()
    assert (body["total"], body["page"], body["page_size"], body["total_pages"]) == (3, 1, 20, 1)
    assert _names(r) == ["Kepler-22 b", "TRAPPIST-1 b", "TRAPPIST-1 e"]
    item = body["items"][0]
    assert set(item) == PLANET_SUMMARY_KEYS
    assert set(item["discovery"]) == DISCOVERY_KEYS


@pytest.mark.parametrize(
    "query, expected",
    [
        ("sort_by=radius&order=desc", ["Kepler-22 b", "TRAPPIST-1 b", "TRAPPIST-1 e"]),
        ("sort_by=year&order=asc", ["Kepler-22 b", "TRAPPIST-1 b", "TRAPPIST-1 e"]),
        ("sort_by=distance&order=desc", ["Kepler-22 b", "TRAPPIST-1 b", "TRAPPIST-1 e"]),
        ("search=trappist", ["TRAPPIST-1 b", "TRAPPIST-1 e"]),
        ("search=spitzer", ["TRAPPIST-1 e"]),
        ("planet_class=Terrestrial", ["TRAPPIST-1 b", "TRAPPIST-1 e"]),
        ("habitability_zone_est=Conservative%20Habitable%20Zone", ["TRAPPIST-1 e"]),
        ("discovery_method=transit&discovery_year=2011", ["Kepler-22 b"]),
        ("min_radius_earth=1&max_radius_earth=2", ["TRAPPIST-1 b"]),
        ("max_distance_pc=50", ["TRAPPIST-1 b", "TRAPPIST-1 e"]),
        ("star_name=kepler", ["Kepler-22 b"]),
        ("page=2&page_size=2", ["TRAPPIST-1 e"]),
    ],
)
def test_planet_filters_and_sorting(client, query, expected):
    r = client.get(f"{API}/planets?{query}")
    assert r.status_code == 200
    assert _names(r) == expected


@pytest.mark.parametrize("query", ["sort_by=method", "order=sideways", "page=0", "page_size=101"])
def test_planet_list_validation(client, query):
    assert client.get(f"{API}/planets?{query}").status_code == 422


def test_planet_detail(client):
    r = client.get(f"{API}/planets/TRAPPIST-1 e")
    assert r.status_code == 200
    body = r.json()
    assert set(body) == PLANET_SUMMARY_KEYS | TIMESTAMPS | {"star", "system"}
    assert set(body["star"]) == STAR_SUMMARY_KEYS
    assert set(body["system"]) == SYSTEM_SUMMARY_KEYS
    assert body["discovery"]["discovery_year"] == 2017
    # Name lookup ignores case and spaces; integer ids also resolve.
    assert client.get(f"{API}/planets/trappist-1e").json()["id"] == body["id"]
    assert client.get(f"{API}/planets/{body['id']}").json()["name"] == "TRAPPIST-1 e"


def test_planet_not_found(client):
    r = client.get(f"{API}/planets/999")
    assert r.status_code == 404
    assert r.json() == {"detail": "Planet '999' not found."}


def test_systems(client):
    r = client.get(f"{API}/systems")
    assert r.status_code == 200 and _names(r) == ["Kepler-22", "TRAPPIST-1"]
    assert set(r.json()["items"][0]) == SYSTEM_SUMMARY_KEYS
    assert _names(client.get(f"{API}/systems?min_planets=5")) == ["TRAPPIST-1"]
    assert _names(client.get(f"{API}/systems?sort_by=distance&order=desc")) == ["Kepler-22", "TRAPPIST-1"]

    detail = client.get(f"{API}/systems/trappist-1").json()
    assert set(detail) == SYSTEM_SUMMARY_KEYS | TIMESTAMPS | {"stars", "planets"}
    assert [p["name"] for p in detail["planets"]] == ["TRAPPIST-1 b", "TRAPPIST-1 e"]
    assert [s["name"] for s in detail["stars"]] == ["TRAPPIST-1"]
    assert client.get(f"{API}/systems/nope").status_code == 404


def test_stars(client):
    r = client.get(f"{API}/stars")
    assert r.status_code == 200 and _names(r) == ["Kepler-22", "TRAPPIST-1"]
    assert set(r.json()["items"][0]) == STAR_SUMMARY_KEYS
    assert _names(client.get(f"{API}/stars?spectral_type=m")) == ["TRAPPIST-1"]
    assert _names(client.get(f"{API}/stars?min_temp_k=5000")) == ["Kepler-22"]

    detail = client.get(f"{API}/stars/TRAPPIST-1").json()
    assert set(detail) == STAR_SUMMARY_KEYS | TIMESTAMPS | {"planets"}
    assert len(detail["planets"]) == 2
    assert client.get(f"{API}/stars/nope").status_code == 404


def test_stats(client):
    body = client.get(f"{API}/stats").json()
    assert (body["total_planets"], body["total_systems"], body["total_stars"]) == (3, 2, 2)
    assert body["multi_planet_systems"] == 1
    assert body["discovery_method_distribution"] == {"Transit": 3}
    assert body["discovery_timeline"] == {"2011": 1, "2016": 1, "2017": 1}
    assert body["planet_class_distribution"] == {"Terrestrial": 2, "Sub-Neptune": 1}


from src.ai.service import AnswerResult


def _llm_settings(monkeypatch, provider="cloud"):
    from pydantic import SecretStr

    from src.config import settings

    for key, value in dict(LLM_PROVIDER=provider, LLM_API_KEY=SecretStr("secret-key"), LLM_MODEL="cloud-model",
                           OLLAMA_MODEL="qwen3:8b").items():
        monkeypatch.setattr(settings, key, value)


def test_ai_chat_contract(client, monkeypatch):
    seen = {}

    async def fake_answer(message, planet_name, provider=None):
        seen["provider"] = provider
        info = importlib.import_module("src.ai.providers").describe(provider)
        return AnswerResult(f"{planet_name}: {message}", provider or "cloud", info["model"],
                            {"input_tokens": 7, "output_tokens": None, "total_tokens": None, "cost_usd": None,
                             "cost_basis": "usage_unavailable"}, 12.5)

    _llm_settings(monkeypatch)
    ai_routes = importlib.import_module("src.api")
    monkeypatch.setattr(ai_routes, "answer_planet", fake_answer)
    # Old payload (no provider) still works; the response only adds provider, model, usage and latency.
    r = client.post(f"{API}/ai/chat", json={"message": "What is the mass?", "planet_name": "TRAPPIST-1 e"})
    assert r.status_code == 200
    assert r.json() == {"message": "What is the mass?", "response": "TRAPPIST-1 e: What is the mass?",
                        "provider": "cloud", "model": "cloud-model", "latency_ms": 12.5,
                        "usage": {"input_tokens": 7, "output_tokens": None, "total_tokens": None, "cost_usd": None,
                                  "cost_basis": "usage_unavailable"}}
    assert seen["provider"] is None
    r = client.post(f"{API}/ai/chat", json={"message": "What is the mass?", "planet_name": "TRAPPIST-1 e", "provider": "local"})
    assert (r.json()["provider"], r.json()["model"], seen["provider"]) == ("local", "qwen3:8b", "local")
    assert client.post(f"{API}/ai/chat", json={"message": "hello", "planet_name": "a", "provider": "bogus"}).status_code == 422
    assert client.post(f"{API}/ai/chat", json={"message": "x", "planet_name": "a"}).status_code == 422


def test_ai_providers_endpoint(client, monkeypatch):
    _llm_settings(monkeypatch)
    r = client.get(f"{API}/ai/providers")
    assert r.status_code == 200
    body = r.json()
    assert body["default"] == "cloud"
    assert [p["id"] for p in body["providers"]] == ["cloud", "local"]
    assert body["providers"][0] == {"id": "cloud", "label": "Cloud", "model": "cloud-model", "available": True}
    assert "secret-key" not in r.text
