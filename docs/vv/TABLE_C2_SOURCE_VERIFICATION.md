# Table C.2 Source Verification Record

**Result:** All Table C.2 category/factor values and merged-cell assignments verified against the user-provided IEC 62305-2:2024 copy; D-019's OCR mapping issue is resolved.  
**Reviewed:** 2026-12-12  
**Source identity:** User-provided PDF represented as IEC 62305-2:2024, Edition 3.0; Table C.2 on the printed page 73. SHA-256 of the supplied file: `00e1935a5d9867a9d9557e24f4408477ed60b79379fb1e943c12fc5d200c969c`.

> **Correction 2026-12-23 (D-033).** The low-loss `L_T`/`L_D` reading recorded below was wrong.
> In the bundled `docs/IEC_62305-2-2024.html` both cells span all four category rows, and the
> standard's own Annex F uses `L_T` = 10⁻² and `L_D` = 10⁻¹ for low-loss zones (Tables F.7, F.16,
> F.17, F.30, F.31). Code and test now use those values. The PDF named above is not in the
> repository, so its page was not re-read. **Owner confirmation 2026-12-23:** the owner confirmed
> the corrected low-row reading against printed p. 73. All other cells agree with the HTML.
> The original record follows.

## Review method

The Table C.2 page was rendered and visually read by column and row boundaries. This avoids the known OCR/layout ambiguity in the repository extract. The row-spanning cells were checked in their actual visual positions; the `L_T` and `L_D` values are shared across the high-loss and normal-loss rows, rather than separate values attached to one row by OCR order. The loss-factor code and tests now reflect that merged-cell structure. No Table C.2 `L_T`/`L_D` blank is inferred for these categories; the inspected values are populated or shared by merged cells. The supplied standard text/table is not reproduced in this record.

## Decisions and implementation

- For range-valued populated cells, `loss()` uses the table's recommended highest-value default. This is a default policy, not a claim that the table mandates that choice for every project.
- Populated cells for all four loss categories and all six factors were checked against the supplied page. The high/normal row-spanning `L_T`/`L_D` cells are applied to both categories.
- The very-high `L_T` cell is populated and its `L_D` cell shares the high-row range; the low `L_T` and `L_D` cells are populated ranges. Their upper defaults are implemented and tested. `R_A` is calculable for all four categories.
- The `L_F1`, `L_F2`, `L_O1`, and `L_O2` values are populated and independently pinned for each category. Footnote conditions remain part of the designer's selection of applicable losses; the implemented defaults do not assert that those conditions apply at a particular site.

## Verification evidence

- `tests/test_risk_factors_2024.py::test_table_c2_populated_cells_match_provided_primary_copy` checks each category/factor against a separate transcription made from the supplied page.
- `tests/test_risk_factors_2024.py::test_table_c2_populated_touch_loss_values_flow_through_both_engines` checks that both engines use the populated `L_T` cells and include `R_A` in their component sums for all categories.
- `tests/test_risk_inputs_b2.py` also checks the low-category API output preserves calculable `R_A`.

## Limits

This record closes the Table C.2 transcription/OCR issue only. It does not independently validate the rest of IEC 62305-2 risk equations, all risk-factor tables, the completeness of either risk engine, or the suitability of an assessment for a real installation. The release verdict remains `NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE` for the other documented blockers and scope limits.
