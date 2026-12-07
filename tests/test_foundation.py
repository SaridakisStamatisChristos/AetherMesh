from aethermesh import doctor, capabilities

def test_dependency_probe():
    result = doctor()
    assert result["status"] == "ok", result
    assert result["dependencies"]["shapely"]["constrained_delaunay"]
    assert result["dependencies"]["shapely"]["geos"]
    assert result["optional_engines"]["gmsh"] == "unsupported"
    assert not result["network_required_at_runtime"]
    assert "doctor" in capabilities()["implemented"]
