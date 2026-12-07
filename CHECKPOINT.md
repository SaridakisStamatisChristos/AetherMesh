# AetherMesh checkpoint

Development branch `feature/a-f-core`. Exact master handoff preserved (blob `c2ca0ee68286b4ebd7ce865250ff41e04f655f52`). A1–D5 partial code exercised at `6c4e3a94e33a64d3d1417cb2c3a0f0572a709317`: scoped CI [47849523210](https://github.com/SaridakisStamatisChristos/AetherMesh/actions/runs/47849523210) succeeded, 38 tests passed, installed Python 3.11.18 Ubuntu wheel with no-index dependency install, pip check and doctor passed. Previous run 47849190024: 37 passed / 1 failed, meshio physical block mismatch repaired by bounded native MSH4.1 parsing. Earlier jobless runs are not test evidence. E1–E5 workbench, CPU Canvas, slices, async revision jobs, editable gallery committed at `1f828b8ec63c7efbdd20d85ab1c04be2028eea51`; scoped E test evidence pending. No package is fully VERIFIED yet; all acceptance anchors must be checked. Next F1. G–L remain OPEN; no merge/tag.

- E scoped installed-wheel run [47850523744](https://github.com/SaridakisStamatisChristos/AetherMesh/actions/runs/47850523744): 41 passed, tested 8a309ebffd7739b66d6be9cda226878d9daecb16.
- F1–F3 implementation committed; scoped verification pending. No package acceptance inferred from test count.


## A–F qualification audit (2026-12-07)
- First full native candidate e6468c6a2ec7ec2369a1bb36c1bfd75d3e4a86f4: [run 47861903170](https://github.com/SaridakisStamatisChristos/AetherMesh/actions/runs/47861903170), 0/4. Ubuntu both browser replay failures; Windows both UTF-8 logging harness failures. Preserve negative results.
- Repaired candidate 03be9337c5406313c7c2ea4f641a700a61983e9d: [scoped 47862641900](https://github.com/SaridakisStamatisChristos/AetherMesh/actions/runs/47862641900) 61 passed, 1 optional browser skip; [full native rerun 47862641704](https://github.com/SaridakisStamatisChristos/AetherMesh/actions/runs/47862641704) in progress at snapshot. No claim of closure.
- Strict audit: 1/30 verified, 23 partial, 5 failed, 1 blocked. See docs/QUALIFICATION_REPORT.md and docs/evidence/requirements.json. First dependency-ready repair A5 operation-specific preflight; then B4 strict extrusion parameters; E2 identity and invalid overlays; E5 gallery coverage; F2/F4/F5 evidence. All other partial anchors require targeted qualification. No merge/tag or G–L changes.


## Corrective pass completed — 2026-12-07
- Native frozen package source `b748d15329fdc599c7316002c99648b1ca72eae5`: [47869190485](https://github.com/SaridakisStamatisChristos/AetherMesh/actions/runs/47869190485), 4/4 green, 95 tests + 28 independent reruns each, all seven constrained hosted benchmarks pass.
- Supplemental test-only source `946af9ac3fa8858a8c7cd8cc2d42374b0ab011cc`: [47869539138](https://github.com/SaridakisStamatisChristos/AetherMesh/actions/runs/47869539138), 100 passed, one intentional browser skip.
- All known audited software failures repaired. Strict A1–F3 28 VERIFIED; F4 physical reference evidence outstanding (hosted constrained profile green), F5 BLOCKED solely by that release dependency. No user waiver inferred.
- See [qualification report](docs/QUALIFICATION.md), [ledger](docs/evidence/requirements.json), [exact record](docs/evidence/qualification-b748d153.json), and [raw benchmark](docs/evidence/benchmark-b748d153.json).
- Evidence-only commit after native source and supplemental tests. Main untouched; no tag; G–L OPEN unchanged.

## Owner-approved release disposition — 2026-12-07
- The owner accepted the constrained hosted reference profile and explicitly authorized tag and release. F4/F5 are VERIFIED, giving 30/30 within approved scope. See docs/evidence/reference-profile-approval.json.
- Version 0.1.0 is frozen in the release commit. Publication is conditioned on successful exact-version native qualification and artifact verification in the dedicated release workflow. The release evidence JSON records the tested source SHA and run; no success is claimed before publication.
- Main remains untouched; G–L unchanged.
