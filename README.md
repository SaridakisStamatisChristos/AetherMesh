# AetherMesh

Independent, local-first mesh engineering laboratory — CPU-only operation, Python SDK, CLI and loopback browser workstation. Version 0.1.0 — initial A–F scope, not a solver-certified product.

## Actual scientific output

![Native Chromium workstation, actual mesh-refinement experiment](docs/images/workbench-1280.png)

| Constrained annulus, area 12 | Conforming tetrahedral box |
|---|---|
| ![Annulus mesh](docs/images/annulus.svg) | ![Tetrahedral mesh](docs/images/tetra.svg) |

![Annulus quality histogram](docs/images/annulus-quality.svg)

These are actual generated artifacts from [native qualification run 47867163935](https://github.com/SaridakisStamatisChristos/AetherMesh/actions/runs/47867163935), source commit `617712f7d3341be25cde012bc2f7eb2873629dbf`. SHA-256 verified against the CI manifest before committing. The screenshot is a real Chromium capture, not a mockup. Scientific results remain authoritative independently of visual presentation.

## Scientific workflow

```mermaid
flowchart LR
 D[Domain or neutral import] --> M[Immutable mesh]
 M --> Q[Topology and quality]
 Q --> R[Refinement or repair preview]
 R --> V[Explicit revision commit]
 V --> E[Reports and replayable research ZIP]
```

| Supported scope | Limits |
|---|---|
| Structured line, rectangle, box; polygon with holes; convex Delaunay; straight extrusion | Homogeneous linear elements only |
| Conforming triangular refinement, uniform tetra refinement, constrained smoothing | Unsupported transfer modes explicitly refused |
| Canonical, VTU, MSH 2.2/4.1, STL | Bounded subsets, explicit loss/sidecar policies |
| Interactive CPU rendering, field/group views, slices, quality reports | No arbitrary global 3D certification |

## Quickstart

See [native and offline installation](docs/INSTALL.md). After installation:

```sh
aethermesh generate examples/rectangle.json --output rectangle.mesh
aethermesh validate rectangle.mesh --json
aethermesh refine rectangle.mesh --strategy uniform --levels 1 --output fine.mesh
aethermesh convert fine.mesh fine.vtu --loss-policy reject
aethermesh serve --host 127.0.0.1
```

[Editable gallery](docs/GALLERY.md) · [Architecture](docs/ARCHITECTURE.md) · [Known limits](docs/KNOWN_LIMITS.md) · [Neutral exchange](docs/EXCHANGE.md) · [Original specification](docs/MASTER_HANDOFF_V1.md) · [Qualification (30/30)](docs/QUALIFICATION.md) · [Historical audit](docs/QUALIFICATION_REPORT.md) · [Checkpoint](CHECKPOINT.md)

[Raw seven-workload benchmark](docs/evidence/benchmark-b748d153.json) · [Graphics provenance](docs/evidence/graphics-617712f7.json). Hosted benchmark medians: all below 10 s and peak process RSS below 1 GiB. Owner-approved hosted reference profile; not a physical-reference-machine claim. MIT; see [third-party notices](THIRD_PARTY_NOTICES.md).
