import pytest
from aegislps_api.main import app
from aegislps_engine.hvi_conductor import (
    HVIConductorAssistant,
    HVIConductorSelectionInput,
)
from fastapi.testclient import TestClient


@pytest.mark.parametrize(
    (
        "lps_class",
        "product",
        "required_separation_m",
        "route_length_m",
        "rated_separation_m",
        "max_route_length_m",
        "required_impulse_current_ka",
        "rated_impulse_current_ka",
        "source",
    ),
    [
        (
            "I",
            "DEHN HVI P RIV 90 27 L6M SW, part 819160",
            0.85,
            11.0,
            0.90,
            11.25,
            200.0,
            200.0,
            "https://www.dehn-international.com/sites/default/files/media/files/"
            "hvi_power_conductor_pre-assembled_installation_inside_the_tube.pdf",
        ),
        (
            "II",
            "OBO isCon Pro 75 SW, item 5408008",
            0.70,
            12.0,
            0.75,
            12.50,
            150.0,
            150.0,
            "https://www.obo-bettermann.com/datasheet/en-xi/5408008/"
            "isCon_Pro_75_SW-5408008-en_GB.pdf; OBO mounting instructions, Table 8",
        ),
    ],
)
def test_manufacturer_reference_values_are_compared_without_granting_approval(
    lps_class: str,
    product: str,
    required_separation_m: float,
    route_length_m: float,
    rated_separation_m: float,
    max_route_length_m: float,
    required_impulse_current_ka: float,
    rated_impulse_current_ka: float,
    source: str,
) -> None:
    result = HVIConductorAssistant().evaluate_hvi_selection(
        HVIConductorSelectionInput(
            lps_class=lps_class,
            required_equivalent_separation_s_air_m=required_separation_m,
            down_conductor_route_length_m=route_length_m,
            hvi_conductor_model=product,
            ambient_installation_type="manufacturer-specific installed arrangement not supplied",
            rated_equivalent_separation_s_air_m=rated_separation_m,
            maximum_permitted_route_length_m=max_route_length_m,
            required_lightning_impulse_current_ka=required_impulse_current_ka,
            rated_lightning_impulse_current_ka=rated_impulse_current_ka,
            manufacturer_datasheet_source=source,
            # The source facts alone do not settle this configuration-specific item.
            requires_capacitive_sealing_ground=None,
        )
    )

    assert result.is_adequate_insulation is True
    assert result.length_limit_exceeded is False
    assert result.is_adequate_lightning_impulse_current is True
    assert result.product_data_complete is False
    assert result.status == "INDETERMINATE_PRODUCT_DATA_INCOMPLETE"
    assert result.independent_engineering_review_status == "NOT_REVIEWED"
    assert result.approval_status == "NOT_APPROVED"
    assert "not independently authenticated" in result.limitations[0]
    assert any(
        "Product-specific capacitive sealing-end grounding requirement was not supplied"
        in specification
        for specification in result.technical_specifications
    )


def test_hvi_api_exposes_review_and_approval_as_open_gates():
    payload = {
        "lps_class": "II",
        "required_equivalent_separation_s_air_m": 0.70,
        "down_conductor_route_length_m": 12.0,
        "hvi_conductor_model": "OBO isCon Pro 75 SW, item 5408008",
        "ambient_installation_type": "installation configuration pending review",
        "rated_equivalent_separation_s_air_m": 0.75,
        "maximum_permitted_route_length_m": 12.50,
        "required_lightning_impulse_current_ka": 150.0,
        "rated_lightning_impulse_current_ka": 150.0,
        "manufacturer_datasheet_source": "https://www.obo-bettermann.com/datasheet/en-xi/5408008/isCon_Pro_75_SW-5408008-en_GB.pdf",
        "requires_capacitive_sealing_ground": None,
    }
    with TestClient(app) as client:
        response = client.post("/api/v1/calculations/hvi-selection", json=payload)

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "INDETERMINATE_PRODUCT_DATA_INCOMPLETE"
    assert result["is_adequate_lightning_impulse_current"] is True
    assert result["independent_engineering_review_status"] == "NOT_REVIEWED"
    assert result["approval_status"] == "NOT_APPROVED"
