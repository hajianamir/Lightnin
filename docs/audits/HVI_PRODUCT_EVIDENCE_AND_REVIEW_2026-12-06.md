# HVI product evidence and independent-review disposition — 2026-12-06

## Disposition

**Manufacturer evidence collected for two exact example SKUs. Independent engineering approval remains PENDING / NOT PERFORMED.** No project, selected SKU, installed configuration, as-built route, or independent reviewer was provided. This evidence record is not a product approval, installation approval, IEC conformity certificate, design calculation, or PE sign-off. The products below are reference examples only; the software does not default to either vendor or inherit their ratings.

## Manufacturer sources and transcribed product evidence

Sources were checked on 2026-12-06. The source URLs below are controlled by the respective manufacturers. Manufacturer-published data is evidence of the manufacturer's stated specification; it does not independently prove a particular delivered product, installation, certification status, or site suitability.

| Manufacturer product | Exact identifier | Published source facts transcribed | Official sources |
|---|---|---|---|
| DEHN HVI power Conductor, pre-assembled for installation inside supporting tube | HVI P RIV 90 27 L6M SW; Part No. **819160** | Equivalent separation distance: **≤0.90 m in air / ≤1.80 m solid material**. Maximum conductor lengths stated for the system: **LPS I 11.25 m; LPS II 15.0 m; LPS III/IV 22.50 m**. Product sheet lists Cu core, PE insulation/sheath, 25 mm² core, 27 mm OD, lightning-current capability **H2 / 200 kA**, and DIN IEC/TS 62561-8. The product page describes supplied head/connection components and temperature limits. | [DEHN product page](https://www.dehn-international.com/en-TR/store/f/295602/hvi-power-conductor); [DEHN product data sheet PDF](https://www.dehn-international.com/sites/default/files/media/files/hvi_power_conductor_pre-assembled_installation_inside_the_tube.pdf) |
| OBO isCon conductor Professional black | isCon Pro 75 SW; Item No. **5408008** | Data sheet dated **2026-08-21**: equivalent separation distance **0.75 m in air**, 35 mm², Ø20 mm, H1 / **150 kA** lightning-current test rating; manufacturer says tested to IEC TS 62561-8. OBO mounting-instruction Table 8 gives a **12.50 m** example maximum for one isCon conductor, LPS II, at separation distance ≤0.75 m in air; the same table gives the design relation `L = s·km/(kc·ki)` and warns that actual kc/project geometry affects lengths. Instructions constrain use to the manufacturer's system connection elements and prescribed installation. | [OBO product page](https://www.obo-bettermann.com/en-xi/products/iscon-conductor-professional-black-20-0-75-100-35-5408008.html); [OBO product data sheet PDF](https://www.obo-bettermann.com/datasheet/en-xi/5408008/isCon_Pro_75_SW-5408008-en_GB.pdf); [OBO mounting instructions PDF](https://www.obo-bettermann.com/out/media/02-250_MA_isCon-Blitzschutz_EN.pdf) |

The product data sheet facts were checked against the corresponding OBO mounting instructions and DEHN item sheet where available. The DEHN page notes that product characteristics can change; verify the current delivered SKU, revision, and installation manual with the manufacturer at procurement and before installation.

## How the evidence is reflected in the software

- `HVIConductorSelectionInput` still requires a user to choose a product identifier and enter source-attributed values. Neither product's values are installed as application defaults.
- Added separate **lightning impulse current** fields (`rated_lightning_impulse_current_ka`, `required_lightning_impulse_current_ka`) and a comparison result. This is intentionally distinct from dielectric impulse withstand voltage in kV; the manufacturer values above are current ratings in kA and must not be entered into a kV field.
- A comparison is indeterminate if required or rated current is absent; a rating below the project requirement is a screening failure even if separation and route-length checks pass.
- The reviewed literature does not establish a configuration-independent Boolean for the existing `requires_capacitive_sealing_ground` field. It describes system connection/equipotential-bonding components and configuration-specific installation requirements, not a universal yes/no for all variants and layouts. Leave this input unset until the exact configuration's instructions are assessed; the result remains indeterminate. Do not infer the answer from the product name, rating, or this evidence table.
- Even with values entered and all arithmetic checks passing, the output remains **SCREENING ONLY**, the source text is not authenticated by the application, and the output does not verify current manufacturer instructions, component compatibility, conductor routing, end-seal geometry, equipotential bonding, environmental constraints, or installation workmanship.

`tests/test_hvi_vendor_evidence.py` records the two product-specific source values as reference cases. It checks the arithmetic/rating mapping and verifies that unresolved configuration inputs still produce an indeterminate result. These tests do not test or certify an installed system.

## Independent engineering review and approval

**No independent engineering approval has been obtained.** An Arena coding agent cannot act as a licensed, independent lightning-protection/electrical engineer or provide a legally meaningful engineering seal. No external verifier, professional reviewer, or specialist agent was available in this session; this limitation is not cured by the tests or the manufacturer's product literature.

The approval gate remains open until a qualified reviewer who is independent of the design and installation team has, at minimum:

1. identified the exact product SKU, revision, connection kits, support tube, and manufacturer installation instructions applicable to the installed configuration;
2. checked project LPS class, calculated separation distance and route length using the current applicable standards and actual down-conductor/current sharing configuration;
3. verified the lightning-current duty, sealing-end/field-control arrangement, potential/equipotential-bonding details, touch/step conditions, environmental/Ex classification where applicable, and compatibility of every system component;
4. inspected or otherwise verified as-built routing, clearances, terminations, grounding/bonding and installation records;
5. recorded the review basis, exceptions, reviewer name, relevant license/qualification and jurisdiction, date, and signed disposition.

Until those steps are completed, the engineering approval state for the project is **NOT REVIEWED / NOT APPROVED**. This record deliberately contains no reviewer identity, signature, or approval claim.

### Independent review record (blank; reviewer must complete)

- Project/site and jurisdiction: **Not supplied**
- Selected HVI manufacturer/model/part number and document revision: **Not selected**
- Installed connection/support system and as-built route: **Not supplied**
- Applicable standards/editions and project design basis: **Reviewer to identify**
- Separation-distance calculation and current-sharing basis: **Reviewer to attach/verify**
- Lightning-current rating vs project duty: **Reviewer to verify**
- Sealing-end, potential/equipotential-bonding and grounding details: **Reviewer to inspect/verify**
- Site/environment/Ex classification and compatibility: **Reviewer to verify if applicable**
- Deviations, exclusions, and corrective actions: **Reviewer to record**
- Independent reviewer name, qualifications/license and jurisdiction: **Not supplied**
- Independence from design/installation team declared: **Not supplied**
- Review date, signed disposition and seal if required by jurisdiction: **Not supplied**
- Final state: **PENDING — NOT REVIEWED / NOT APPROVED**
