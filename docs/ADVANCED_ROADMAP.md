## 6. Campaigns G–L — Advanced development (all OPEN)

These are individually scoped packages, not vague future promises. Their implementation/qualification inherits all earlier contracts; no new advanced capability is admitted without independent oracle, test and evidence. A–F must not depend on these packages.

### G — Advanced generators and CAD interfaces

#### G1 · Qualified external mesher adapter
**Depends:** F5. Capability-probe a separately installed mature backend such as Gmsh, constrained subprocess/API lifecycle, isolated temp workspace, documented license and platform support, timeout/cancel and structured diagnostics. **Acceptance:** optional absent path, real installed backend mesh on both OS when qualified, invalid CAD/failed generation handling, no external network, no incompatible redistribution. Backend versions and provenance hashed.

#### G2 · Parametric CAD and tagged boundaries
**Depends:** G1. Bounded primitives/boolean operations through qualified CAD engine, explicit BREP/STEP admitted subset, stable topology remapping/ambiguity reporting. **Acceptance:** box-minus-cylinder analytical volume within declared CAD/mesh approximation error, boundary group survival or explicit ambiguity; nonmanifold/failed booleans rejected. No arbitrary CAD script evaluation.

#### G3 · Nonconvex tetrahedral domains
**Depends:** G1,G2. Mesh watertight bounded 3D solids with holes and cavities, region tags, size field; validate conformity, boundary approximation and positive elements. **Acceptance:** analytic cavity fixture, independent surface/volume checks and sampling with uncertainty, no elements in void, unsupported self-intersecting input diagnosed; quality targets reported, not guaranteed blindly.

#### G4 · Boundary-layer and anisotropic generation
**Depends:** G3. Controlled near-wall layers, growth ratio and anisotropic metric where backend supports it; collision/termination diagnostics. **Acceptance:** flat-channel thickness and geometric layer growth match plan; impossible layer collision produces explicit failure, group normals and signed Jacobians checked; no hidden layer collapse.

#### G5 · Generator qualification gate
**Depends:** G1–G4. Compare actual alternative backend quality/coverage on fixed fixtures with same domain, sizing constraints and units. **Acceptance:** reproducible benchmark records and failure cases, rights-reviewed artifacts, optional paths and native tests; no unsupported superiority claims; identify backend limits.

### H — Adaptivity and geometric processing

#### H1 · Local tetrahedral adaptivity
**Depends:** F5,C4. Conforming bounded local tetra refinement with closure, lineage and field conservation; select known scheme rather than arbitrary splitting. **Acceptance:** marked region expands by declared closure, exact interface compatibility, volume/fields conserved and no hanging faces; adversarial edge configurations and termination bounds.

#### H2 · Coarsening and hierarchy
**Depends:** H1,C3. Reverse only certified parent-child refinement groups, preserve conforming closure and boundary features, restrict field aggregation by semantics. **Acceptance:** refine/coarsen exact topology restore where admissible; reject incomplete sibling/neighbor groups and conflicting categorical data; total extensive field conserved.

#### H3 · Error-driven adaptation
**Depends:** H1,D4. External scalar error indicators and metric fields, deterministic marking strategies with target budget, convergence bookkeeping. **Acceptance:** manufactured peaked field yields higher resolution where error indicator largest, exact marking threshold, budgets enforced, no claim of PDE a posteriori estimator validity without solver-specific proof.

#### H4 · Feature-aware smoothing and remeshing
**Depends:** H1,G3. Surface/volume constrained optimization, explicit feature locks, displacement and approximation bounds, quality objective and rollback. **Acceptance:** sharp feature fixture preserved; accepted mesh valid under declared checks, quality objective monotone by accepted step, adversarial invalid candidate rejected; report local not global optimum.

#### H5 · Adaptive qualification gate
**Depends:** H1–H4. Multi-cycle hierarchy, error/quality comparison, group/field lineage and resource stress. **Acceptance:** fixed seed and plan reproducibility, conservation at every step, recovery after interrupt, minimized pathological closure fixtures; measure growth and convergence honestly.

### I — Higher-order and mixed-element methods

#### I1 · Quadratic simplex representation
**Depends:** F5,A2. tri6/tet10 canonical node order, edge/face association and shape functions, separate geometry approximation and field order. **Acceptance:** partition of unity, nodal Kronecker property, affine reproduction, independent reference shape function checks; unsupported nonlinear validity not mislabeled.

#### I2 · High-order Jacobian certification
**Depends:** I1. Reference mapping derivatives, quadrature and sufficient certified positivity (e.g. bounded polynomial/Bernstein subdivision where justified), explicit uncertain status. **Acceptance:** analytic affine maps, curved valid/invalid known examples, adversarial positive-sample interior inversion witness; no false certification and termination budget.

#### I3 · Mixed and hybrid volume elements
**Depends:** I1,G3. Qualified wedge/pyramid and compatible triangle/quad/tet/hex interfaces, shape metrics, nonmatching interface status. **Acceptance:** canonical node-order roundtrip, facet incidence and analytic volumes, reject incompatible/hanging interfaces or label nonconforming for supported export only.

#### I4 · Higher-order exchange and transfer
**Depends:** I1–I3,D3. Format-specific ordering maps, high-order interpolation and certified cell field transfer where admitted. **Acceptance:** independent reader and quadratic manufactured field; group preservation, explicit downgrade loss, no silent linearization; extensive conservation by qualified quadrature with tolerance.

#### I5 · High-order qualification gate
**Depends:** I1–I4. Independent mappings/derivatives, inversion counterexamples, mixed interface consistency, browser/report representation accuracy. **Acceptance:** every newly admitted type exercised natively, uncertain validity remains uncertain; documented downstream reader limitations and full evidence mapping.

### J — Large meshes and scalable computation

#### J1 · Sparse and chunked topology
**Depends:** F5,A4. Chunked incidence extraction, compact CSR topology, streaming metrics, memory-budget planner and equivalence modes. **Acceptance:** exact semantic parity with core on small fixtures, bounded RSS on 1M-element benchmark, repeated face/nonmanifold classification across chunk boundaries, no O(N²) allocation.

#### J2 · Spatial indexing and large-mesh queries
**Depends:** J1,C2. Qualified BVH/AABB or equivalent for nearest point, candidate intersections, point location and slice queries with explicit robust fallback. **Acceptance:** brute-force small-case oracle, boundary/tie behavior, worst-case clustered input and output-sensitive complexity recorded; never discard candidates falsely due to overflow.

#### J3 · Partition and interface metadata
**Depends:** J1. Deterministic graph partition baseline, balanced cell counts, cut/ghost boundary metadata; optional mature partitioner after license audit. **Acceptance:** all cells assigned once, graph edge cuts independent count, ghost ownership and interface tags exact; disconnected graph and reproducibility tests. Not an MPI solver.

#### J4 · Parallel local execution and out-of-core I/O
**Depends:** J1–J3,E4. Bounded CPU parallel workers, deterministic reductions, disk-backed chunks and safe checkpoints. **Acceptance:** identical semantics across worker counts, Windows spawn qualification, cancellation/restart and disk-full simulation; cap resource use; publish speedup only after equivalent workload parity and raw repeats.

#### J5 · Scale qualification gate
**Depends:** J1–J4. Benchmark 1M-cell and larger admitted workloads with explicit reference hardware, memory, I/O and render preview. **Acceptance:** resource envelopes documented, output hash parity, no silent decimation of scientific data; regressions and unsupported limits published, no universal performance claim.

### K — Ecosystem-neutral research interfaces

#### K1 · Neutral mesh specification v2
**Depends:** F5,D5,I5. Versioned format with type declarations, topology/units/groups/fields, lineage and capabilities, forward/backward compatibility. **Acceptance:** standalone reference readers in Python and an additional language or independently written parser; corruption/migration/unknown field tests; no required Aether packages.

#### K2 · Solver-oriented profiles
**Depends:** K1. Neutral FEM/FVM/surface analysis profiles with explicit boundary and region assignments, orientation and quality requirements; no solver implementation. **Acceptance:** reference fixture import by mature independent reader for each admitted profile, measure and group parity, reject incompatible cell type/order. Optional external consumer isolated; cannot block core install.

#### K3 · Mesh study and uncertainty planning
**Depends:** K1,H5,D4. Reproducible sweep plans over resolution, sizing, method and quality with declared evaluation and failure policy; manufactured interpolation experiments. **Acceptance:** exact plan coverage, no dropped failed cells, expected convergence order on smooth analytic field where theory applies, distinguish discretization/geometry errors from solver convergence.

#### K4 · Research and workflow interoperability
**Depends:** K1–K3. Neutral typed operation manifests, CLI/SDK batch interface and content-addressed artifacts usable by AetherData/Experiment/Notebook/Workflow without importing them. **Acceptance:** independent mock consumer with schema validation, no live backend/account required; compatible artifact roundtrip and explicit unavailable optional consumer handling.

#### K5 · Interoperability qualification gate
**Depends:** K1–K4. Independent reader/writer parity, schema migration, evidence bundle and cross-tool provenance. **Acceptance:** exact lineage, unit/group/field consistency, incompatible profile rejects, no cross-repo modifications without approval. External interoperability claims name tested versions and capability limits.

### L — Advanced workstation and release

#### L1 · Advanced visualization and inspection
**Depends:** G5,H5,I5,J5,K5. LOD, clipping, exploded region views, curved element representation, multimesh comparison and reproducible view state. **Acceptance:** LOD visually labeled, authoritative pick IDs resolve full data, curved element approximation tolerance disclosed, native software fallback and static reports verified.

#### L2 · Editable research pipelines
**Depends:** L1,K4. Local typed operation DAG for generate/validate/refine/export with branch comparisons and batch UI; avoid duplicating AetherWorkflow's cross-domain orchestrator. **Acceptance:** deterministic local DAG order, cycle rejection, failed node propagation, resume with input hashes, no arbitrary scripts in imported DAG.

#### L3 · Plugin extension contracts
**Depends:** L2,G5,K5. Versioned trusted local adapter/metric/format registration, capabilities, schema checks and explicit trust model. **Acceptance:** unknown/incompatible plugin refused, host protects persisted artifacts, untrusted arbitrary code not executed through UI; documented installation and license policy. No sandbox promise for trusted in-process Python plugins.

#### L4 · Native distribution and archival hardening
**Depends:** L1–L3. Rights-reviewed Windows/Ubuntu desktop packaging, offline dependency bundles, repairable install/uninstall, recovery and migration. **Acceptance:** native install/uninstall in clean environments, offline startup, no bundled unlicensed components, long-term archive restore and artifact integrity; signing claims only if performed.

#### L5 · Advanced final qualification
**Depends:** L1–L4. Re-audit all 60 subcampaigns and compatibility with initial contract; exact-SHA full native matrix, performance, rights review, independent interoperability, screenshot/artifact hashes and release report. **Acceptance:** mandatory criteria verified or explicit approved deviation, preserved negative results, no stale CI, no merge/tag without approval. Publish durable checkpoint and next roadmap only after evidence.
