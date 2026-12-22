"""Real API report-download round trips with container/file framing assertions."""

from __future__ import annotations

import io
import os
import zipfile
from pathlib import Path

from aegislps_api.main import app
from fastapi.testclient import TestClient

client = TestClient(app)

_PROJECT = {
    "name": "Report Download Byte Round Trip",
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


def _save_ci_artifact(filename: str, payload: bytes) -> None:
    artifact_dir = os.environ.get("AEGISLPS_REPORT_TEST_ARTIFACT_DIR")
    if artifact_dir:
        path = Path(artifact_dir)
        path.mkdir(parents=True, exist_ok=True)
        (path / filename).write_bytes(payload)


def test_docx_report_api_download_has_valid_ooxml_bytes_and_ci_artifact():
    response = client.post("/api/v1/reports/docx", json=_PROJECT)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )
    assert response.content.startswith(b"PK\x03\x04")
    assert zipfile.is_zipfile(io.BytesIO(response.content))
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        assert "[Content_Types].xml" in archive.namelist()
        assert "word/document.xml" in archive.namelist()
        assert archive.testzip() is None
    _save_ci_artifact("api-report.docx", response.content)


def test_pdf_report_api_download_has_pdf_framing_and_ci_artifact():
    response = client.post("/api/v1/reports/pdf", json=_PROJECT)

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF-")
    assert b"%%EOF" in response.content[-2048:]
    assert len(response.content) > 1000
    _save_ci_artifact("api-report.pdf", response.content)
