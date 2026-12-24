"""D-016 GUI preset validation (Phase 6).

The GUI's Direct API Calculations tab ships default payloads from
``apps/web/src/calculationPresets.json``. This suite POSTs every preset to the
real FastAPI application through ``TestClient`` and requires HTTP 200, so a
frontend default can never drift into a broken or rejected request. Failures here
are API/payload defects, never test defects to be relaxed.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

PRESET_PATH = (
    Path(__file__).resolve().parents[1] / "apps" / "web" / "src" / "calculationPresets.json"
)

EXPECTED_ENDPOINTS = {
    "/api/v1/calculations/rolling-sphere",
    "/api/v1/calculations/protective-angle",
    "/api/v1/calculations/touch-step",
    "/api/v1/calculations/spd-coordination",
    "/api/v1/calculations/spd-multiservice",
    "/api/v1/calculations/risk",
    "/api/v1/calculations/comprehensive-risk-2024",
    "/api/v1/calculations/zoned-risk-2024",
    "/api/v1/calculations/pv-clearance",
    "/api/v1/calculations/earth-pit-sizing",
    "/api/v1/calculations/earth-rod-sizing",
    "/api/v1/calculations/mesh-method",
    "/api/v1/calculations/mesh-rolling-sphere",
    "/api/v1/calculations/hvi-selection",
    "/api/v1/projects/generate-bom",
    "/api/v1/calculations/peec-thermal",
    "/api/v1/calculations/lemp-induced-voltage",
    "/api/v1/optimization/optimize-rods",
    "/api/v1/projects/compute-checksum",
}


@pytest.fixture()
def client():
    from aegislps_api.main import app

    return TestClient(app)


def _presets() -> list[dict]:
    data = json.loads(PRESET_PATH.read_text(encoding="utf-8"))
    presets = data["presets"]
    assert isinstance(presets, list) and presets, "calculationPresets.json has no presets"
    return presets


def test_preset_coverage_matches_expected_endpoints() -> None:
    """Every GUI-exposed endpoint is present exactly once (IFC excluded: multipart)."""
    endpoints = [p["endpoint"] for p in _presets()]
    assert len(endpoints) == len(set(endpoints)), "duplicate preset endpoint"
    assert set(endpoints) == EXPECTED_ENDPOINTS


@pytest.mark.parametrize(
    "preset",
    _presets(),
    ids=[p["id"] for p in _presets()],
)
def test_gui_preset_returns_200(client: TestClient, preset: dict) -> None:
    """Each shipped default payload must be accepted by the API (HTTP 200)."""
    if "query" in preset:
        response = client.post(preset["endpoint"], params=preset["query"])
    else:
        assert "payload" in preset, f"preset {preset['id']} has neither payload nor query"
        response = client.post(preset["endpoint"], json=preset["payload"])
    assert response.status_code == 200, (
        f"GUI preset {preset['id']!r} -> {preset['endpoint']} failed: "
        f"{response.status_code} {response.text[:400]}"
    )
