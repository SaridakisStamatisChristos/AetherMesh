"""Actual dependency probes; no optional engine is required."""
from importlib import import_module, metadata
import platform
import sys

def doctor():
    dependencies = {}
    for name in ("numpy", "scipy", "shapely", "meshio", "matplotlib"):
        try:
            mod = import_module(name)
            dependencies[name] = {"available": True, "version": metadata.version(name)}
            if name == "shapely":
                dependencies[name]["geos"] = mod.geos_version_string
                dependencies[name]["constrained_delaunay"] = (
                    mod.geos_version >= (3, 10) and callable(getattr(mod, "constrained_delaunay_triangles", None))
                )
        except (ImportError, OSError, metadata.PackageNotFoundError) as exc:
            dependencies[name] = {"available": False, "error": str(exc)}
    ok = all(v["available"] for v in dependencies.values()) and dependencies["shapely"].get("constrained_delaunay", False)
    return {"status": "ok" if ok else "unsupported", "python": sys.version, "platform": platform.platform(),
            "dependencies": dependencies, "optional_engines": {"gmsh": "unsupported", "tetgen": "unsupported"},
            "network_required_at_runtime": False}

def capabilities():
    return {"cell_families":["line2","tri3","tri3_surface","quad4","tet4","hex8"],"implemented": ["doctor","generate","import","topology","measure","validate","quality","refine","repair_preview","repair","smooth","metadata","boundary","convert_units","compare","slice","extract_surface","exchange_roundtrip","study","gallery","report","bundle","replay","animate","serve"], "optional_engines": {"gmsh":"unsupported","tetgen":"unsupported","ffmpeg":__import__("shutil").which("ffmpeg") is not None}, "formats": ["canonical","vtu","gmsh22","gmsh41","stl"], "backend": doctor()["dependencies"]}
