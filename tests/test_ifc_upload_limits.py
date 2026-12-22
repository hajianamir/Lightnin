"""Operational size/complexity bounds for untrusted IFC upload payloads."""

from aegislps_api.main import MAX_IFC_UPLOAD_BYTES, app
from aegislps_engine.ifc_importer import MAX_IFC_CARTESIAN_POINTS
from fastapi.testclient import TestClient

client = TestClient(app)


def _upload_ifc(payload: bytes):
    return client.post(
        "/api/v1/imports/ifc",
        files={"file": ("model.ifc", payload, "application/octet-stream")},
    )


def test_ifc_upload_rejects_payload_over_byte_limit_with_413():
    payload = b"ISO-10303-21;" + b" " * MAX_IFC_UPLOAD_BYTES

    response = _upload_ifc(payload)

    assert response.status_code == 413
    assert str(MAX_IFC_UPLOAD_BYTES) in response.json()["detail"]


def test_ifc_upload_rejects_cartesian_point_complexity_over_limit_with_413():
    header = b"ISO-10303-21;\nDATA;\n"
    entity = b"#1=IFCCARTESIANPOINT((0.,0.,0.));\n"
    payload = header + entity * (MAX_IFC_CARTESIAN_POINTS + 1) + b"ENDSEC;\nEND-ISO-10303-21;"

    response = _upload_ifc(payload)

    assert len(payload) < MAX_IFC_UPLOAD_BYTES
    assert response.status_code == 413
    assert str(MAX_IFC_CARTESIAN_POINTS) in response.json()["detail"]


def test_ifc_upload_within_limits_still_parses():
    payload = (
        b"ISO-10303-21;\nDATA;\n"
        b"#1=IFCCARTESIANPOINT((0.,0.,0.));\n"
        b"#2=IFCCARTESIANPOINT((20.,10.,8.));\n"
        b"ENDSEC;\nEND-ISO-10303-21;"
    )

    response = _upload_ifc(payload)

    assert response.status_code == 200
    assert response.json()["parsed"] is True
    assert response.json()["detected_building"] == {
        "length_m": 20.0,
        "width_m": 10.0,
        "height_m": 8.0,
        "roof_type": None,
    }
