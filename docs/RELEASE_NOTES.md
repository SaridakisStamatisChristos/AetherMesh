# AetherMesh v0.1.0 — Initial A–F release

Independent local-first mesh engineering laboratory for Windows and Ubuntu, Python 3.11/3.12. CPU-only, offline runtime, Python SDK, CLI and loopback Chromium workstation.

## Capabilities

- Structured line, rectangle and box meshes; constrained polygons with holes; convex Delaunay and straight extrusion.
- Robust simplex predicates, topology and quality diagnostics, conforming triangle/tetra refinement, explicit repair previews, constrained smoothing and conservative field transfer.
- Strict canonical representation, bounded VTU/MSH 2.2/MSH 4.1/STL interoperability, explicit sidecars and loss policy.
- Editable gallery, scientific visualization, revision history, reports, research archives and deterministic semantic replay.

## Qualification

All 30 A1–F5 gates are verified under the owner-approved hosted reference profile. Prior native run [47869190485](https://github.com/SaridakisStamatisChristos/AetherMesh/actions/runs/47869190485) passed 95 tests plus 28 independent reruns in each of four environments; the supplemental scoped run passed 100 tests (one deliberate browser skip). Seven standard benchmarks passed under a four-logical-CPU affinity and 8 GiB virtual-address-space cap. The exact versioned release is published only after the release workflow passes its native installed-wheel matrix and all seven benchmarks. Release assets contain the new exact-source evidence, wheel and checksums.

## Scope and limitations

Physical-machine timing is not claimed. No arbitrary nonconvex volume or global 3D intersection certification, mixed/high-order mesh support, or solver-ready certification. See the [known limits](https://github.com/SaridakisStamatisChristos/AetherMesh/blob/v0.1.0/docs/KNOWN_LIMITS.md), [qualification](https://github.com/SaridakisStamatisChristos/AetherMesh/blob/v0.1.0/docs/QUALIFICATION.md), and [approved reference decision](https://github.com/SaridakisStamatisChristos/AetherMesh/blob/v0.1.0/docs/evidence/reference-profile-approval.json). G–L remain open. MIT license; dependency wheels are acquired separately and are subject to their own licenses. This is a GitHub release, not a PyPI publication.
