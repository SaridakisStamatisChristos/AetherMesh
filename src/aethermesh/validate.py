"""Scientific audit separates local topology from geometric certification."""
from itertools import combinations
import numpy as np
from shapely.geometry import Polygon, Point, LineString
from shapely.strtree import STRtree
from .contracts import MeshError, require
from .quality import quality
from .topology import topology, oriented_incidence

PAIR_BUDGET=2_000_000

def planar_intersections(mesh):
    polygons=[Polygon(mesh.points[c]) for c in mesh.cells]
    invalid=[int(mesh.cell_ids[i]) for i,p in enumerate(polygons) if not p.is_valid or p.is_empty or p.area<=0]
    if invalid: return invalid,[],[]
    tree=STRtree(polygons)
    overlaps=[];hanging=[];pairs=0
    for i,p in enumerate(polygons):
        for j0 in tree.query(p,predicate="intersects"):
            j=int(j0)
            if j<=i: continue
            pairs+=1
            require(pairs<=PAIR_BUDGET,"intersection candidate budget exceeded","resource_limit")
            intersection=p.intersection(polygons[j])
            if intersection.is_empty:continue
            ids=(int(mesh.cell_ids[i]),int(mesh.cell_ids[j]))
            if intersection.area>0:overlaps.append(ids);continue
            common=sorted(set(map(int,mesh.cells[i]))&set(map(int,mesh.cells[j])))
            if not common: hanging.append(ids);continue
            if len(common)==1:
                if not intersection.equals(Point(mesh.points[common[0]])):hanging.append(ids)
            elif len(common)==2:
                if not intersection.equals(LineString(mesh.points[common])):hanging.append(ids)
            else:
                hanging.append(ids)
    return invalid,overlaps,hanging

def validate(mesh):
    try:
        topo=topology(mesh)
        report=quality(mesh)
        repeated=[int(i) for i,c in zip(mesh.cell_ids,mesh.cells) if len(set(c))!=len(c)]
        duplicate=[];seen={}
        for i,c in zip(mesh.cell_ids,mesh.point_ids[mesh.cells]):
            key=tuple(sorted(map(int,c)))
            if key in seen:duplicate.append((seen[key],int(i)))
            else:seen[key]=int(i)
        invalid=[r["id"] for r in report["rows"] if r["invalid"]]
        uncertified=[r["id"] for r in report["rows"] if "interior_certified" in r and not r["interior_certified"] and not r["invalid"]]
        overlap=[];hanging=[];badpoly=[]
        scope="local only; arbitrary 3D intersections unchecked"
        if mesh.dimension==2 and mesh.points.shape[1]==2:
            badpoly,overlap,hanging=planar_intersections(mesh);scope="planar STRtree intersection and conformity audit"
        elif mesh.dimension==1:scope="local line incidence; geometric intersections unchecked"
        issues={"repeated_vertices":repeated,"duplicate_cells":duplicate,"invalid_cells":invalid,
                "invalid_polygons":badpoly,"isolated_points":topo["isolated_points"],"nonmanifold":topo["nonmanifold"],
                "orientation_conflicts":topo["orientation_conflicts"],"overlapping_cells":overlap,"nonconforming_contacts":hanging}
        status="topology_failure" if any(issues.values()) else "quality_rejected" if uncertified else "ok"
        b=set(topo["boundary"]);interior=set(topo["interior"])
        group_audit={}
        for g in mesh.groups:
            if g.dimension==mesh.dimension-1:
                group_audit[g.id]={"exterior":len(set(g.members)&b),"interior":len(set(g.members)&interior),"other":len(set(g.members)-b-interior)}
        return {"status":status,"issues":issues,"uncertified_cells":uncertified,"topology":topo,"quality":report,
                "group_audit":group_audit,"intersection_scope":scope,"solver_ready":False,
                "mesh_hash":mesh.digest}
    except MeshError as exc:
        return {"status":exc.status,"diagnostics":[str(exc)],"mesh_hash":mesh.digest,"solver_ready":False}
