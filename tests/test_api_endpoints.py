from aegislps_api.main import app
from fastapi.testclient import TestClient

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"


def test_separation_distance_endpoint():
    payload = {
        "name": "API Test Project",
        "lps_class": "I",
        "building": {"length_m": 20, "width_m": 10, "height_m": 15, "roof_type": "flat"},
        "nodes": [{"id": "n1", "x": 0, "y": 0, "z": 15, "node_type": "air_termination"}],
        "segments": [],
        "separation_points": [
            {
                "id": "sp1",
                "name": "Test Point",
                "x": 1,
                "y": 1,
                "z": 15,
                "associated_node_id": "n1",
                "insulation_medium": "air",
                "physical_distance_m": 2.0,
            }
        ],
    }
    response = client.post("/api/v1/calculations/separation-distance", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["required_distance_s_m"] == 1.2
    assert data[0]["pass_compliance"] is True


def test_separation_note1_requires_explicit_roof_attestation_at_api_boundary():
    payload = {
        "name": "NOTE 1 API Test",
        "lps_class": "I",
        "building": {"length_m": 20, "width_m": 10, "height_m": 15, "roof_type": "flat"},
        "down_conductor_count": 4,
        "earth_resistances_within_factor_2": True,
        "separation_points": [
            {
                "id": "sp-note1",
                "name": "Roof route",
                "x": 1,
                "y": 1,
                "z": 15,
                "associated_node_id": "n1",
                "insulation_medium": "air",
                "physical_distance_m": 0.5,
                "segments": [
                    {"length_m": 5.0, "kc": 0.44, "along_air_termination": True},
                    {"length_m": 6.0, "kc": 0.66},
                ],
            }
        ],
    }
    rejected = client.post("/api/v1/calculations/separation-distance", json=payload)
    assert rejected.status_code == 422
    assert "continuous_metal_roof_natural_air_termination=True" in rejected.text

    payload["separation_points"][0]["continuous_metal_roof_natural_air_termination"] = True
    accepted = client.post("/api/v1/calculations/separation-distance", json=payload)
    assert accepted.status_code == 200
    result = accepted.json()[0]
    assert result["required_distance_s_m"] == 0.3168
    assert "NOTE 1" in result["formula_trace"]
    assert "disregarded" in result["formula_trace"]


def test_separation_bonded_network_exemption_is_explicit_and_disclosed_at_api():
    payload = {
        "name": "Bonding Network API Test",
        "lps_class": "I",
        "bonding_network_iec_62305_4_5_3_installed": True,
        "building": {"length_m": 20, "width_m": 10, "height_m": 15, "roof_type": "flat"},
        "separation_points": [
            {
                "id": "sp-bonded",
                "name": "Bonded location",
                "x": 1,
                "y": 1,
                "z": 15,
                "associated_node_id": "n1",
                "insulation_medium": "air",
                "physical_distance_m": 0.25,
            }
        ],
    }
    response = client.post("/api/v1/calculations/separation-distance", json=payload)
    assert response.status_code == 200
    result = response.json()[0]
    assert result["required_distance_s_m"] == 0.0
    assert result["pass_compliance"] is True
    assert result["status"] == "WARNING"
    assert "user attests" in result["formula_trace"]
    assert "not independently verified" in result["formula_trace"]


def test_separation_bonded_network_attestation_rejects_non_boolean_api_input():
    payload = {
        "name": "Invalid Bonding Attestation",
        "lps_class": "I",
        "bonding_network_iec_62305_4_5_3_installed": "yes",
        "building": {"length_m": 20, "width_m": 10, "height_m": 15, "roof_type": "flat"},
        "separation_points": [],
    }
    response = client.post("/api/v1/calculations/separation-distance", json=payload)
    assert response.status_code == 422
    assert "must be a boolean attestation" in response.text


def test_spd_multiservice_c26_api_returns_topology_findings():
    payload = {
        "equipment_id": "router-1",
        "ports": [
            {
                "port_id": "power-in",
                "service_type": "power",
                "metallic": True,
                "earthing_point_id": "BB-A",
                "spd_installed": True,
            },
            {
                "port_id": "ethernet",
                "service_type": "telecommunication",
                "metallic": True,
                "earthing_point_id": "BB-B",
                "spd_installed": False,
            },
        ],
    }
    response = client.post("/api/v1/calculations/spd-multiservice", json=payload)
    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "NON_COMPLIANT"
    assert result["missing_additional_spd_ports"] == ["ethernet"]
    assert result["distinct_earthing_points"] == ["BB-A", "BB-B"]
    assert "different earthing points" in " ".join(result["findings"])
    assert "does not certify compliance" in result["disclosure"]


def test_pdf_report_endpoint():
    payload = {
        "name": "PDF Test Project",
        "lps_class": "I",
        "building": {"length_m": 20, "width_m": 10, "height_m": 15, "roof_type": "flat"},
        "nodes": [{"id": "n1", "x": 0, "y": 0, "z": 15, "node_type": "air_termination"}],
        "segments": [],
        "separation_points": [
            {
                "id": "sp1",
                "name": "Test Point",
                "x": 1,
                "y": 1,
                "z": 15,
                "associated_node_id": "n1",
                "insulation_medium": "air",
                "physical_distance_m": 2.0,
            }
        ],
    }
    response = client.post("/api/v1/reports/pdf", json=payload)
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert len(response.content) > 1000
