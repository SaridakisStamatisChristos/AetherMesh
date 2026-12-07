"""Scientific audit separates local topology from geometric certification."""
from itertools import combinations
import numpy as np
import shapely
from shapely.geometry import Polygon, Point, LineString
from shapely.strtree import STRtree
from .contracts import MeshError, require
from .quality import quality
from .topology import topology, oriented_incidence

PAIR_BUDGET=2_000_000

def planar_intersections(mesh):
    polygons=shapely.polygons(mesh.points[mesh.cells])
    invalid=[int(mesh.cell_ids[i]) for i in np.flatnonzero(~shapely.is_valid(polygons)|shapely.is_empty(polygons)|(shapely.area(polygons)<=0))]
    if invalid:return invalid,[],[]
    tree=STRtree(polygons);overlaps=[];hanging=[];pairs=0
    batch=min(256,max(1,1_000_000//len(polygons)))
    for start in range(0,len(polygons),batch):
        ij=tree.query(polygons[start:start+batch],predicate="intersects");i=ij[0]+start;j=ij[1];keep=j>i;i=i[keep];j=j[keep]
        pairs+=len(i);require(pairs<=PAIR_BUDGET,"intersection candidate budget exceeded","resource_limit")
        intersections=shapely.intersection(polygons[i],polygons[j])
        areas=shapely.area(intersections);empty=shapely.is_empty(intersections)
        for k,(a,b) in enumerate(zip(i,j)):
            if empty[k]:continue
            ids=(int(mesh.cell_ids[a]),int(mesh.cell_ids[b]))
            if areas[k]>0:overlaps.append(ids);continue
            common=sorted(set(map(int,mesh.cells[a]))&set(map(int,mesh.cells[b])))
            if not common:hanging.append(ids);continue
            if len(common)==1:
                if not intersections[k].equals(Point(mesh.points[common[0]])):hanging.append(ids)
            elif len(common)==2:
                if not intersections[k].equals(LineString(mesh.points[common])):hanging.append(ids)
            else:hanging.append(ids)
    return invalid,sorted(overlaps),sorted(hanging)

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
