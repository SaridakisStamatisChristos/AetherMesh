# Architecture

Independent Python package; no sibling Aether dependencies. All scientific operations route through shared immutable mesh contracts.

```mermaid
flowchart TD
  SDK[Python SDK] --> OP[Typed operation dispatcher]
  CLI[CLI] --> OP
  UI[Loopback CPU Canvas workstation] --> Jobs[Bounded local worker queue]
  Jobs --> OP
  OP --> G[Generators and predicates]
  OP --> V[Topology, validation and quality]
  OP --> R[Refinement, transfer and repair]
  OP --> X[Neutral exchange]
  G --> M[Immutable canonical mesh]
  V --> M
  R --> M
  X --> M
  M --> P[Content-addressed SQLite revision store]
  M --> F[Reports and research bundles]
  P --> UI
```

## Authority and invariants

Only the shared engine creates scientific artifacts. UI decimation and colors never change a mesh. Stable identifiers are signed int64, transmitted as decimal strings in browser views. The worker publishes only successful results under an expected-head lease. Failures retain raw import evidence and diagnostics without changing HEAD. Mesh JSON is canonical UTF-8 with ordered connectivity, normalized signed zero, finite binary64 geometry and explicit metadata. Geometry validation distinguishes local checks and certified generation from unchecked arbitrary 3D intersections.

## Native dependencies

NumPy array kernels; SciPy convex Delaunay and spatial structures; Shapely/GEOS planar predicates and constrained triangulation; meshio bounded VTU read/write with exact ASCII floating-point normalization; Matplotlib noninteractive export. FFmpeg is an optional external executable, never required for core. SQLite and the local HTTP server are Python standard library.
