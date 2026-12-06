# AUDIT RUNTIME BASELINE (established by lead)

## Environment constraints (verified, not assumed)
- DSH sandbox has NO network egress: pip install/download hangs (verified pwsh-478b2118b2ff4a59 timed out; earlier full install stalled 37+ min).
- DSH bundled Python 3.12.14 has: numpy 2.3.5, pandas, python-docx, lxml. It LACKS: pydantic, fastapi, scipy, sqlalchemy, networkx, shapely, pint, ezdxf, reportlab, pytest, httpx.
- System C:\Python315 (3.15.2): too new for scientific stack; and its pip deps not present.
- System C:\Users\IGISCO\AppData\Local\Programs\Python\Python312 (3.12.3): BROKEN stdlib ("Could not find the standard library directory").
- Consequence: the FastAPI/pytest suite CANNOT be executed in this sandbox. Only pure-python (stdlib math + numpy) reference oracles can be run.

## Runnable import status (verified)
- IMPORT OK: aegislps_geometry.rolling_sphere, aegislps_geometry.protective_angle (numpy-only, no pydantic).
- IMPORT FAIL (need pydantic): all aegislps_engine/* and aegislps_domain/* and aegislps_standards/*.
- aegislps_api.main additionally needs fastapi.

## Verification method to be used by all auditors
Because runtime execution of the project is blocked, each auditor MUST:
1. Read the project module source.
2. Locate the governing clause in the bundled primary-source standard (docs/62305-1-2024.md, 62305-2-2024.md, 62305-3-2024.md, 62305-4-2024.md, 80-2013.md, 81-2025.md, 142-2007.md). Cite line numbers.
3. Write an INDEPENDENT pure-Python oracle (stdlib math / numpy only, no project imports) that encodes the standard's formula, and run it via the DSH python to produce reference numbers.
4. Compare the project's formula/algebra to the oracle analytically. Report MATCH / MISMATCH with numeric deltas and the exact standard clause.
5. Where a value is graphical (IEC 62305-3 Figure 1 / Figure 5) and only digitized anchors exist, mark it GRAPHICAL-TOLERANCE (acceptable if tolerance disclosed) rather than MISMATCH.

## Primary-source availability
All bundled standard .md files are real extractable text (verified: 62305-3 Table 2 rolling-sphere radii 20/30/45/60 m and mesh 5/10/15/20 m confirmed at lines 790-802, matching rolling_sphere.py exactly).
