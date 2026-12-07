# Editable gallery

Open the loopback workbench, choose a scenario, select **Load example** to edit the entire JSON pipeline, and Execute; Run example runs the default. Each step uses the SDK's shared dispatcher. Invalid scenarios are deliberately preserved as negative fixtures. The numerical mesh is authoritative, not the decimated display.

| Scenario | Independent expected value |
|---|---|
| line / offset | Length 2; 4 segments |
| rectangle-tri / quad / offset | Area 2 |
| annulus | Area 12; hole length 8; Euler characteristic 0 |
| concave-l | Area 5 |
| cube-tet / hex | Volume 1; boundary area 6 |
| convex-2d | Area 2 |
| convex-3d | Volume 1/6 |
| triangle-refine / marked | Area 1; conforming children |
| tetra-refine | Volume 1; 48 children |
| quality | Area 2; inspect histogram and cell IDs |
| boundary-manifest | Outer length 16; hole length 8 |
| slice-cube | Midplane area 1 |
| unit-conversion | Area 10000 cm² |
| extruded-annulus | Volume 24; hole remains void |
| field-conservation | Extensive amount 12 kg |
| repair-noop-preview | Input unchanged |
| smoothing | Boundary unchanged; minimum quality not worse |
| surface-stl | Closed cube shell, 12 triangles, area 6 |
| exchange-canonical / vtu / gmsh22 / gmsh41 | Area 2; 12 triangles; exact semantic hash |
| affine-study | Exact manufactured affine nodal field, max error 0 |
| comparison-identical | Measure delta 0 |
| invalid-polygon / resolution / convex / overlap | Explicit failure; no scientific mesh accepted |

All fixtures are generated or authored in this repository; no external meshes are bundled.
