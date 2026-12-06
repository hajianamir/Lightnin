"""Regression tests that finite mesh samples are never advertised as certified coverage."""

import numpy as np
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
