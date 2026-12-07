"""Deterministic CPU generators with explicit domain scope and boundary labels."""
from dataclasses import replace
from itertools import product
import math
import numpy as np
from scipy.spatial import Delaunay, ConvexHull, QhullError
from shapely import constrained_delaunay_triangles, union_all
from shapely.geometry import Polygon
from .contracts import Mesh, Group, MeshError, require, MAX_POINTS
from .domains import DomainSpec, real, count, budget, limits
from .topology import topology, cell_measures
from .predicates import orientation

def axis(origin,length,n,spacing=None):
    origin,length,n=real(origin),real(length),count(n)
    require(length>0,"extent must be positive")
    require(n+1<=MAX_POINTS,"axis exceeds point budget","resource_limit")
    end=origin+length
    require(math.isfinite(end) and end>origin,"unrepresentable extent","numerical_failure")
    if spacing is None: values=np.linspace(origin,end,n+1)
    else:
        require(len(spacing)==n+1,"spacing length mismatch")
        offsets=np.array([real(v) for v in spacing])
        require(offsets[0]==0 and offsets[-1]==length and np.all(np.diff(offsets)>0),"spacing must be increasing offsets including endpoints")
        values=origin+offsets
    require(np.isfinite(values).all() and np.all(np.diff(values)>0),"collapsed grid coordinates","numerical_failure")
    return values

def orient_cells(points,cells,kind):
    if kind not in ("tri3","tet4"): return cells
    p=np.asarray(points)
    result=[]
    for cell in cells:
        c=list(cell); sign=orientation(p[c])
        require(sign!=0,"degenerate simplex","topology_failure")
        if sign<0: c[-1],c[-2]=c[-2],c[-1]
        result.append(c)
    return result

def boundary_groups(mesh,axes):
    boundary=topology(mesh)["boundary"]
    ids={int(i):j for j,i in enumerate(mesh.point_ids)}
    groups=[]
    names=(("left","right"),("bottom","top"),("front","back"))
    for d,values in enumerate(axes):
        for name,value in zip(names[d],(values[0],values[-1])):
            members=[]
            for key in boundary:
                vertices=(key,) if mesh.dimension==1 else key
                if all(mesh.points[ids[i],d]==value for i in vertices): members.append(key)
            groups.append(Group(name,name,mesh.dimension-1,tuple(members)))
    require(set().union(*(set(g.members) for g in groups))==set(boundary),"boundary tags incomplete","topology_failure")
    return replace(mesh,groups=tuple(groups))

def structured(spec):
    p=spec.parameters
    if spec.kind=="line":
        n=count(p["n"]);budget(n+1,n)
        a=axis(p.get("origin",0),p["length"],n,p.get("spacing"))
        require(spec.cell_type=="line2","invalid line element")
        mesh=Mesh(a[:,None],np.column_stack((np.arange(n),np.arange(1,n+1))),"line2",spec.unit)
        return boundary_groups(mesh,[a]),real(p["length"])
    if spec.kind=="rectangle":
        nx,ny=count(p["nx"]),count(p["ny"])
        require(spec.cell_type in ("tri3","quad4"),"invalid planar cell")
        budget((nx+1)*(ny+1),nx*ny*(2 if spec.cell_type=="tri3" else 1))
        o=p.get("origin",(0,0));require(len(o)==2,"origin dimension")
        x=axis(o[0],p["width"],nx,p.get("x_spacing"));y=axis(o[1],p["height"],ny,p.get("y_spacing"))
        points=np.array([(a,b) for b in y for a in x])
        cells=[]
        for j,i in product(range(ny),range(nx)):
            a=j*(nx+1)+i;b=a+1;c=b+nx+1;d=a+nx+1
            cells.extend(((a,b,c),(a,c,d)) if spec.cell_type=="tri3" else ((a,b,c,d),))
        mesh=Mesh(points,cells,spec.cell_type,spec.unit)
        return boundary_groups(mesh,[x,y]),real(p["width"])*real(p["height"])
    nx,ny,nz=(count(p[k]) for k in ("nx","ny","nz"))
    require(spec.cell_type in ("tet4","hex8"),"invalid volume cell")
    budget((nx+1)*(ny+1)*(nz+1),nx*ny*nz*(6 if spec.cell_type=="tet4" else 1))
    o=p.get("origin",(0,0,0));require(len(o)==3,"origin dimension")
    x,y,z=[axis(o[i],p[k],n) for i,(k,n) in enumerate(zip(("width","height","depth"),(nx,ny,nz)))]
    points=np.array([(a,b,c) for c in z for b in y for a in x])
    def idx(i,j,k): return (k*(ny+1)+j)*(nx+1)+i
    cells=[]
    template=((0,1,2,6),(0,2,3,6),(0,3,7,6),(0,7,4,6),(0,4,5,6),(0,5,1,6))
    for k,j,i in product(range(nz),range(ny),range(nx)):
        q=[idx(i+a,j+b,k+c) for a,b,c in ((0,0,0),(1,0,0),(1,1,0),(0,1,0),(0,0,1),(1,0,1),(1,1,1),(0,1,1))]
        cells.extend(tuple(q[v] for v in t) for t in template) if spec.cell_type=="tet4" else cells.append(q)
    mesh=Mesh(points,cells,spec.cell_type,spec.unit)
    return boundary_groups(mesh,[x,y,z]),math.prod(real(p[k]) for k in ("width","height","depth"))

def polygon_mesh(spec):
    require(spec.cell_type=="tri3","polygon requires triangles")
    p=spec.parameters
    rings=[p["outer"],*p.get("holes",())]
    require(sum(len(r) for r in rings)<=MAX_POINTS,"polygon too large","resource_limit")
    clean=[]
    for ring in rings:
        require(len(ring)>=3,"short ring")
        r=[tuple(real(v) for v in point) for point in ring]
        require(all(len(v)==2 for v in r),"polygon must be planar")
        if r[0]==r[-1]:r=r[:-1]
        require(len(r)>=3 and len(set(r))==len(r),"repeated ring vertex")
        clean.append(r)
    shape=Polygon(clean[0],clean[1:])
    require(shape.is_valid and not shape.is_empty and math.isfinite(shape.area) and shape.area>0,"invalid polygon or touching rings")
    for i,r in enumerate(clean[1:],1):
        hole=Polygon(r)
        require(Polygon(clean[0]).contains(hole) and not Polygon(clean[0]).boundary.intersects(hole),"hole touches exterior")
        require(all(not hole.intersects(Polygon(other)) for other in clean[1:i]),"holes touch or overlap")
    # A triangulation of a polygon with H holes, V boundary vertices, no Steiner
    # vertices has V+2H-2 triangles (Euler characteristic). Bound before GEOS.
    n=sum(map(len,clean));budget(n,n+2*(len(clean)-1)-2)
    tris=list(constrained_delaunay_triangles(shape).geoms)
    require(bool(tris),"empty triangulation","numerical_failure")
    points=sorted({tuple(v) for t in tris for v in list(t.exterior.coords)[:-1]})
    budget(len(points),len(tris));lookup={v:i for i,v in enumerate(points)}
    cells=orient_cells(points,[[lookup[tuple(v)] for v in list(t.exterior.coords)[:-1]] for t in tris],"tri3")
    cells=sorted(tuple(c[c.index(min(c)):]+c[:c.index(min(c))]) for c in cells)
    union=union_all(tris)
    tol=1e-10*shape.area
    require(shape.symmetric_difference(union).area<=tol and abs(sum(t.area for t in tris)-union.area)<=tol,"polygon coverage/overlap failure","topology_failure")
    mesh=Mesh(points,cells,"tri3",spec.unit)
    boundary=topology(mesh)["boundary"];groups=[]
    for i,r in enumerate(clean):
        segments={tuple(sorted((lookup[a],lookup[b]))) for a,b in zip(r,r[1:]+r[:1])}
        require(segments<=set(boundary),"constraint edge omitted","topology_failure")
        name="outer" if i==0 else f"hole_{i}"
        groups.append(Group(name,name,1,tuple(segments)))
    require(set().union(*(set(g.members) for g in groups))==set(boundary),"unlabeled polygon boundary","topology_failure")
    return replace(mesh,groups=tuple(groups)),shape.area

def convex_mesh(spec):
    raw=spec.parameters["points"]
    require(len(raw)<=limits()[0],"point budget exceeded","resource_limit")
    points=np.array([[real(v) for v in row] for row in raw])
    require(points.ndim==2 and points.shape[1] in (2,3) and len(points)>=points.shape[1]+1,"point cloud shape")
    d=points.shape[1];kind="tri3" if d==2 else "tet4"
    require(spec.cell_type==kind,"cell dimension mismatch")
    require(len(set(map(tuple,points)))==len(points),"duplicate points")
    points=np.array(sorted(map(tuple,points)))
    # Qhull is convex-domain only; bound worst-case 3D quadratic output conservatively.
    if d==3: budget(len(points),len(points)*(len(points)-1)//2)
    else: budget(len(points),2*len(points))
    try:
        tri=Delaunay(points)
        hull=ConvexHull(points)
    except QhullError as exc:
        raise MeshError("degenerate or numerically unsupported convex point set","numerical_failure") from exc
    require(len(tri.coplanar)==0 and len(set(tri.simplices.flat))==len(points),"omitted points","topology_failure")
    cells=orient_cells(points,sorted(tuple(sorted(map(int,c))) for c in tri.simplices),kind)
    mesh=Mesh(points,cells,kind,spec.unit)
    return replace(mesh,groups=(Group("boundary","boundary",d-1,tuple(topology(mesh)["boundary"])),)),float(hull.volume)

def extrude_mesh(spec):
    import json
    base=Mesh.decode(json.dumps(spec.parameters["base"],allow_nan=False).encode())
    require(base.cell_type=="tri3" and base.points.shape[1]==2 and spec.cell_type=="tet4","extrusion requires planar triangle base")
    require(not base.fields,"extrusion field policy unsupported","unsupported")
    require(base.unit==spec.unit,"unit mismatch")
    h=real(spec.parameters["height"]);require(h>0,"height must be positive")
    n=len(base.points);budget(2*n,3*len(base.cells))
    from .validate import validate
    require(validate(base)["status"]=="ok","invalid extrusion base","topology_failure")
    t=topology(base);areas=cell_measures(base)
    require(not t["nonmanifold"] and not t["orientation_conflicts"] and np.all(areas>0),"invalid extrusion base","topology_failure")
    polys=[Polygon(base.points[c]) for c in base.cells]
    require(abs(sum(p.area for p in polys)-union_all(polys).area)<=1e-10*sum(p.area for p in polys),"overlapping base","topology_failure")
    points=np.vstack([np.column_stack([base.points,np.full(n,z)]) for z in (0,h)])
    cells=[]
    for row in base.cells:
        a,b,c=sorted(map(int,row),key=lambda j:int(base.point_ids[j]))
        A,B,C=a+n,b+n,c+n
        cells.extend([(a,b,c,C),(a,b,B,C),(a,A,B,C)])
    cells=orient_cells(points,cells,"tet4")
    mesh=Mesh(points,cells,"tet4",base.unit,base.frame)
    boundary=topology(mesh)["boundary"];groups=[]
    groups.append(Group("bottom","bottom",2,tuple(k for k in boundary if max(k)<n)))
    groups.append(Group("top","top",2,tuple(k for k in boundary if min(k)>=n)))
    mapping={int(i):j for j,i in enumerate(base.point_ids)}
    labeled=set()
    for g in base.groups:
        if g.dimension!=1: raise MeshError("extrusion supports boundary edge groups only","unsupported")
        edges={tuple(sorted(mapping[i] for i in e)) for e in g.members}
        facets=tuple(k for k in boundary if tuple(sorted(set(i%n for i in k))) in edges and min(k)<n<=max(k))
        groups.append(Group("side:"+g.id,g.name,2,facets));labeled.update(facets)
    other=tuple(k for k in boundary if min(k)<n<=max(k) and k not in labeled)
    if other: groups.append(Group("side:unlabeled","unlabeled side",2,other))
    return replace(mesh,groups=tuple(groups)),float(sum(areas))*h

def generate(spec,cancel=None):
    require(isinstance(spec,DomainSpec),"expected DomainSpec")
    if cancel and cancel():raise MeshError("cancelled","cancelled")
    try:
        mesh,target=(structured(spec) if spec.kind in ("line","rectangle","box") else polygon_mesh(spec) if spec.kind=="polygon" else convex_mesh(spec) if spec.kind=="convex" else extrude_mesh(spec))
    except (KeyError,TypeError,IndexError) as exc:
        raise MeshError("invalid domain parameters") from exc
    t=topology(mesh);measures=cell_measures(mesh)
    require(np.all(measures>0) and not t["nonmanifold"] and not t["orientation_conflicts"] and not t["isolated_points"],"generated topology invalid","topology_failure")
    require(math.isfinite(target) and target>0 and math.isclose(math.fsum(measures),target,rel_tol=1e-10,abs_tol=0),"domain measure mismatch","numerical_failure")
    if cancel and cancel():raise MeshError("cancelled","cancelled")
    if spec.kind=="polygon" and spec.parameters.get("max_edge") is not None:
        from .refine import refine
        target=real(spec.parameters["max_edge"]);require(target>0,"invalid max edge")
        for level in range(11):
            pts=mesh.points[mesh.cells];maxedge=max(float(np.hypot.reduce(pts[:,i]-pts[:,j],axis=1).max()) for i,j in ((0,1),(1,2),(2,0)))
            if maxedge<=target:return mesh
            require(level<10,"max edge refinement limit","resource_limit")
            mesh=refine(mesh,cancel=cancel).mesh
    return mesh
