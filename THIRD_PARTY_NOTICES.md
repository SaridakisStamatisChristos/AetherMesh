# Third-party notices and distribution policy

AetherMesh source is MIT. External dependencies are independently licensed; the AetherMesh license does not relicense them. The package wheel contains only project code and browser assets, not dependency wheels or Chromium binaries. Users acquire platform-specific wheels separately.

| Direct dependency | Upstream project / license family |
|---|---|
| NumPy | https://github.com/numpy/numpy — BSD-3-Clause |
| SciPy | https://github.com/scipy/scipy — BSD-3-Clause |
| Shapely | https://github.com/shapely/shapely — BSD-3-Clause; GEOS native library LGPL-2.1-or-later |
| meshio | https://github.com/nschloe/meshio — MIT |
| Matplotlib | https://github.com/matplotlib/matplotlib — Matplotlib license (PSF-derived) |
| pytest / Playwright | Test-only dependencies; MIT / Apache-2.0 respectively; browser distribution separately licensed |
| FFmpeg | Optional external executable; license depends on build/configuration |

Exact transitive distribution metadata and version inventory are captured by native qualification via pip inspect and pip freeze. Preserve upstream license files and accompanying notices with any future redistributed dependency wheelhouse. Redistribution of a bundled native installer or Chromium/FFmpeg is not qualified here. No third-party sample mesh is bundled. This inventory is not a legal opinion or a blanket redistribution approval.
