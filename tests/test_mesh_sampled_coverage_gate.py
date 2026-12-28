"""Regression tests that finite mesh samples are never advertised as certified coverage."""

import numpy as np
import pytest
from aegislps_geometry.mesh_rolling_sphere import (
    BARYCENTRIC_SUBDIVISION_N,
    ArbitraryMeshRollingSphereEngine,
    MeshRollingSphereInput,
    TriangleFace,
    barycentric_grid,
)


def test_all_sample_points_can_pass_while_an_interstitial_point_is_exposed():
    radius_m = 20.0
    tip_height_m = 0.005
    side_m = 12.0
    weights = barycentric_grid(BARYCENTRIC_SUBDIVISION_N)
    tips = [(w1 * side_m, w2 * side_m, tip_height_m) for _, w1, w2 in weights]
    triangle = TriangleFace(
        id="sample-grid-gap",
        v0=(0.0, 0.0, 0.0),
        v1=(side_m, 0.0, 0.0),
        v2=(0.0, side_m, 0.0),
    )
    engine = ArbitraryMeshRollingSphereEngine()
    result = engine.evaluate_mesh_protection(
        MeshRollingSphereInput(
            sphere_radius_m=radius_m,
            triangles=[triangle],
            air_termination_tips=tips,
        )
    )

    assert len(tips) == len(weights) == 91
    face = result.face_clearances[0]
    assert result.coverage_percentage == 100.0
    assert result.unprotected_faces_count == 0
    assert result.coverage_certified is False
    assert result.status == "SAMPLED_FULL_COVERAGE_UNVERIFIED"
    assert face.is_protected is None
    assert face.coverage_certified is False
    assert face.status == "SAMPLED_PROTECTED_UNVERIFIED"

    sample_tip_arrays = [np.asarray(tip, dtype=np.float64) for tip in tips]
    midpoint_is_protected, _ = engine._evaluate_sample_point(
        np.asarray((0.5, 0.0, 0.0), dtype=np.float64), radius_m, sample_tip_arrays
    )
    assert midpoint_is_protected is False


def test_f05_area_weighted_coverage_is_a_measure_not_a_face_count():
    """Audit F-05: on a 30x30 m roof (z=3) with one 10 m rod at the centre and
    R=20 m, the audit's independent geometry gives approx 16% true area
    coverage while the face-count percentage reports approx 2.8% (partly
    exposed faces count as zero). The area-weighted sampled fraction must sit
    far above the face-count figure and near the true area fraction."""
    side = 30.0
    z = 3.0
    n = 6
    step = side / n
    triangles = []
    for ix in range(n):
        for iy in range(n):
            x0, y0 = ix * step, iy * step
            x1, y1 = x0 + step, y0 + step
            cid = f"c{ix}_{iy}"
            triangles.append(
                TriangleFace(
                    id=f"{cid}a",
                    v0=(x0, y0, z),
                    v1=(x1, y0, z),
                    v2=(x1, y1, z),
                )
            )
            triangles.append(
                TriangleFace(
                    id=f"{cid}b",
                    v0=(x0, y0, z),
                    v1=(x1, y1, z),
                    v2=(x0, y1, z),
                )
            )
    engine = ArbitraryMeshRollingSphereEngine()
    result = engine.evaluate_mesh_protection(
        MeshRollingSphereInput(
            sphere_radius_m=20.0,
            triangles=triangles,
            air_termination_tips=[(15.0, 15.0, 10.0)],
        )
    )

    # Face areas tile the 900 m^2 roof.
    assert sum(f.face_area_m2 for f in result.face_clearances) == pytest.approx(900.0)
    # Face-count metric stays the legacy (biased-low) figure...
    assert result.coverage_percentage < 10.0
    # ...while the area-weighted sampled estimate is a surface measure near
    # the audit's exact 16% (sample-grid estimate, generous band).
    assert 0.08 < result.sampled_area_coverage_fraction < 0.30
    assert result.sampled_area_coverage_fraction > result.coverage_percentage / 100.0
    assert result.sampled_area_exposed_fraction == pytest.approx(
        1.0 - result.sampled_area_coverage_fraction, abs=1e-6
    )
    # Still not certified: sampled fractions are estimates.
    assert result.coverage_certified is False
