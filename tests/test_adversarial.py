import math,random
from fractions import Fraction
import numpy as np
import pytest
from aethermesh import DomainSpec,generate,Mesh,Field,MeshError,refine,validate,cell_measures,topology
from aethermesh.predicates import batch_simplex_measure,orientation
from aethermesh.fields import boundary_manifest
from aethermesh.visualization import slice_mesh
from shapely.geometry import Polygon

def oracle(p):
    p=[[Fraction(float(x)) for x in r] for r in p]
    a,b=[[r[j]-p[0][j] for j in range(len(r))] for r in p[1:3]]
    if len(p)==3:return (a[0]*b[1]-a[1]*b[0])/2
    c=[p[3][j]-p[0][j] for j in range(3)]
    return (a[0]*(b[1]*c[2]-b[2]*c[1])-a[1]*(b[0]*c[2]-b[2]*c[0])+a[2]*(b[0]*c[1]-b[1]*c[0]))/6

def test_independent_predicates():
    rng=random.Random(3107)
    for dim in (2,3):
        data=[]
        for _ in range(100):
            scale=2.**rng.randint(-90,90)
            data.append([[rng.randint(-100,100)*scale for j in range(dim)] for i in range(dim+1)])
        data.append([[0,0],[1,1],[2,math.nextafter(2.,3.)]] if dim==2 else [[0,0,0],[1,0,1],[0,1,1],[1,1,math.nextafter(2.,3.)]])
        actual=batch_simplex_measure(np.array(data))
        for p,a in zip(data,actual):
            expected=oracle(p)
            assert orientation(p)==((expected>0)-(expected<0))
            assert math.isclose(a,float(expected),rel_tol=1e-10,abs_tol=0)

def test_annulus_independent_coverage():
    m=generate(DomainSpec.polygon([[0,0],[4,0],[4,4],[0,4]],[[[1,1],[1,3],[3,3],[3,1]]]))
    shape=Polygon([(0,0),(4,0),(4,4),(0,4)],holes=[[(1,1),(1,3),(3,3),(3,1)]])
    tris=[Polygon(m.points[c]) for c in m.cells]
    assert all(shape.covers(t) for t in tris)
    assert sum(t.area for t in tris)==12
    assert all(a.intersection(b).area==0 for i,a in enumerate(tris) for b in tris[i+1:])
    assert topology(m)["euler"]==0
    assert {g["id"]:g["measure"] for g in boundary_manifest(m)["groups"]}=={"outer":16,"hole_1":8}
    r=refine(m).mesh
    assert validate(r)["status"]=="ok" and sum(cell_measures(r))==12
    e=generate(DomainSpec.extrusion(m,2))
    assert math.isclose(sum(cell_measures(e)),24)
    assert math.isclose(slice_mesh(e,value=1)["area"],12)

def test_vector_mask_conservation():
    from dataclasses import replace
    m=generate(DomainSpec.rectangle(1,1,1,1))
    vals=tuple((2*x+y,3*y-x) for x,y in m.points)
    m=replace(m,fields=(Field("v","point",vals,semantics="intensive",mask=(True,True,True,False),interpolation="linear"),Field("mass","cell",(3.,5.),semantics="extensive",interpolation="measure")))
    n=refine(m).mesh;f={f.name:f for f in n.fields}
    assert np.allclose(f["v"].values,[(2*x+y,3*y-x) for x,y in n.points])
    assert not all(f["v"].mask) and math.isclose(sum(f["mass"].values),8)
