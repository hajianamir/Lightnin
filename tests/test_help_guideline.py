"""The in-app HTML help guideline must stay in sync with the software it
describes: every API route and every engine/geometry module must be named,
the release verdict must be present verbatim, and the header help icon must
link to it. (User request 2026-12-23: comprehensive HTML reference guideline.)
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HELP_HTML = ROOT / "apps" / "web" / "public" / "help.html"
API_MAIN = ROOT / "services" / "api" / "aegislps_api" / "main.py"
APP_TSX = ROOT / "apps" / "web" / "src" / "App.tsx"


def _help_text() -> str:
    assert HELP_HTML.is_file(), f"missing help guideline: {HELP_HTML}"
    return HELP_HTML.read_text(encoding="utf-8")


def test_help_guideline_covers_every_api_route():
    text = _help_text()
    routes = set(re.findall(r'"/((?:api/v1)/[^"]+|health)"', API_MAIN.read_text(encoding="utf-8")))
    assert len(routes) >= 29
    missing = sorted(r for r in routes if f"/{r}" not in text)
    assert not missing, f"help guideline does not document routes: {missing}"


def test_help_guideline_covers_every_engine_module():
    text = _help_text()
    engine_dir = ROOT / "services" / "calculation-engine" / "aegislps_engine"
    geometry_dir = ROOT / "packages" / "geometry" / "aegislps_geometry"
    modules = [
        p.stem
        for p in sorted(engine_dir.glob("*.py")) + sorted(geometry_dir.glob("*.py"))
        if p.name != "__init__.py"
    ]
    assert len(modules) >= 29
    missing = [m for m in modules if m not in text]
    assert not missing, f"help guideline does not document modules: {missing}"


def test_help_guideline_carries_verdict_and_honesty_semantics():
    text = _help_text()
    # AGENTS.md: the verdict is never removed/softened in any artifact.
    assert "NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE" in text
    assert "not calculable" in text.lower()
    for section in ("Rolling-sphere", "Separation distance", "zoned", "touch/step", "UQ"):
        assert section.lower() in text.lower(), f"help guideline missing section topic: {section}"


def test_header_help_icon_links_to_guideline():
    tsx = APP_TSX.read_text(encoding="utf-8")
    assert 'data-testid="help-icon"' in tsx
    assert 'href="/help.html"' in tsx
    assert 'target="_blank"' in tsx
