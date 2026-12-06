"""HVI conductor screening with explicit, user-supplied product ratings.

IEC TS 62561-8 provides requirements for insulating down-conductors, but the
product-specific separation ratings, impulse ratings, route limits, and terminal
bonding instructions are not universal constants in the bundled IEC references.
This module therefore carries no built-in vendor catalogue values. It performs
only an arithmetic screening against ratings supplied for the selected product;
it does not certify an installation or verify the cited product documentation.
"""

import math
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_VALID_LPS_CLASSES = ("I", "II", "III", "IV")


HVI_SCREENING_LIMITATIONS = (
    "Screening only: results use user-supplied product ratings and source text, "
    "which are not independently authenticated. This calculation does not verify "
    "IEC TS 62561-8 conformity, manufacturer instructions, installation details, "
    "routing, field distribution, or overall lightning-protection compliance. "
    "A qualified lightning-protection engineer must verify the selected product "
    "and its installation against current manufacturer documentation and project conditions."
)


class HVIConductorSelectionInput(BaseModel):
    """Inputs for an HVI product screening; product specifications are never defaulted.

    ``lps_class`` and ``ambient_installation_type`` are retained as project context.
    They do not alter the comparisons in this module. Vendor-specific values must
    be entered from the exact product documentation used for the project.
    """

    model_config = ConfigDict(allow_inf_nan=False)

    lps_class: str
    required_equivalent_separation_s_air_m: float
    down_conductor_route_length_m: float
    hvi_conductor_model: str
    ambient_installation_type: str
    rated_equivalent_separation_s_air_m: float | None = None
    maximum_permitted_route_length_m: float | None = None
    # Dielectric impulse withstand voltage is optional and distinct from lightning-current capacity.
    rated_impulse_withstand_kv: float | None = None
    required_lightning_impulse_current_ka: float | None = None
    rated_lightning_impulse_current_ka: float | None = None
    manufacturer_datasheet_source: str | None = None
    requires_capacitive_sealing_ground: bool | None = None

    @field_validator("lps_class", mode="before")
    @classmethod
    def _validate_lps_class(cls, value: Any) -> str:
        if not isinstance(value, str) or value not in _VALID_LPS_CLASSES:
            raise ValueError(f"Unknown LPS class {value!r}; expected one of {_VALID_LPS_CLASSES}.")
        return value

    @field_validator(
        "required_equivalent_separation_s_air_m",
        "down_conductor_route_length_m",
        "rated_equivalent_separation_s_air_m",
        "maximum_permitted_route_length_m",
        "rated_impulse_withstand_kv",
        "required_lightning_impulse_current_ka",
        "rated_lightning_impulse_current_ka",
        mode="before",
    )
    @classmethod
    def _validate_positive_values(cls, value: Any, info) -> float | None:
        if value is None and info.field_name in {
            "rated_equivalent_separation_s_air_m",
            "maximum_permitted_route_length_m",
            "rated_impulse_withstand_kv",
            "required_lightning_impulse_current_ka",
            "rated_lightning_impulse_current_ka",
        }:
            return None
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{info.field_name} must be a finite number > 0, not bool.")
        result = float(value)
        if not math.isfinite(result) or result <= 0.0:
            raise ValueError(f"{info.field_name} must be finite and > 0, got {value!r}.")
        return result

    @field_validator("hvi_conductor_model", "ambient_installation_type", mode="before")
    @classmethod
    def _validate_nonempty_text(cls, value: Any, info) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{info.field_name} must be a non-empty string.")
        return value.strip()

    @field_validator("manufacturer_datasheet_source", mode="before")
    @classmethod
    def _validate_source_text(cls, value: Any) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str) or not value.strip():
            raise ValueError("manufacturer_datasheet_source must be non-empty when provided.")
        return value.strip()

    @field_validator("requires_capacitive_sealing_ground", mode="before")
    @classmethod
    def _validate_optional_grounding_requirement(cls, value: Any) -> bool | None:
        if value is not None and not isinstance(value, bool):
            raise ValueError("requires_capacitive_sealing_ground must be a boolean or None.")
        return value

    @model_validator(mode="after")
    def _validate_source_for_product_ratings(self) -> "HVIConductorSelectionInput":
        has_product_rating = any(
            value is not None
            for value in (
                self.rated_equivalent_separation_s_air_m,
                self.maximum_permitted_route_length_m,
                self.rated_impulse_withstand_kv,
                self.required_lightning_impulse_current_ka,
                self.rated_lightning_impulse_current_ka,
                self.requires_capacitive_sealing_ground,
            )
        )
        if has_product_rating and self.manufacturer_datasheet_source is None:
            raise ValueError(
                "manufacturer_datasheet_source is required when product ratings or requirements are supplied."
            )
        if not has_product_rating and self.manufacturer_datasheet_source is not None:
            raise ValueError(
                "manufacturer_datasheet_source cannot be supplied without product ratings or requirements."
            )
        return self


class HVIConductorSelectionResult(BaseModel):
    hvi_conductor_model: str
    lps_class: str
    ambient_installation_type: str
    equivalent_separation_distance_se_m: float | None
    required_s_air_m: float
    is_adequate_insulation: bool | None
    max_permitted_route_length_m: float | None
    length_limit_exceeded: bool | None
    rated_impulse_withstand_kv: float | None
    required_lightning_impulse_current_ka: float | None
    rated_lightning_impulse_current_ka: float | None
    is_adequate_lightning_impulse_current: bool | None
    requires_capacitive_sealing_ground: bool | None
    manufacturer_datasheet_source: str | None
    product_data_complete: bool
    status: str
    independent_engineering_review_status: str = "NOT_REVIEWED"
    approval_status: str = "NOT_APPROVED"
    assessment_basis: str
    limitations: list[str] = Field(default_factory=lambda: [HVI_SCREENING_LIMITATIONS])
    technical_specifications: list[str] = Field(default_factory=list)


class HVIConductorAssistant:
    """Screen user-provided HVI ratings without asserting product approval.

    IEC TS 62561-8 is the relevant requirements reference for insulating
    down-conductors, but this assistant does not independently evaluate conformity
    or replace manufacturer installation instructions. Missing specifications
    produce indeterminate results rather than inferred model values.
    """

    def evaluate_hvi_selection(
        self, inp: HVIConductorSelectionInput
    ) -> HVIConductorSelectionResult:
        if not isinstance(inp, HVIConductorSelectionInput):
            raise TypeError("inp must be an HVIConductorSelectionInput instance.")

        rated_separation = inp.rated_equivalent_separation_s_air_m
        maximum_route_length = inp.maximum_permitted_route_length_m
        is_adequate = (
            None
            if rated_separation is None
            else rated_separation >= inp.required_equivalent_separation_s_air_m
        )
        length_exceeded = (
            None
            if maximum_route_length is None
            else inp.down_conductor_route_length_m > maximum_route_length
        )
        impulse_current_adequate = (
            None
            if inp.required_lightning_impulse_current_ka is None
            or inp.rated_lightning_impulse_current_ka is None
            else inp.rated_lightning_impulse_current_ka >= inp.required_lightning_impulse_current_ka
        )
        product_data_complete = (
            rated_separation is not None
            and maximum_route_length is not None
            and inp.required_lightning_impulse_current_ka is not None
            and inp.rated_lightning_impulse_current_ka is not None
            and inp.requires_capacitive_sealing_ground is not None
            and inp.manufacturer_datasheet_source is not None
        )

        if not product_data_complete:
            status = "INDETERMINATE_PRODUCT_DATA_INCOMPLETE"
        elif is_adequate and not length_exceeded and impulse_current_adequate:
            status = "SCREENING_PASS_USER_SUPPLIED_DATA"
        else:
            status = "SCREENING_FAIL_USER_SUPPLIED_DATA"

        technical_specifications = [
            f"Product identifier supplied by user: {inp.hvi_conductor_model}.",
            f"Project LPS class context: {inp.lps_class}; this class is not used to infer product ratings.",
            f"Installation context supplied by user: {inp.ambient_installation_type}; not evaluated by this screening.",
            f"Required equivalent separation distance in air: {inp.required_equivalent_separation_s_air_m:g} m.",
            f"Entered route length: {inp.down_conductor_route_length_m:g} m.",
        ]
        if rated_separation is None:
            technical_specifications.append(
                "No product-rated equivalent separation distance was supplied; insulation adequacy is indeterminate."
            )
        else:
            technical_specifications.append(
                f"User-supplied product equivalent separation rating: {rated_separation:g} m in air."
            )
        if maximum_route_length is None:
            technical_specifications.append(
                "No maximum route length was supplied; route-length screening is indeterminate."
            )
        else:
            technical_specifications.append(
                f"User-supplied maximum permitted route length: {maximum_route_length:g} m."
            )
        if inp.rated_impulse_withstand_kv is None:
            technical_specifications.append(
                "No dielectric impulse-withstand voltage rating was supplied; no voltage-withstand conclusion is made."
            )
        else:
            technical_specifications.append(
                f"User-supplied dielectric impulse withstand voltage: {inp.rated_impulse_withstand_kv:g} kV."
            )
        if inp.required_lightning_impulse_current_ka is None:
            technical_specifications.append(
                "No required lightning impulse current was supplied; current-capacity comparison is indeterminate."
            )
        else:
            technical_specifications.append(
                f"Project-required lightning impulse current: {inp.required_lightning_impulse_current_ka:g} kA."
            )
        if inp.rated_lightning_impulse_current_ka is None:
            technical_specifications.append(
                "No product-rated lightning impulse current was supplied; current-capacity comparison is indeterminate."
            )
        else:
            technical_specifications.append(
                f"User-supplied product lightning impulse current rating: "
                f"{inp.rated_lightning_impulse_current_ka:g} kA."
            )
        if inp.requires_capacitive_sealing_ground is None:
            technical_specifications.append(
                "Product-specific capacitive sealing-end grounding requirement was not supplied; verify manufacturer instructions."
            )
        else:
            technical_specifications.append(
                "User-supplied product data "
                + ("require" if inp.requires_capacitive_sealing_ground else "do not require")
                + " capacitive sealing-end grounding; verify the exact installation instructions."
            )
        if inp.manufacturer_datasheet_source is not None:
            technical_specifications.append(
                f"User-supplied product-data source: {inp.manufacturer_datasheet_source}."
            )
        technical_specifications.append(
            "Independent engineering review: NOT REVIEWED; engineering approval: NOT APPROVED."
        )
        technical_specifications.append(HVI_SCREENING_LIMITATIONS)

        return HVIConductorSelectionResult(
            hvi_conductor_model=inp.hvi_conductor_model,
            lps_class=inp.lps_class,
            ambient_installation_type=inp.ambient_installation_type,
            equivalent_separation_distance_se_m=rated_separation,
            required_s_air_m=inp.required_equivalent_separation_s_air_m,
            is_adequate_insulation=is_adequate,
            max_permitted_route_length_m=maximum_route_length,
            length_limit_exceeded=length_exceeded,
            rated_impulse_withstand_kv=inp.rated_impulse_withstand_kv,
            required_lightning_impulse_current_ka=inp.required_lightning_impulse_current_ka,
            rated_lightning_impulse_current_ka=inp.rated_lightning_impulse_current_ka,
            is_adequate_lightning_impulse_current=impulse_current_adequate,
            requires_capacitive_sealing_ground=inp.requires_capacitive_sealing_ground,
            manufacturer_datasheet_source=inp.manufacturer_datasheet_source,
            product_data_complete=product_data_complete,
            status=status,
            assessment_basis=(
                "complete user-supplied product rating comparison"
                if product_data_complete
                else "insufficient user-supplied product data for complete screening"
            ),
            limitations=[HVI_SCREENING_LIMITATIONS],
            technical_specifications=technical_specifications,
        )
