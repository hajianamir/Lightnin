# IEC 62305-2:2024 — Remaining Risk-Component Feasibility Review

**Review date:** 2026-12-12
**Disposition:** Completion is **not feasible with the current input/API model** without adding substantial site-, zone-, line-, and equipment-specific data. The Annex B equations in the supplied source do not justify defaulting missing factors to constants. The five components remain NOT CALCULABLE and the total R1 assessment remains partial and indeterminate. This is a documented feasibility finding, not evidence that Annex B or the total-risk assessment is complete.

## Sources reviewed

- Supplied standard text: `docs/62305-2-2024.md`, Annex B (Clauses B.6–B.10, Tables B.7–B.13), Annexes A/C, and Table 3.
- Supplied standard HTML: `docs/IEC_62305-2-2024.html` on `origin/main` source commit `2d0454e`; the checked-in Markdown text was used for the clause-level equation review. The standard is not reproduced here.
- Current interfaces and implementation: `services/calculation-engine/aegislps_engine/comprehensive_risk.py`, `risk_factors.py`, and `risk_frequencies.py`.

## Source requirements vs. available inputs

| Component | Table 3 relationship and Annex B dependency | Current input coverage | Disposition |
|---|---|---|---|
| R_M (flashes near structure) | Table 3 uses N_M × P_M × P_e × loss. Annex B B.6 gives P_M = P_SPD × P_MS when coordinated SPDs are used, otherwise P_M = P_MS; P_MS = (K_S1 × K_S2 × K_S3)^2 (B.6–B.7). | N_M is only calculable when structure equipment withstand U_w is supplied. Inputs do not describe LPZ/spatial-screen mesh widths, shield cascade, internal wiring/loop area and length, or system-specific coordinated-SPD performance/source. Exposure P_e is not represented separately from people-presence time; zone-specific loss is not represented. | NOT CALCULABLE. Do not infer shielding or K factors from LPS class, or treat the global SPD boolean as a complete coordinated-SPD design. |
| R_U (flash to line, touch voltage) | Table 3 uses (N_L + N_DJ) × P_U × P_UT × L_U. Annex B B.7 Eq. (B.10): P_U = P_am × P_EB × P_TWS × P_LD × C_LD × r_t. | Incoming line length/routing and some TWS/touch-protection facts exist. Missing or not sufficiently specified are N_DJ/adjacent-structure events, line-specific P_EB/LPL and bonding configuration, shield resistance and shield bond topology for P_LD, isolation/SPD details, and zone-specific P_UT and L_U. Existing touch-step probability is not a substitute for this complete per-line Annex B product. | NOT CALCULABLE. The current global TWS and touch flags do not establish the line-specific probabilities or Table 3 occupancy/loss terms. |
| R_V (flash to line, physical damage) | Table 3 uses (N_L + N_DJ) × P_V × P_e × L_V1 and/or the physical-damage term. Annex B B.8 Eq. (B.11): P_V = P_EB × P_LD × P_TWS × C_LD × r_f × r_p. | Fire factor/provisions and some line metadata exist, but line-specific P_EB, P_LD, C_LD, N_DJ, equipment exposure P_e, and zone-specific loss are missing. | NOT CALCULABLE. Global fire/provision values alone do not determine the line failure/bonding factors or zone exposure/loss. |
| R_W (flash to line, internal-system failure) | Table 3 uses (N_L + N_DJ) × P_W × P_e × P_I × L_W1 and/or the applicable physical-damage term. Annex B B.9 Eq. (B.12): P_W = P_SPD × P_TWS × P_LD × C_LD. | The current global SPD/TWS flags do not identify power vs telecommunications SPD performance, source-specific SPD probability, line-specific P_LD/C_LD, adjacent-structure events, system exposure P_e/P_I, or zone-specific losses. | NOT CALCULABLE. The supplied source requires source-/system-specific factors not represented by these global booleans. |
| R_Z (flash near incoming line) | Table 3 uses N_I × P_Z × P_e × P_I × L_Z1 and/or the applicable physical-damage term. Annex B B.10 Eq. (B.13): P_Z = P_SPD × P_TWS × C_LI. | N_I is estimated for a line section when its U_w is supplied. Missing are source-/line-specific SPD probability, verified warning/disconnection behavior, shielding/grounding/isolation state needed for C_LI, and system exposure/loss by zone. | NOT CALCULABLE. An input `shielded` boolean alone does not identify bonding-at-entrance or isolation conditions required by Table B.9. |

### Cross-cutting limitations

1. Table 3 requires component-specific rates, probabilities, exposure factors, and losses. Annex B's separate probabilities are not interchangeable. For example, P_U and P_V require P_LD, while P_W uses P_SPD × P_TWS × P_LD × C_LD and P_Z uses P_SPD × P_TWS × C_LI.
2. The current input schema is largely structure-wide and lacks risk-zone definitions. Annex C's typical Table C.2 values do not determine which loss categories, exposure hours, occupancy, or applicable component rows belong to each zone.
3. The current `IncomingServiceLine.shielded` flag is insufficient for Tables B.9/B.11/B.12: those distinguish line type/routing, shield resistance, shield bonding to the equipment bonding bar, equipment withstand, and isolation/SPD status.
4. N_DJ and topology for same-routing/distinct lines and overlapping collection areas must be resolved under Clauses 8.2/A.6 before line event counts can safely feed risk components. Current per-section event-rate output is intentionally not summed as risk.
5. The risk result correctly leaves R_M/R_U/R_V/R_W/R_Z as `None`, keeps `is_r1_acceptable=None`, and returns `risk_acceptance_status="INDETERMINATE"`. A partial sum of the other components must not establish acceptability against R_T.

## Decision and implementation boundary

No missing probabilities were fabricated, and no component was completed in this change: the missing data are not recoverable from the supplied standard alone. A future completion needs an explicit, validated model/schema for zones, line sections/topology, shielding/bonding/isolation, SPD type/performance per source, warning-system applicability, exposure times, and loss assignments, followed by independently calculated Table 3 component oracles and end-to-end API/report verification. Until then C-16/T-15 remains BLOCKED and this release remains **NOT VERIFIED — DO NOT RELEASE FOR ENGINEERING RELIANCE**.

## IEEE Std 80 source-scope check (context)

`docs/IEEE_80-2013.html` on `origin/main` source commit `2d0454e`, Scope 1.1, states the guide is primarily for 50–60 Hz power-frequency grounding and that quantitative analysis of lightning surges is beyond scope. IEEE 80's note that an AC grounding system may still provide some degree of protection against steep-front surges is not a quantitative surge-safety criterion. Accordingly, the touch/step endpoint remains explicitly AC grounding-fault screening only; its prospective voltage is a simplified hemispherical GPR/equivalent-radius estimate, not a full IEEE 80 grid/mesh-voltage calculation or lightning-surge assessment.
