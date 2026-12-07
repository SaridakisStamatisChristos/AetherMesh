# AetherMesh — Master Implementation Handoff v1.0

**Wave IV / 01 of 06 · Engineering & Research Infrastructure · 2026-12-07**

**Target (proposed):** https://github.com/SaridakisStamatisChristos/AetherMesh  
**Successor:** AetherData.  
**Authority:** development specification only. No repository initialization, code changes, qualification runs or release performed in preparing this document. Inspect the actual target before execution.  
**Release scope:** A–F, 30 mandatory subcampaigns. **Advanced scope:** G–L, 30 subcampaigns, preserved and executed only after explicit approval. All 60 are initially OPEN.

## 1. Product and ownership

Build an independent, local-first CPU-capable mesh laboratory for creating, inspecting, editing, refining, validating and exchanging computational meshes. It is the mesh preparation and quality-control layer of the Aether ecosystem, not a CAD modeller, PDE solver or finite-element analysis package. Engineers should be able to prepare meshes without installing other Aether applications. Future AetherPhysics, AetherFluid, AetherThermo, AetherElectromagnetics and AetherMaterials consumers may read neutral artifacts; none is a runtime dependency or release prerequisite. AetherGeometry remains responsible for general computational geometry algorithms; AetherMesh owns discretization, element connectivity, boundary labels, mesh quality, transfer maps and refinement lineage. Reuse qualified mature libraries rather than cloning AetherGeometry or building general CAD kernels.

### User workflow
1. Select a parametric 1D/2D/3D domain, import an explicitly supported mesh, or enter a bounded planar polygon with holes.
2. Select cell type, resolution, algorithm, units and boundary groups; inspect warnings and estimated resource use.
3. Generate, validate and view geometry, connectivity, boundaries, cross-section and quality distributions.
4. Refine or apply explicit safe repair; preview the topology and group changes, then commit a new immutable revision. Failed edits leave the original intact.
5. Export a solver-neutral mesh plus group/field metadata, compare quality and reproduce the operation history offline.

### A–F mandatory envelope
- Straight segments, linear triangles/quadrilaterals, linear tetrahedra/hexahedra, triangular surfaces embedded in 3D. Admit multiple cell blocks only with explicitly compatible topology semantics; core editing/refinement may be restricted to named homogeneous families. Preserve unsupported inputs only as raw evidence, never present them as validated meshes.
- Structured line, rectangle and box grids, deterministic split to triangles and tetrahedra, planar constrained polygon triangulation with holes, convex point-set Delaunay (2D/3D), and bounded extruded triangular-prism domains split conformingly into tetrahedra. General curved CAD and arbitrary nonconvex tetrahedral meshing are advanced or optional, not silently approximated by convex hull meshing.
- Boundary/region sets, adjacency, incidence, manifold/orientation checks, duplicate/degenerate/invalid elements, disconnected components, length/area/volume, triangle/tetra shape quality, declared quad/hex Jacobian diagnostics, conforming triangle uniform/marked refinement and tetra uniform refinement, bounded smoothing and explicit reversible repair.
- Canonical neutral project/mesh format and supported subset of VTU, Gmsh MSH 2.2/4.1 and STL surface exchange. Explicit loss reports and sidecars; unsupported high-order/mixed formats fail safely. Local browser workbench, Python SDK and CLI. CPU-generated figures and browser software-rendering fallback; no mandatory WebGL/GPU, Blender, CAD installation, cloud, sign-in or network service.

## 2. Technology decisions and licensing

Use Python 3.11/3.12 initially, native x86-64 Windows and Ubuntu, NumPy, SciPy (sparse operations, convex Delaunay and spatial indexing), Shapely 2.1+ with GEOS >=3.10 for constrained planar polygon triangulation, meshio for supported exchange, Pydantic or equivalent strict contracts, and Matplotlib for scientific reports. Qualify actual dependency versions and native wheels; do not assume latest is compatible. A minimal local browser stack may use bundled JavaScript Canvas/SVG with optional vendored WebGL library, and a loopback HTTP backend. Native wheel + venv is the initial install contract; a standalone installer can be added later. Browser assets are local, licensed and versioned. No remote CDN.

Shapely's constrained triangulation preserves polygon edges; do not substitute unconstrained SciPy Delaunay followed only by centroid filtering. SciPy point-cloud Delaunay is convex-domain triangulation; detect omitted/duplicate/coplanar points, prohibit silent Qhull joggling, and record options/seed if explicitly enabled. Validate coverage and connectivity independently of any library's success return. Meshio is MIT-licensed but each supported format requires field/group round-trip qualification. Treat GEOS and all transitive binary redistribution rights separately from Python package metadata.

Optional later general meshing engines include Gmsh, which is GPL v2 or later with a linking exception; do not assume its exception permits arbitrary closed-source or MIT-only combined redistribution. Triangle has separate licensing conditions and TetGen has AGPL/commercial licensing choices; do not automatically bundle them through wrappers. Prefer a separately installed, explicit adapter only after rights and dependency review. Source MIT is recommended if compatible; never include restricted binaries or change the project's license to mask rights conflicts. Record license texts, notices, SBOM, and redistributability decision. F5 core shall pass with optional engines absent.

Official references checked during specification preparation (not executable qualification):
- Shapely constrained triangulation: https://shapely.readthedocs.io/en/2.1.2/reference/shapely.constrained_delaunay_triangles.html
- meshio formats and license: https://github.com/nschloe/meshio
- Gmsh official documentation/license: https://gmsh.info/doc/texinfo/gmsh.html ; https://gmsh.info/
- MeshPy licensing and TetGen: https://documen.tician.de/meshpy/faq.html ; https://tetgen.github.io/
- SciPy Delaunay API to verify during A1: https://docs.scipy.org/doc/scipy/reference/generated/scipy.spatial.Delaunay.html

## 3. Architecture and data contracts

```mermaid
flowchart LR
    G[Domain specification] --> O[Operation registry]
    I[Bounded importer] --> M[Canonical mesh]
    O --> M
    M --> T[Topology and geometry]
    T --> Q[Quality and validation]
    Q --> R[Refinement / repair transaction]
    R --> M
    M --> X[Exchange and reports]
    M --> V[Scientific views]
    O --> P[Immutable project / provenance]
    P --> J[Job lifecycle and replay]
    S[SDK / CLI / loopback UI] --> O
```

Recommended src-layout modules: `contracts`, `domains`, `topology`, `predicates`, `generate`, `quality`, `refine`, `repair`, `fields`, `exchange`, `projects`, `jobs`, `registry`, `visualization`, `exports`, `cli`, `workbench`. Shared engine and schema; UI must not independently generate connectivity. Separate numeric arrays from project manifests; no universal code-expression evaluator. All workbench actions call typed operations. Keep dependency direction contracts -> algorithms -> services -> interfaces; algorithm modules must not import UI.

### 3.1 Canonical representation (v1)
- `Mesh`: schema_version, coordinate dimension (1–3), topological dimension (1–3, <= coordinate dimension), finite float64 points shape N x d, explicit length unit and coordinate frame, cell blocks with type, ordered int64 connectivity, globally stable IDs, optional group memberships and typed point/cell/facet fields. Cell arities line2=2, tri3=3, quad4=4, tet4=4, hex8=8; define canonical node order with diagrams. Triangle surfaces in 3D use area and normal, not a fictitious globally positive signed area. Preserve imported order separately if normalized.
- `FacetKey`: topological dimension and sorted stable vertex IDs for identity; retain oriented local tuples for incidence and normals. Distinguish exterior boundary (incidence 1), interior (2 with opposing orientation), nonmanifold (>2), surface boundary edges, internal interfaces and orphan features. Group names plus stable IDs, dimension, membership; groups may overlap; never infer groups solely from colors or nearest coordinates.
- `Field`: support point, cell or boundary-facet association, shape/components, dtype, units, validity mask, interpolation policy, semantics (intensive, extensive, categorical or unknown). No implicit nodal/cell conversion. Do not copy extensive cell quantities unchanged to every child. Unsupported field transfer must fail or explicitly record loss before commit.
- `DomainSpec`: line/rectangle/box/polygon holes/extrusion/convex point cloud; geometry, units, labels, generation seed, bounded resolution/options. Domain constraints must be checked before generation; invalid/ self-crossing holes, touching rings and degenerate points fail without repair by default.
- `OperationPlan`: model/operation ID + version, input hash(es), parameters, budgets, backend/version, tolerance policy, optional seed, expected revision, cancellation policy; no arbitrary script execution. `OperationResult`: status, new mesh artifact if accepted, diagnostics, metrics, ancestry maps, warnings, timings, dependency versions, output hash and reproducibility signature. Distinguish invalid_input, unsupported, resource_limit, numerical_failure, topology_failure, cancelled, interrupted, conflict, quality_rejected, ok. A failed result cannot mutate HEAD or export itself as validated.
- `Project`: immutable content-addressed mesh and operation artifacts, versioned manifest, raw import SHA-256, branch/revision parents, expected-head save; atomic publication and schema migration. Use canonical little-endian arrays and documented float normalization (normalize signed zero, reject nonfinite geometry). Hash semantic data and group/field metadata; keep wall-clock timing, absolute paths and host labels outside semantic hash. Canonical encoding must reject object arrays/pickle; bound sizes before allocation. JSON headers + bounded numeric files or equivalent, with hashes and atomic manifest.

### 3.2 Numerical and geometric contracts

Use local coordinate differences and scaling to reduce overflow/cancellation. For simplex orientation use filtered determinant sign with justified error bound; use exact rational/dyadic fallback on uncertain float inputs (or qualified robust predicate library). Do not use a fixed epsilon to decide topology. Reject nonfinite or unrepresentable physical measures, even if a sign is mathematically available. Separate exact-sign topology, configurable physical degeneracy threshold, comparison tolerance and repair distance. Default metric comparison: relative 1e-10 plus documented scale-aware absolute error for well-conditioned analytic fixtures. Record exact policies in evidence; adjust only with justification. Test translations and scale changes within representability; never promise invariance after destructive floating-point input rounding.

- Triangle signed area (planar): det(b-a,c-a)/2; surface area: norm(cross(b-a,c-a))/2. Tetra signed volume: det(b-a,c-a,d-a)/6. Sum positive measures after orientation audit, never sum absolute volumes to conceal inversion.
- Triangle normalized mean-ratio quality `4*sqrt(3)*A / sum(edge_length^2)`; tetra normalized mean-ratio `12*(3*V)^(2/3) / sum(edge_length^2)` for positive V. Equilateral/regular tetra = 1, degenerate = 0 (reported invalid if topology/measure requires). Clamp only tiny roundoff overshoot with recorded policy. Also provide min/max angles and edge aspect ratio (longest/shortest, not the mean-ratio). Distinguish metric definitions by cell type.
- Quad and hex bilinear/trilinear mapping on reference coordinates: calculate signed Jacobian at documented corners and quadrature/sample points, report scaled determinant and sampled minimum. Sampling alone is NOT proof of everywhere positive Jacobian in a general warped hex. For non-affine elements mark interior validity uncertified unless a sufficient certificate is implemented. Restrict generation/refinement acceptance to supported certified shapes; export uncertified imports only with explicit status and no solver-ready claim.
- Canonical edges/faces and incidences, connected components and Euler characteristic `V-E+F` (surface) or `V-E+F-C` (3D cell complex). Euler equality is a check, not a proof of valid embedding or watertightness. Check overlapping planar elements by independent spatial candidate index and intersection predicates; 3D arbitrary intersection certification is not in A–F. For generated structured tetrahedra, prove template partition and verify matching shared faces, domain coverage and total volume. Imported tetrahedral meshes report scope of intersection validation explicitly. Never claim arbitrary imported mesh globally intersection-free from local tests alone.
- Refinement invariants: conforming shared facets, no hanging nodes within supported core, positive child orientation, exact combinatorial parent/child relation, total measure conservation within recorded tolerance, group inheritance, provenance. Marked triangle refinement uses deterministic edge split closure (e.g. red-green or equivalent fully specified templates), and global uniform fallback only when explicitly selected; no silent change of operation. Tetra uniform refinement chooses consistent edge-midpoint IDs and deterministic internal octahedron diagonal; validate face triangulations across neighboring parents.
- Smoothing uses constrained boundary/feature coordinates, explicit maximum displacement and backtracking. Accept only if all required validity tests pass and declared quality objective is nondecreasing (global minimum or declared local objective). No guarantee of global optimum. Repair preview lists edits, collapsed cells, group changes and field conflicts. Welding disabled by default; explicit distance, deterministic clustering semantics, conflicts and no transitive-chain ambiguity. No arbitrary nonmanifold hole filling in core.

### 3.3 Resource and execution contract
Initial conservative guardrails (adjust with measured evidence, not silently): 500k points, 1M cells, 128 MiB raw import, 256 MiB decompressed logical artifact, 4 workers max (default one heavy worker), bounded queue, max 20 operation history snapshots in UI, 100k rendered primitives with explicit display decimation. Preflight estimate edges/faces, peak working set and output growth before allocation. Over-budget requests rejected with diagnostics; no partial mesh pretending to be final. Prefer vectorized and sparse/CSR operations, chunked topology extraction where required; avoid dense NxN adjacency or all-pairs distances. Provide cancellation at safe checkpoints; isolate optional noninterruptible external libraries in bounded subprocesses if needed, and report uninterruptible core calls honestly. Windows spawn semantics; no POSIX-only lock or fork assumptions. Local service on loopback with host/origin/CSRF checks and strict CSP, no external scripts, bounded request body, no arbitrary path writes. Import ZIP/XML/mesh through strict allowlist, no external references/entities, zip traversal, symlink or decompression bombs, no unsafe pickle. Tests use synthetic licensed data; user files never uploaded.

## 4. Public API and CLI

Names may vary with ADR, but provide equivalent complete functions with typed I/O:

```python
from aethermesh import DomainSpec, generate, validate, refine, read_mesh, write_mesh
mesh = generate(DomainSpec.rectangle(width=2, height=1, nx=12, ny=6, cell_type='tri3', unit='m'))
report = validate(mesh)
assert report.status == 'ok'
refined = refine(mesh, strategy='uniform', levels=1)
write_mesh(refined.mesh, 'rectangle.vtu', loss_policy='reject')
```

```shell
aethermesh doctor --json
aethermesh capabilities
aethermesh generate examples/rectangle.json --output rectangle.mesh
aethermesh validate rectangle.mesh --json
aethermesh quality rectangle.mesh --output quality.json
aethermesh refine rectangle.mesh --strategy uniform --levels 1 --output fine.mesh
aethermesh convert fine.mesh fine.vtu --loss-policy reject
aethermesh compare rectangle.mesh fine.mesh --output comparison.json
aethermesh bundle project.json research.zip
aethermesh replay research.zip
aethermesh serve --host 127.0.0.1
```

Stable exit codes: 0 success, 2 invalid arguments/input, 3 unsupported capability, 4 rejected scientific result, 5 resource/cancellation, 6 I/O/conflict (or documented equivalent); JSON diagnostics and nonzero on rejected outputs. Install instructions for PowerShell and Ubuntu shells; offline wheelhouse workflow; browser opens manually without external dependency. Capability reporting enumerates supported types/operations, optional missing engines and exact versions.

## 5. Campaigns A–F — Initial functional release

Every package requires real implementation, documented semantics, tests and a record of command, tested source SHA, environment, outcomes, artifact hashes and limitations. All criteria below are minimum; global contracts also apply. Dependency order A1–F5, with explicit prerequisites. Do not substitute screenshots, tests or descriptions for missing functionality.

### A — Foundation and mesh contracts

#### A1 · Installable foundation
**Depends:** none. Build src package, registry, typed diagnostic operation, capability probes, native dependency constraints, local/offline install guide. Establish AGENTS.md/CLAUDE.md and package evidence schema. **Acceptance:** fresh Python 3.11 wheel build and install; doctor reports GEOS version and actual backend availability; no other Aether import; native full matrix reserved for F5; no-index installation after wheel acquisition; explicit unsupported optional engines. Record direct and resolved dependency versions.

#### A2 · Mesh representation and strict schema
**Depends:** A1. Implement all six admitted cell families, typed fields/groups, explicit orientation order, units, IDs, numeric shape/finite and index bounds, group dimension rules, versioned serialization, content hash. **Acceptance:** encode/decode every family with fields and overlapping groups; duplicate IDs, bool-as-index, negative/out-of-range index, NaN, mismatched field length, invalid dimension, unknown cell type, malformed schema and duplicate JSON keys rejected. Reordering cannot silently change identity; distinguish semantic normalization from byte identity. Exact geometry measures are not yet A2 claims.

#### A3 · Immutable projects and import staging
**Depends:** A2. Bounded raw import, content addressing, atomic writes, revision parent, optimistic save, explicit migration/rejection, lossless field masks, lineage and artifact validation. **Acceptance:** corrupt payload hash, zip traversal, stale writer, truncated write, unknown future schema, oversized logical arrays and path escapes fail; interrupted publication preserves prior HEAD. Same input yields same semantic hash; different group/unit changes hash. Windows and POSIX-safe persistence design.

#### A4 · Geometry and topology kernels
**Depends:** A2. Implement robust orientation, length/area/volume, edge/facet incidence with oriented faces, boundary/interface extraction, adjacency, components and Euler statistics; distinguish nonmanifold and degeneracy. **Acceptance:** exact rational comparison on near-collinear/near-coplanar binary64 fixtures; reversed simplex detected; two adjacent tetra share one interior face; nonmanifold triple edge and disconnected islands classified; planar mesh disk Euler 1, closed tetra shell 2, annulus 0; scale/translation representability tests. No all-pairs adjacency.

#### A5 · Shared execution SDK and CLI
**Depends:** A1–A4. Implement operation registry, validated plan/result contracts, diagnostic/topology operations, SDK, CLI, safe failures, semantic replay and resource preflight. **Acceptance:** SDK/CLI same-input result parity, stable failure codes, deterministic result hash, preserved failed artifact, no writes on invalid execution; offline diagnostics. Demonstrate two simultaneous revision saves with one conflict, not a silent overwrite.

### B — Mesh generation

#### B1 · Structured line and planar grids
**Depends:** A5. Generate line2, quad4 and triangulated rectangle grids from units/extents and resolution; deterministic diagonals and boundary tags. **Acceptance:** 2x1 rectangle with nx=2, ny=1 gives 6 nodes, 2 quads or 4 triangles, total area 2; 6 exterior edges for quads/triangles; named left/right/top/bottom tags exact. Reversed extent, zero cells, nonfinite bounds and oversized counts rejected. Nonzero origin and nonuniform spacing fixture.

#### B2 · Constrained planar polygon meshing
**Depends:** A4,B1. Shapely constrained triangulation, canonical vertex mapping, holes, group edges, optional globally conforming refinement for target max edge via bounded uniform levels; no centroid-filter shortcut. **Acceptance:** square 4x4 with centered 2x2 hole has area 12 and hole boundary length 8, Euler 0, no triangles in hole, pairwise interior overlap absent, all boundary segments represented by mesh edges/chains. Concave L-domain area and boundary check; reject invalid/self-intersecting or touching rings. Report constraint failure or resource exhaustion explicitly; do not promise minimum angle guarantee.

#### B3 · Structured volume grids and tetra templates
**Depends:** B1,A4. Generate hex8 boxes and consistent tetra splitting (e.g. six Kuhn/Freudenthal tetra per cuboid with globally compatible diagonal convention). Tag all six exterior groups. **Acceptance:** unit cube one cell gives 8 vertices, 1 hex volume 1 or 6 tets each volume 1/6; positive orientation, matching facets. 2x2x2 grid no internal cracks, total volume invariant, exterior area 6 for unit cube. Reversed extents, overflow and excessive resolution rejected. No geometric approximation silently admitted.

#### B4 · Convex point sets and extruded solids
**Depends:** B2,B3. Implement bounded 2D/3D convex Delaunay and conforming extrusion of valid triangle mesh into tetrahedra with consistent prism-face diagonals across neighbors; units/groups propagated. **Acceptance:** convex fixture matches independent convex hull measure, all admitted vertices accounted for or explicit failure; coplanar/duplicate input diagnostics. Extrude area-12 annulus height 2 gives volume 24, hole remains void, top/bottom and side group measures match, shared faces conform. Reject zero height and unsupported twist/curved path. No arbitrary nonconvex point-cloud meshing claim.

#### B5 · Generation quality and boundary gate
**Depends:** B1–B4. Unified meshing pipeline with cancellation/preflight, group coverage, domain residual and overlap checks where supported, deterministic ordering, generation diagnostics and comparison. **Acceptance:** analytic domain measures, boundary tags and connectivity verified across each generator; same-plan replay with recorded backend versions; alternative vertex order where contract permits; failed generation preserves project; generator outputs exercise all admitted cell types. Record unsupported domains and absent optional engines.

### C — Mesh diagnostics, refinement and repair

#### C1 · Element and global quality
**Depends:** A4,B5. Implement measures, simplex mean ratios, edge ratio, min/max triangle angles, tetra dihedral angles with explicit convention, sampled scaled Jacobian diagnostics for quad/hex, aggregate stats/histograms by region; highlight invalid elements. **Acceptance:** regular triangle/tetra quality 1, unit orthogonal quad/hex Jacobian normalized 1, sliver/degenerate/inverted cases, metric scale invariance, no NaN in valid reports; independent formula comparison. Warped hex sampling labeled uncertified; no falsely positive validation. Report empty subsets explicitly.

#### C2 · Mesh integrity and group audit
**Depends:** C1,A4. Classify duplicate cells, isolated points, repeated vertex indices, invalid orientation, nonmanifold incidence, boundary mismatch, planar overlap, component topology and group membership. Distinguish local validity, certified generator coverage and unchecked 3D global intersection. **Acceptance:** injected duplicate/inverted/overlap/orphan/nonmanifold fixtures with exact ID diagnostics; planar bowtie rejected; overlapping non-neighbor triangles caught; tetra shell outward orientation consistency and open-edge reporting. Validation cannot silently repair or label uncertified geometry solver-ready.

#### C3 · Conforming triangular refinement
**Depends:** C2,B2. Uniform midpoint and marked-edge refinement with deterministic conformity closure, field transfer maps, boundary group inheritance, parent/child mapping, estimate and cancellation. **Acceptance:** one uniform triangle -> four triangles and six points; neighboring triangles share midpoint IDs; marked single triangle in two-triangle mesh has no hanging edges; affine nodal field exact on midpoints; extensive cell integral conserved and categorical data inherited; total area/group measures preserved. No failed/overbudget edit committed.

#### C4 · Tetrahedral refinement
**Depends:** C2,B3. Uniform tet 1-to-8 template with global midpoint cache, deterministic octahedron diagonal, orientation, ancestry, group and field transfer; no arbitrary adaptive 3D promise. **Acceptance:** single regular tetra yields 8 positive children with correct total volume; neighboring tetra match refined shared faces; each boundary face -> four triangles; affine field and extensive amount preservation; repeat with permuted input order; bounded preflight on multilevel growth. Unsupported mixed-cell refinement refused explicitly.

#### C5 · Safe repair and constrained smoothing
**Depends:** C1–C4. Explicit preview/apply for duplicate removal (with group/field conflict rule), orphan compaction, orientation correction, opt-in welding and quality-checked constrained Laplacian smoothing for supported planar triangle meshes; reversible revisions. **Acceptance:** deterministic remap and group preservation; conflict refusal; boundary and feature vertices fixed unless explicitly permitted; inversion-provoking proposal rejected/backtracked, accepted objective not worsened; no topology change on smoothing; preview hash equals applied plan; invalid edits leave prior mesh intact. Never fill holes, remove groups or weld by default.

### D — Scientific interoperability and field handling

#### D1 · Canonical and VTU I/O
**Depends:** A5,C2. Lossless internal mesh format and VTU via allowlisted meshio path, explicit cell order/field mapping, bounded safe reader and type diagnostics. **Acceptance:** triangle, quad, tetra, hex and surface round-trip topology, coordinates, stable IDs, groups and fields where representable; exact canonical semantic parity; detect unsupported high-order and corrupt lengths; reject external XML references and decompression bombs. Any unavoidable metadata loss requires sidecar or explicit consent.

#### D2 · Gmsh MSH and STL surface exchange
**Depends:** D1,B5. Supported MSH 2.2/4.1 linear-element import/export with physical/entity mapping, and STL surface geometry with explicit unit and vertex identity policy. **Acceptance:** independent hand-authored MSH fixtures preserve physical dimension and group IDs or report exact representability limits; STL closed tetra shell normals/area checked, units absent warning, no hidden welding; volume-to-STL requires explicit surface extraction and loss report. No claim that all meshio formats are supported.

#### D3 · Field transfer and boundary contracts
**Depends:** C3,C4,D1. Typed point/cell/facet fields, linear nodal interpolation, parent-based constant intensive and measure-weighted extensive transfer, categorical inheritance, masks and explicit unsupported modes. Neutral boundary manifest with group IDs, dimensions, measures, element IDs and coordinate frame. **Acceptance:** affine scalar/vector reproduction, integral conservation, missing mask propagation, conflicting weld fields rejected; solver-neutral reader fixture uses only exported format spec, not AetherMesh internals. No nearest-neighbor transfer sold as conservative projection.

#### D4 · Comparison and mesh study
**Depends:** C1,D3. Compare compatible geometry/domain units, cell counts, quality distribution, coverage and boundary measures; inspect refinement families and field error against analytical fixture; explicit index correspondence vs nearest-neighbor matching. **Acceptance:** identical baseline zero delta, incompatible units rejected unless explicit conversion, matched parent maps produce expected refinement ratios; min-quality failures remain visible; mesh convergence studies distinguish geometric/field interpolation errors from PDE solver error. No implied simulation validation.

#### D5 · Neutral exchange and provenance gate
**Depends:** D1–D4. Format capability/loss matrix, explicit unit conversion, raw provenance, sidecar integrity, reference consumer script, complete CLI/API round-trip and research archive inputs. **Acceptance:** independent reader parses neutral artifacts and boundary groups, tampered sidecar fails, unsupported conversion produces no output without consent, roundtrip through MSH/VTU where declared, no other Aether packages installed. Preserve multi-group semantics or reject lossy export.

### E — Editable scientific workstation

#### E1 · Local workbench and editors
**Depends:** B5,C5,D5. Local loopback UI with project gallery, typed domain editor, parameter validation, import/preview, operation forms, revisions and capability diagnostics. Every admitted core operation runnable without code edits. **Acceptance:** native browser generates rectangle, imports mesh, runs validation, selects boundary group, saves/loads and edits; SDK parity using downloaded result hash; invalid parameter accessible errors; no external HTTP requests; bounded upload.

#### E2 · Scientific visualization
**Depends:** E1,C1,C2. Interactive 2D wireframe/fill, 3D orbit/pan/zoom CPU-safe fallback, boundary and region colors, cell/node picking, invalid element overlays, quality histogram, scalar field coloring, slice/cut-plane intersection for supported tetra/hex representation with explicit limitations. **Acceptance:** selected ID matches numeric artifact; legend limits/units exact; no hiding invalid cells; slice unit cube at z=.5 yields area 1 using independent polygon area; view-only decimation flagged, full mesh remains authoritative; accessible keyboard controls and static export; native browser software rendering smoke.

#### E3 · Editing, refinement and study UX
**Depends:** E1,E2,C5,D4. Preview/apply repair, inspect ancestry, refine marked triangles, before/after comparison, quality filters, groups/fields editor and undo through immutable revisions. **Acceptance:** user marks one triangle and sees conforming result; cancel repair preview leaves hash unchanged; undo restores previous exact mesh; incompatible comparison explained; group conflicts visible; no UI-specific algorithm duplication. Display failed quality gates prominently.

#### E4 · Job lifecycle and recovery
**Depends:** E1–E3,A3. Bounded asynchronous local workers, progress, cancel at safe boundaries, revision leases, atomic result commit, recovery after restart, persisted error logs. **Acceptance:** queued cancellation, running cancellation at safe point, worker exception and interrupted/restart scenario; concurrent conflicting edits cannot overwrite; completed artifact survives; UI remains interactive on benchmark-sized job; heavy calls without safe interruption labeled. Limit process count/memory and reject full queue.

#### E5 · Gallery and workstation gate
**Depends:** E1–E4. At least 20 editable examples spanning all admitted generators, cell families, field transfers, quality/repair, exchange and known-invalid diagnostic fixtures. Document expected analytic values and user walkthroughs. **Acceptance:** all gallery fixtures run to expected status, not all forced successful; representative native browser flows including import, refine, quality pick and export/replay; all operation families represented; no bundled unlicensed meshes; screenshots from actual results. Basic usability on 1280x720 and 1920x1080.

### F — Evidence, packaging and qualification

#### F1 · Scientific reports and export
**Depends:** E5,D5. Canonical JSON, typed CSV quality tables, SVG/PNG mesh views/histograms, self-contained HTML reports with metric definitions, boundary legends, warnings, data and hashes; no remote font/CDN. **Acceptance:** regenerate charts from exported numeric data, verify count/measure parity, all admitted mesh types produce report, invalid cases carry diagnostics and cannot masquerade as certified; accessible textual tables, report opens offline; deterministic semantic roundtrip separate from pixel identity.

#### F2 · Research bundles and replay
**Depends:** F1,E4. ZIP with schema, raw/derived artifact hashes, plan, exact library versions, budgets, seed, lineage and validated results; safe import, replay, mismatch explanation and optional animation of refinement trajectory via installed FFmpeg. **Acceptance:** tampered archive/manifest, zip traversal, missing entries, interrupted save and unsupported schema tests; replay same pinned environment with exact topology/group hashes or declared numerical tolerance; no bitwise guarantee across backend versions; optional animation absence tested, real encoding tested only when executable available. Core works without FFmpeg.

#### F3 · Independent mathematical and adversarial qualification
**Depends:** A5,B5,C5,D5,E5,F1,F2. Build independent analytic/oracle/property tests; exact orientation rational checks, simplex measure, coverage/overlap, refinement conformity, group/field conservation, safe parser and browser/SDK parity. **Acceptance:** preserve minimized counterexamples; randomized fixed seeds plus adversarial near-degeneracy, highly scaled and malformed cases; audit every hard criterion and supported type; no wrapper-only tests. Independent reruns on critical fixtures and actual operation outputs, not self-comparison alone. Full native matrix at F5.

#### F4 · Performance, documentation and packaging
**Depends:** F1–F3. Benchmarks: structured 100x100 quad/triangle grid, 20x20x20 tetra box, topology/quality on 100k cells, 10k triangle refine, VTU roundtrip and report export. Compare equivalent semantics, 1 warmup + at least 3 raw repeats, median/range, CPU/runtime/deps and peak RSS plus Python allocation caveat. Proposed target on declared mainstream x86-64 4-core/8GB reference: each standard workload <=10 s median, <=1 GiB peak process RSS, no crash; flag missed targets, diagnose and repair or record explicit user-approved deviation before closure. No fabricated timings or extrapolation from CI to user devices. Create graphical README with actual mesh/quality outputs, architecture diagram and native screenshot, install docs, MIT or rights-compatible license, notices/SBOM, known limits, neutral exchange spec. Build package wheel and wheelhouse instructions.

#### F5 · Exact-revision release closure
**Depends:** F1–F4. Freeze candidate, run full Windows/Ubuntu x Python 3.11/3.12 native matrix, installed-wheel tests outside source tree, no-index install, dependency check, real Chromium interaction, local network guard, independent critical fixture reruns, CLI and bundle replay; publish exact SHA, command vectors, environment, JUnit results, screenshot hashes, wheel SHA-256, artifact inventory, dependency inventory, evidence ledger, release notes and checkpoint. **Acceptance:** all mandatory A1–F5 criteria verified; optional skips explicitly distinguished, missing mandatory features block closure; correct any failures and rerun affected full final gate on exact source; no main merge/tag without explicit user approval. Docs-only descendant distinguished from tested source; if metadata/README changes wheel contents, disclose package artifact distinction. Do not modify G–L scope or other repos.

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

## 7. Reference fixture ledger and evidence strategy

| Fixture | Independent expected result | Relevant gate |
|---|---|---|
| Segment length 2, n=4 | 5 nodes, 4 cells length .5 | B1 |
| Rectangle 2 x 1, nx=2, ny=1 | 6 nodes; 2 quads/4 tris; area 2; 6 exterior edges | B1 |
| Annulus square 4 x 4, hole 2 x 2 | area 12, outer perimeter 16, hole perimeter 8, Euler 0 | B2 |
| Unit cube | volume 1, surface area 6; 6 tets with 1/6 each | B3 |
| Annulus extruded height 2 | volume 24; top/bottom 12 each; side area 48 | B4 |
| Equilateral triangle, side 1 | area sqrt(3)/4, normalized quality 1 | C1 |
| Regular tetra, side 1 | volume sqrt(2)/12, normalized quality 1 | C1 |
| Three triangles sharing one edge | nonmanifold edge incidence 3 | C2 |
| One triangle uniform refinement | 4 children, 6 nodes, area conserved | C3 |
| Single tet uniform refinement | 8 children, 10 nodes, total volume conserved | C4 |
| Affine nodal field f=2x-3y+5z+1 | exact interpolated midpoint values within tolerance | C3,C4,D3 |
| Extensive parent value 8 split into 8 equal tets | each 1, sum 8 | D3 |
| Slice unit cube z=.5 | slice area 1 | E2 |
| Invalid and adversarial imports | specified failure, no committed revision | A3,C2,D5,F3 |

Use independent direct combinatorial calculations and rational arithmetic, geometric coverage/overlap checks, analytical fixtures, independent reader tests and adversarial generators. A reference library's output is not by itself a proof. Property tests: scale/translation, vertex permutation subject to orientation convention, reorder groups preserving semantic identity, shared facet symmetry, nonnegative quality bounds for valid simplices, conservation and field reproduction, roundtrip/canonical digest, cancellation and atomic persistence. Preserve fixed seeds, reduced failing input, numerical conditions, expected-vs-observed and exact tested revision. Avoid random tests that accept all failures or assert only finite output.

## 8. Test, qualification and CI policy

During development use scope-limited tests: A contracts/topology; B generators; C mesh operations; D formats/fields; E service/UI smoke; F evidence. Default Linux scoped CI with package-specific subsets plus basic import; native problems may justify targeted Windows job. Do not run full expensive matrix per commit. Full matrix only F5 and L5 (or necessary repair of failed final candidate). Use minimal permissions and supported action versions. Do not disable tests or weaken scientific tolerances to turn CI green. Separate unit/property tests, browser tests, benchmarks, qualification scripts, fixture data and evidence. Do not install optional engines in core qualification.

Recommended full command sequence (adapt to actual repo and record exact vectors): build wheel; acquire dependencies with pinned constraints; fresh venv install --no-index; pip check; confirm imported wheel path outside checkout; install qualified Chromium beforehand; run pytest full native suite with network guard, browser request interception and explicit mandatory browser flag; CLI doctor and representative generate/validate/refine/convert/replay; rerun independent critical oracles; capture artifacts, license inventory, resolved dependency versions and wheel hashes. Network acquisition is separate from runtime offline qualification. Do not claim OS-level air-gap isolation if only socket guard and browser interception used. No physical-hardware qualification claim from hosted runners.

Evidence states: OPEN -> IMPLEMENTED_UNVERIFIED -> VERIFIED, or BLOCKED / USER_ACCEPTED_DEVIATION. A package only VERIFIED when every mandatory acceptance anchor has observed evidence and dependencies satisfied. Optional absent capability is not positive qualification of its implementation. Every evidence row links requirement ID, implementation path, test/command, exact SHA, environment, expected/observed, artifact hashes, and unresolved limitations. Evidence ledger must be machine-readable or consistently parseable. Maintain `CHECKPOINT.md` with completed/blocked IDs, branch, exact tested SHA, CI run IDs, next dependency-ready work, negative results, risks and commands; update after every coherent increment.

## 9. Required repository documents and release artifacts

- `README.md`: actual scientific mesh graphics, quality plot, native screenshot where available, architecture and workflow diagram, install and quickstart, support/limit matrix, evidence links; no fabricated UI rendering passed off as screenshot.
- `AGENTS.md`, `CLAUDE.md` (template rules below); `docs/MASTER_HANDOFF_V1.md` exact original; `docs/ADVANCED_ROADMAP.md` full G–L, `docs/ARCHITECTURE.md`, `docs/CONTRACTS.md`, `docs/MESH_TYPES.md`, `docs/QUALITY_METRICS.md`, `docs/REFINEMENT.md`, `docs/EXCHANGE.md`, `docs/WORKBENCH.md`, `docs/INSTALL.md`, `docs/KNOWN_LIMITS.md`.
- `docs/REQUIREMENTS.md`, `docs/evidence/`, `docs/QUALIFICATION_REPORT.md`, `docs/RELEASE_NOTES.md`, `CHECKPOINT.md`; raw benchmark records, failure evidence, test commands, artifact hashes and final CI links. Keep G–L intact in repository even if not implemented.
- Source and tests, editable example gallery, constraints/lock policy, `LICENSE`, `THIRD_PARTY_NOTICES.md`, SBOM/inventory, build/replay/qualification scripts and downloadable CI wheel artifacts. No claim of release/tag until authorized.

### AGENTS.md starter (copy/adapt, preserve constraints)

```markdown
# AetherMesh agent instructions
Read docs/MASTER_HANDOFF_V1.md and CHECKPOINT.md before work. A–F then G–L only by explicit authorization. Inspect the actual repository, branch, dependencies and CI; preserve existing verified behavior and all scientific evidence. Core-code-first, independent local CPU operation, native Windows/Ubuntu, one shared scientific engine and SDK/CLI/browser interfaces. No required other Aether repository, GPU, cloud or CAD engine. Prefer qualified mature libraries with reviewed redistribution rights.
Never silently weld, snap, delete, reorient, repair, relabel or interpolate mesh data. Distinguish local validation from global geometric certification; sampled Jacobian is not proof for warped cells. Preserve units, group identity, field semantics, failure states, ancestry and exact input/output hashes. Reject unsupported and overbudget cases. No arbitrary code evaluation or unsafe import. Tests must include independent oracles, malformed and near-degenerate cases. Do not weaken tests to pass CI.
Use scoped CI per increment; full native qualification at F5/L5 only and required repair. Commit verified increments, update requirement ledger and durable checkpoint, preserve history. Never invent results or claim unavailable plugins ran. No main merge, tag, or other-repository changes without explicit approval.
```

### CLAUDE.md starter

```markdown
# AetherMesh coding-agent contract
AGENTS.md is governing together with docs/MASTER_HANDOFF_V1.md and CHECKPOINT.md. Follow declared campaign dependencies and strict scientific contracts. Identify missing functional requirements before adding tests alone. Prefer mature libraries and auditable algorithms; verify mathematical invariants independently. Do not use unqualified external mesh engines to make mandatory core work. Local offline CPU operation and neutral interfaces are hard constraints. Preserve negative results, exact commands and revision evidence. Work autonomously through dependency-ready tasks; stop only at genuine blockers or authorized scope boundary. No merge or tag without user approval. Advanced G–L stay OPEN until requested.
```

## 10. Starting prompt — A–F implementation session

Execute the attached AetherMesh Master Implementation Handoff v1.0 end to end.

Activate Trillion Protocol.

Use @UCS-Pro R7, @Trillion Developer++, @Algorithm Foundry, @Cognitive Expansion Operator v2.0, @OmO Controller, @Aether Synthesis, Adversarial Reviewer, Assurance Kernel and any other relevant available skills. Discover actual capabilities; do not claim unavailable tools ran.

Target repository: https://github.com/SaridakisStamatisChristos/AetherMesh

Inspect the actual repository, current branch, existing code, instructions and CI. If empty, initialize only the authorized target and use a feature branch from main. Preserve valid existing behavior and history. Commit the entire master specification, including G–L, and AGENTS.md/CLAUDE.md.

Implement Campaigns A–F in full, all 30 subcampaigns A1–F5 in dependency order. Follow our core-code-first philosophy. Reuse mature numerical and mesh libraries, qualify dependency licenses, and maintain complete independence from all other Aether repositories. No mandatory external CAD or mesh engine, GPU, cloud, account, Blender or network. Deliver a genuinely functional local-first, offline, CPU-capable mesh engineering workstation, native Windows and Ubuntu, Python SDK, CLI, editable projects, and exceptional scientific visualization with a CPU-safe browser path.

Preserve geometric correctness, orientation, conforming topology, physical units, boundary/region labels, explicit repair, field transfer conservation, numerical stability, bounded resources, failure states and reproducibility. Never equate sampled Jacobians with global certification or hide unsupported input. Implement missing functionality, not only tests. Work autonomously, run scoped CI during development, fix genuine failures, commit verified increments and maintain durable checkpoints. Execute full exact-SHA native qualification at F5, independently rerun critical fixtures, publish a 30-package evidence/closure register and a release report. Provide actual scientific graphical README, rights-compatible license, third-party notices, editable examples and preserved G–L roadmap.

Do not merge to main or create a release tag without explicit approval. Do not start G–L. Continue through dependency-ready work; when tool/session limitations genuinely prevent further execution, report the verified checkpoint and next executable package. Do not invent background work, tests or evidence.

## 11. Advanced continuation prompt — G–L only after explicit approval

Activate Trillion Protocol. Recover the exact qualified AetherMesh A–F checkpoint, original master handoff, requirement ledger, native CI evidence and all negative results. Use the same applicable engineering, algorithm, synthesis, adversarial and assurance plugins. Inspect the actual repository and branch from the verified main/candidate as authorized. Execute G1–L5 in declared dependency order, preserving A–F compatibility, neutral independence and scientific/rights contracts. Implement real advanced functionality and independent verification; qualify external meshing/CAD engines only where installed and legally distributable as designed. Keep scoped CI during development, full 60-package native qualification at L5, exact SHA and artifact evidence, performance and migration reports. No cross-repo modification, tag or merge without approval. Report real blockers; do not mark unsupported capabilities as verified.

## 12. Specification limitations and design decisions

The six-project Wave IV plan was previously defined; this detailed AetherMesh ordering, scope, APIs, thresholds and architecture are newly proposed design decisions. External documentation supports library roles and licensing cautions, not the existence or performance of this implementation. No repository state was inspected and no code or CI was run. Core nonconvex arbitrary 3D meshing, general CAD, high-order certification, large-scale parallelism, standalone installers and external adapters intentionally belong to advanced scope. The native F5 contract is clean Python wheel + local browser, not a bundled OS installer. Performance targets are proposed gates, not measured results; revise only with justified evidence and explicit approval for deviations. All package IDs remain OPEN until verified in the implementation session.
