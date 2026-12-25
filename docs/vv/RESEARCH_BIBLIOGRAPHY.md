# Research Bibliography — AegisLPS Independent V&V (Phase 3)

- Branch: `arena/bbc0e4ed-lightnin` · Baseline: `120f205f20729a2044e1038442e371f184c5d75d`
- Purpose: authoritative sources consulted **before** changing implementation, per the brief's
  "deep authoritative research per subject" requirement.
- Rule: repo `docs/` extracts are used as the **clause-verification oracle** (read-only); no
  standards text is reproduced in deliverables beyond short clause identifiers.
- Verification states used elsewhere: `VERIFIED` / `FAILED` / `BLOCKED` / `NOT APPLICABLE` / `OUT OF SCOPE`.

## A. Primary texts available in-repo (`docs/`, used as clause oracle)

| Source | Local extract | Research question(s) resolved | Result |
|---|---|---|---|
| IEEE Std 80-2013 | `docs/80-2013.md` (7315 ln; OCR-corrupted); HTML source on main at commit `2d0454e` | D-001: tolerable touch/step coefficients; C_s constants; application scope | Touch limit coefficient is 1.5 (two 3·C_s·ρ_s foot resistances in parallel); step coefficient is 6. The visible 5.1 belongs to a separate Thevenin touch-circuit impedance expression. IEEE 80 HTML Scope 1.1 confirms the 50/60 Hz AC substation grounding-fault domain and excludes quantitative lightning-surge analysis. The API is restricted to an AC screen and disclaims lightning use; no lightning-impulse applicability is claimed or blocked as an offered feature. |
| IEC 62305-2:2024 | `docs/62305-2-2024.md` (6383 ln) | D-002/D-003: loss factors and risk-component formulas | Table 3 (L1560–1615): components use Annex-B P-products × Table-C losses — no fixed 0.1/0.5/0.2 constants exist. Table C.1 (L3313): L_C1=L_M1=L_W1=L_Z1=L_O1 etc. Table C.2: all category/factor cells and row-spanning high/normal values verified against supplied copy; upper-bound default policy recorded in `TABLE_C2_SOURCE_VERIFICATION.md` (D-019). Eq. (B.14) (L3225): P_t = t_z/8760 occupancy factor ✓ implemented |
| IEC 62305-4:2024 | `docs/62305-4-2024.md` (4572 ln) | D-005/D-006/D-007: Annex H induced voltage | L4331–4490: (H.1) U_i1 = 0,7·h·k_c·k_s2·l_eq; (H.2) U_i2 = k_s1·k_s2·S·q; (H.3) U_i3 = 0,7·k_s1·k_s2·h·l_eq. Table H.1: q = 10/7,5/5 V/m² for LPL I/II/III-IV (q=1/√P). Table H.2: unshielded k_c = 1/0,66/0,44; **shielded structure k_c = K_S1/2**. Table H.3: k_s1=k_s2: no shield 1, mesh 0,12·w, solid (≥1 mm) 10⁻⁴; multi-shield product rule. **q=0 case list does NOT include "no LPS required"** (that condition belongs to the h=0 list only) |
| IEC 62305-1:2024 | `docs/62305-1-2024.md` (2893 ln) | D-008/D-009: material constants, temperature, fasteners | Table D.2 (L2016): ρ₀ Al 29 nΩm / steel 120 / Cu 17,8 / SS 700; α 4,0 / 6,5 / 3,92 / 0,8 ×10⁻³; γ 2700 / 7700 / 8920 / 8000; C_w 908 / 469 / 385 / 500. Eq. (D.7) gives temperature **rise** only; no maximum-temperature table exists in the part (unsourced `max_temp` confirmed). Eq. (D.10) electrodynamic force F = 2×10⁻⁷·i²·l/d (D.4.2.2). Fastener force: **no 500 N default supported**; 62305-3 L1441 defers fasteners to IEC 62561-4, whose HTML on main (source commit `2d0454e`) defines generic 200 N lateral / 50 N axial component tests; these are not installed-holder capacity ratings |
| IEC 62305-3:2024 | `docs/62305-3-2024.md` (4806 ln) | D-012/D-013/D-017/D-018 + geometry | §D.7.2.2 (L4642+ area): inspection frequencies = visual 1 yr + complete 3 yr (or complete 2 yr if visual skipped); severe-weather 6 mo visual + 1 yr complete; explosion risk 1 yr visual + 1 yr electrical. §5.4.2.2 (L1248): Type A **≥ 2 earth electrodes**; 0,5 m burial; 1 m setback (5.4.3); 10 Ω measurement exemption (Figure 5). Table 7 (L1480): Cu round 50 mm² (8 mm; reducible 28/6 mm). Table 8 (L1520+): earth-rod min dia Cu 15, Cu-coated steel 14 (US 12,7), HDG steel 14, SS 15 (US 12,7) mm. Table 9: bonding-bar→earth Cu 16 mm². Table 10: internal installation→bonding bar Cu 6 mm². Table D.1 (L2880): fixing centres 1000/500 mm. §D.5.3.5.2.2 (L3456): 0,2 Ω scope = RC natural components only. §5.2.2.4 (L876): mesh conditions a–f; Table 2 note (L807): +25 % single dimension with unchanged perimeter. §D.5.2.6.1 (L3055): roof-fixture triggers 0,3 m / 1,0 m² / 2,0 m / 1 m from ridge-edge. Figure 1 NOTE (L808): α for h<2 m taken at h=2 m. §D.7.2.4: SPD visual inspection is §9.3.2.2 in 62305-4 (L1345) |
| IEEE Std 142-2007 | `docs/142-2007.md` (7057 ln) | D-004 flat-strip model; nodal Grover L | §4.1.5 + Table 4-5 (L5665): "Formulas for the calculation of resistances to ground" — **formula bodies are image-only in the extract** (only title + NOTE: 3 m rods ÷288/298/307 per12,7/15,88/19,05 mm). Strip formula NOT text-verifiable → flat-strip stays `not calculable`. §4.2.4 (L5879): strips qualitative only. Grover multi-rod L verified earlier (used by nodal.py) |
| IEEE Std 81-2025 | `docs/81-2025.md` (5749 ln) | Wenner/soil-ionisation context for earthing.py | Wenner 4-point + soil ionisation references (earthing Corson/Bellaschi model still non-IEC — flagged in D-004-era notes, Phase 6 register) |

## B. External web research (this session)

| # | Source | Question | Takeaway used |
|---|---|---|---|
| W1 | [NRC Canada — Analysis of design calculations for electrical earthing systems](https://nrc-publications.canada.ca/eng/view/ft/?id=348d29c5-4b8d-4c30-a6e5-1dc38829693a) (search result; page fetch failed) | Flat-strip resistance formulas in literature | Confirms multiple incompatible strip formulas exist (BS 7430 eq. 28, IEEE Green Book eq. 29/30 with a>8b condition, Sunde eq. 31) — no single authoritative form; supports keeping `not calculable` until a primary text is verifiable |
| W2 | [Electrical Knowhow — Grounding Design Calculations Part One](http://www.electrical-knowhow.com/2013/11/Grounding-Design-Calculations-Part-One.html) (search result) | IEEE 142 strip electrode section | Attributes horizontal-strip/round-conductor + parallel-strip +90°/120°/cruciform formulas to IEEE 142 with parameters ρ, L, h, d (equivalent-cross-section diameter) — matches image-only Table 4-5 structure; formula bodies not in text |
| W3 | [Ver Pangonilo — Earth Rod Electrode Resistance PDF](https://pangonilo.com/index.php?sdmon=files%2FEarth_Rod_Resistance.pdf) (search result) | IEEE 142 Table 4-5 content | Confirms Table 4-5 = single rod + multiple rods (BS 7430 λ factors) formula set; rod formula R = ρ/(2πL)·[ln(8L/d)−1] consistent with code's Dwight usage |
| W4 | [SPD Coordination: The 10m Rule, Up Gradient and Energy Criteria](https://spds.global/blogs/spd-coordination/) and [SPD Coordination & Cascading Guide](https://viox.com/spd-coordination-cascading-guide/) (web research 2026-12-23) | IEC 61643-12 decoupling provenance (RELEASE_REPORT §5 item 6; D-037) | Secondary consensus: IEC 61643-12's normative requirement is *energy coordination* of the specific device pair; the familiar "10 m" is informative Annex F guidance (~1 µH/m ≈ 10 µH decoupling), not a standalone mandate. ≥ 10 m does not guarantee coordination (device V–I curves matter); < 10 m with a decoupling inductor or a factory-coordinated combined SPD can comply. Primary IEC 61643-12 text is not bundled, so the engine implements this as a disclosed screen with caller attestations (D-037) |
| W5 | [Analysis of the shielding effectiveness of reinforced concrete in case of a direct lightning strike](https://hal.science/hal-03328219/document) (web research 2026-12-23) | IEC 62305-4 Table A.4 steel rows corroboration (§5 item 5) | Peer-reviewed analysis uses the IEC 62305-4 steel-reinforcement relative permeability μ_r = 200 and the 25 kHz / 250 kHz / 1 MHz lightning frequency rows, consistent with the bundled IEC 62305-4:2024 HTML Table A.4 (primary oracle; formulas and Notes a–c extracted and matched to `lemp_engine.py` 2026-12-23) |
| W6 | [IEC 62305-3:2024 product page (IEC Webstore)](https://webstore.iec.ch/en/publication/33680) (web research 2026-12-23) | `max_temp` provenance context (§5 item 7) | The 2024 edition adds hot-spot temperature *rises* ΔT and t50 for metal sheets of given thickness (its Table 4) — case-specific rises, still no generic absolute conductor-temperature limit. Consistent with the primary IEC 62305-1:2024 Table D.2 extraction (ρ₀/α/γ/C_w only; rises via Eq. (D.7)/Table D.3): absolute limits remain caller-supplied project criteria (D-008) |

## C. Research items deliberately NOT started (out of scope / blocked)

| Item | State | Reason |
|---|---|---|
| NFPA 780 current edition clauses | `OUT OF SCOPE` (this pass) | No NFPA text in `docs/`; no licensed copy accessible. Any NFPA profile entry will be metadata-only and marked `NOT APPLICABLE` for calculation claims until a primary text is available |
| IEC 62561-2/-4/-5/-7 sources | `PARTIALLY RESOLVED` from HTML available on main at source commit `2d0454e` | Generic rod coating criteria, conductor-fastener test forces, housing classes/load tests, and compound resistivity-test method inspected; the applicable criteria are incorporated and provenance recorded. Product conformity/capacity, dimensions, density, resistivity, and site performance remain product-specific and are not inferred. |
| IEC 61643-11 / 61936-1 / EN 50522 / IEC 60364-5-54 clause text | `BLOCKED` (primary text absent) | Only referenced where the repo already cites them; no new claims derived |
| IEC 61643-12 (SPD selection/coordination) | `PARTIALLY RESOLVED` (2026-12-23, W4) | Primary text not bundled. Secondary sources agree the normative rule is device-pair energy coordination and the 10 m figure is informative Annex F screening guidance; the engine implements a disclosed screen with inductor/manufacturer attestations (D-037), never a clause-verified coordination claim |
| IEC 62858, 60060-1 | `NOT APPLICABLE` | No first-party code depends on them |

## D. Research → defect map

- D-001 → prior OCR-based conclusion was disproved; 1.5 restored from the touch-circuit equivalent-resistance derivation. IEEE 80 HTML Scope 1.1 inspected on main confirms AC grounding-fault scope and excludes lightning-surge analysis; API use is explicitly restricted to the AC screen, not a lightning-impulse assessment.
- D-002/D-003 → 62305-2 Table 3 + Table C.1/C.2 + (B.14) ✔ research done
- D-004 → strip not text-verifiable anywhere accessible ✔ decision: keep not-calculable
- D-005/D-006/D-007 → 62305-4 Annex H Tables H.1–H.3 ✔ research done
- D-008/D-009 → 62305-1 Table D.2, D.7, D.10; 62305-3 fastener→62561-4 ✔ research done
- D-010 → (code fix; no research needed)
- D-011 → (disclosure fix; km U(0.85,1.0) has no standard basis — must be labelled illustrative or made user-supplied)
- D-012 → 62305-3 §D.7.2.2, Table D.1, §5.4.2.2, D.5.3.5.2.2; 62305-4 §9.3.2.2 ✔ research done
- D-013 → 62305-3 §5.2.2.4, Table 2 note, §D.5.2.6.1 ✔ research done
- D-014/D-015 → (integrity/report design; HMAC per FIPS 198-1 already in repo brief R1)
- D-016 → (GUI display fix)
- D-017 → 62305-3 Table 8 (rod dia) replaces missing 62561-2 Table 1 ✔ research done
- D-018 → 62305-3 Tables 9/10 ✔ research done
