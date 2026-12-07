# A–F qualification disposition — 2026-12-07

**30/30 gates verified under the explicitly approved hosted reference profile.** The owner accepted the F4 performance-reference deviation on 2026-12-07; F5 dependency closure is now satisfied. No known failing mandatory software test in the final observed runs. Publication of v0.1.0 is additionally gated by a full native matrix on the exact versioned source.

## Exact revisions

- Native candidate `b748d15329fdc599c7316002c99648b1ca72eae5`, [run 47869190485](https://github.com/SaridakisStamatisChristos/AetherMesh/actions/runs/47869190485): Windows/Ubuntu × Python 3.11/3.12 all green, 95 tests and 28 independent critical reruns in each environment; no skips.
- Supplemental test-only descendant `946af9ac3fa8858a8c7cd8cc2d42374b0ab011cc`, [run 47869539138](https://github.com/SaridakisStamatisChristos/AetherMesh/actions/runs/47869539138): 100 passed, one deliberate browser skip; six extra counterexamples passed on Linux. No runtime or packaging changes since the native candidate.
- Evidence-only descendant publishes this record; not itself the exact native-tested revision.

## Gate dispositions

| Gate | State | Evidence |
|---|---|---|
| A1 | VERIFIED | test_dependency_probe; native no-index wheel install, pip check, doctor, dependency inventories |
| A2 | VERIFIED | test_roundtrip (six families); test_index_rejection; test_bad_schema; test_a2_reorder_identity_and_rejections |
| A3 | VERIFIED | test_conflict_and_integrity; test_path_escape; test_atomic_head_and_conflict; test_a3_limits_and_metadata; supplemental test_a3_actual_atomic_replace_failure |
| A4 | VERIFIED | test_exact_sign; test_neighbour_tets; test_nonmanifold_and_surface; test_independent_predicates; test_a4_translation_and_islands; test_annulus_independent_coverage |
| A5 | VERIFIED | test_cli_parity; test_cli_scientific_workflow; test_plan_preflight_before_allocation; test_refine_plan_preflight; test_estimated_memory_and_minimum_byte_preflight; test_a5_failed_import_raw_preserved; test_a5_nonsemantic_execution_provenance; test_plan_nested_immutability_and_export_copy |
| B1 | VERIFIED | test_rectangle_and_line; test_b1_exact_named_boundaries_and_spacing |
| B2 | VERIFIED | annulus independent coverage, concave domains, invalid rings, bounded target edge tests |
| B3 | VERIFIED | unit cube and 2x2x2 grid volume, shared faces, boundary groups and bounds tests |
| B4 | VERIFIED | convex permutation and extrusion volume/void/group checks; test_unsupported_extrusion_and_domain_keys; extrusion replay |
| B5 | VERIFIED | generator label/measure checks, generation and extrusion replay, failed operation artifact tests |
| C1 | VERIFIED | regular simplex, orthogonal Jacobian, warped hex, sliver, scale and empty-region tests |
| C2 | VERIFIED | exact invalid IDs, planar overlap, nonmanifold, shell outward orientation and open boundary tests |
| C3 | VERIFIED | marked and uniform conformity, affine fields, masks, category and group/facet conservation tests |
| C4 | VERIFIED | tetra conservation, permuted stable midpoint geometry, positive children, multilevel resource bounds |
| C5 | VERIFIED | repair, boundary constraints, weld field conflict, immutable revision tests; supplemental weld group conflict and inversion backtrack |
| D1 | VERIFIED | VTU native precision 100x100, surface and canonical round trips, XML/sidecar checks; supplemental high-order rejection |
| D2 | VERIFIED | independent MSH fixtures, sparse IDs, closed STL shell geometry and explicit extraction/loss |
| D3 | VERIFIED | affine/mask/categorical/facet conservation and independent neutral consumer |
| D4 | VERIFIED | parent ratios, affine interpolation error, incompatible units and invalid-quality visibility |
| D5 | VERIFIED | native format round trips, tamper rejection, independent neutral consumer, CLI and raw provenance; supplemental multi-group exchange |
| E1 | VERIFIED | native browser generate/import/validate/edit/save/load, exact SDK hash, invalid input and local network guards |
| E2 | VERIFIED | native 64-bit browser cell picking and legend; independent slice area, invalid overlay retention, view decimation |
| E3 | VERIFIED | native marked refinement, declined repair, undo, incompatible comparison, group conflict and metadata editing |
| E4 | VERIFIED | queued/running cancel, restart recovery, exclusive ownership, atomic save conflicts, native background job responsiveness and resource preflight |
| E5 | VERIFIED | gallery expected-status checks, native import/refine/pick/export replay, walkthroughs and 1280/1920 screenshots |
| F1 | VERIFIED | all admitted report types, numeric regeneration and invalid diagnostics; supplemental offline references |
| F2 | VERIFIED | tamper/traversal, interrupted publication, raw/derived integrity, exact replay, execution provenance and optional FFmpeg checks |
| F3 | VERIFIED | rational orientation and analytical fixtures, independent coverage/transfer/conformity, native browser and SDK parity; 28 critical reruns per platform and six supplemental counterexamples |
| F4 | VERIFIED | all seven workloads pass 4-logical-CPU/8-GiB address-space constrained hosted profile, real graphics, native wheels; physical mainstream reference machine unavailable; owner explicitly accepted constrained hosted profile |
| F5 | VERIFIED | four native environments green; 95 mandatory tests + 28 independent reruns each; supplemental Linux wheel suite 100 passed, one intentional browser skip; F4 deviation approved; versioned release must pass exact-revision native CI |

## Performance boundary

The seven standard benchmarks passed with one warmup, three repeats, CPU affinity of four logical CPUs and an 8 GiB per-process virtual address-space limit on a hosted x86-64 runner. This is not a physical 4-core/8GB reference device. All medians below 10 seconds, all peak process RSS below 1 GiB. See [raw benchmark](evidence/benchmark-b748d153.json) and [exact run/artifact record](evidence/qualification-b748d153.json). The resource preflight uses estimates, not a hard RSS guarantee. No extrapolation to user devices. MIT selected in accordance with the handoff; dependency notices and inventories included. Local HTTP/socket and browser guard evidence is not an OS-enforced air gap. All other declared unsupported features remain unsupported.

## Release decision

The owner explicitly approved the hosted reference profile and requested a release tag and publication. See [approval](evidence/reference-profile-approval.json). F4 and F5 are verified under that decision. Publish v0.1.0 only after its exact-source native release workflow passes; the release assets record the new run and SHA. Retain feature/a-f-core without merging main; G–L remain OPEN. Earlier negative results retained in Git history, CI links, and requirement evidence.
