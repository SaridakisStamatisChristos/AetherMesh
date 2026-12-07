"""Explicit repair previews; original meshes never mutate."""
from dataclasses import dataclass, replace
import hashlib
import math
import numpy as np
from scipy.spatial import cKDTree
from .contracts import Mesh, MeshError, require, json_bytes, facet_keys
from .predicates import orientation
from .validate import validate
from .topology import topology

@dataclass(frozen=True)
class RepairPreview:
    input_hash: str
    plan_hash: str
    mesh: Mesh
    edits: tuple

def repair_preview(mesh,*,duplicates=False,orphans=False,orient=False,weld_distance=None):
    require(all(type(x) is bool for x in (duplicates,orphans,orient)),"invalid repair switches")
    p=mesh.points.copy();c=mesh.cells.copy();pi=list(map(int,mesh.point_ids));ci=list(map(int,mesh.cell_ids))
    groups=list(mesh.groups);fields=list(mesh.fields);edits=[]
    if weld_distance is not None:
        require(type(weld_distance) in (float,int) and math.isfinite(weld_distance) and weld_distance>0,"invalid weld distance")
        require(not any(f.association=="facet" for f in fields),"facet field welding unsupported","unsupported")
        tree=cKDTree(p);mapping={};seen=set();pairs=0
        for i in sorted(range(len(p)),key=lambda j:pi[j]):
            if i in seen:continue
            cluster=set(tree.query_ball_point(p[i],weld_distance));pairs+=len(cluster)
            require(pairs<=2_000_000,"weld pair budget","resource_limit")
            for j in cluster:
                require(set(tree.query_ball_point(p[j],weld_distance))==cluster,"ambiguous transitive weld cluster","quality_rejected")
            if len(cluster)>1:
                for f in fields:
                    if f.association=="point":
                        require(all(f.values[j]==f.values[i] and (f.mask is None or f.mask[j]==f.mask[i]) for j in cluster),"weld field conflict","quality_rejected")
                for g in groups:
                    if g.dimension==0:
                        require(len({pi[j] in g.members for j in cluster})==1,"weld point group conflict","quality_rejected")
                edits.append({"weld":sorted(pi[j] for j in cluster),"keep":pi[i]})
            for j in cluster:mapping[j]=i
            seen.update(cluster)
        c=np.array([[mapping[int(j)] for j in row] for row in c])
        require(all(len(set(row))==len(row) for row in c),"weld collapses cells","quality_rejected")
        stable={pi[j]:pi[mapping[j]] for j in mapping}
        oldkeys=facet_keys(mesh.cell_type,mesh.point_ids[mesh.cells]);merged={}
        if mesh.dimension>1:
            memberships={k:frozenset(g.id for g in groups if g.dimension==mesh.dimension-1 and k in g.members) for k in oldkeys}
            for k,tags in memberships.items():
                dest=tuple(sorted(stable[i] for i in k))
                require(dest not in merged or merged[dest]==tags,"weld merges differently labeled facets","quality_rejected")
                merged[dest]=tags
        updated=[]
        for g in groups:
            if g.dimension==0:members=tuple(sorted(set(stable[i] for i in g.members)))
            elif g.dimension==mesh.dimension-1:
                members=tuple(tuple(sorted(stable[i] for i in key)) for key in g.members)
                require(len(set(members))==len(members),"weld merges tagged facets","quality_rejected")
            else:members=g.members
            updated.append(replace(g,members=members))
        groups=updated
        orphans=True
    if orient:
        require(mesh.cell_type in ("tri3","tet4") and p.shape[1]==mesh.dimension,"orientation correction only for planar/volume simplices","unsupported")
        for j,row in enumerate(c):
            if orientation(p[row])<0:
                c[j,-1],c[j,-2]=c[j,-2],c[j,-1]
                edits.append({"reorient":ci[j]})
    if duplicates:
        require(not any(f.association=="facet" for f in fields),"duplicate removal with facet fields unsupported","unsupported")
        seen={};keep=[];removed={}
        for j,row in sorted(enumerate(c),key=lambda item:ci[item[0]]):
            key=tuple(sorted(map(int,row)))
            if key not in seen:seen[key]=j;keep.append(j);continue
            k=seen[key]
            require(set(row)==set(c[k]),"duplicate mismatch")
            for g in groups:
                if g.dimension==mesh.dimension:require((ci[j] in g.members)==(ci[k] in g.members),"duplicate group conflict","quality_rejected")
            for f in fields:
                if f.association=="cell":require(f.values[j]==f.values[k] and (f.mask is None or f.mask[j]==f.mask[k]) and f.semantics!="extensive","duplicate field conflict or extensive amount ambiguity","quality_rejected")
            removed[ci[j]]=ci[k];edits.append({"duplicate":ci[j],"keep":ci[k]})
        keep.sort();c=c[keep];ci=[ci[j] for j in keep]
        groups=[replace(g,members=tuple(i for i in g.members if i not in removed)) if g.dimension==mesh.dimension else g for g in groups]
        fields=[replace(f,values=tuple(f.values[j] for j in keep),mask=None if f.mask is None else tuple(f.mask[j] for j in keep)) if f.association=="cell" else f for f in fields]
    if orphans:
        keep=sorted(set(map(int,c.flat)));removed=set(pi)-{pi[j] for j in keep}
        for g in groups:
            if g.dimension==0:require(not removed.intersection(g.members),"orphan belongs to a point group","quality_rejected")
        if removed:edits.append({"orphan_points":sorted(removed)})
        mapping={j:k for k,j in enumerate(keep)};c=np.array([[mapping[int(j)] for j in row] for row in c])
        p=p[keep];pi=[pi[j] for j in keep]
        fields=[replace(f,values=tuple(f.values[j] for j in keep),mask=None if f.mask is None else tuple(f.mask[j] for j in keep)) if f.association=="point" else f for f in fields]
    result=Mesh(p,c,mesh.cell_type,mesh.unit,mesh.frame,pi,ci,groups,fields)
    require(validate(result)["status"]=="ok","repair result rejected; original unchanged","quality_rejected")
    plan={"input":mesh.digest,"output":result.digest,"edits":edits}
    return RepairPreview(mesh.digest,hashlib.sha256(json_bytes(plan)).hexdigest(),result,tuple(edits))

def apply_preview(mesh,preview,expected_plan_hash):
    require(mesh.digest==preview.input_hash and expected_plan_hash==preview.plan_hash,"stale repair preview","conflict")
    actual=hashlib.sha256(json_bytes({"input":mesh.digest,"output":preview.mesh.digest,"edits":preview.edits})).hexdigest()
    require(actual==preview.plan_hash,"repair preview integrity failure","conflict")
    require(validate(preview.mesh)["status"]=="ok","repair no longer valid","quality_rejected")
    return preview.mesh

def smooth(mesh,max_displacement,iterations=1):
    require(mesh.cell_type=="tri3" and mesh.points.shape[1]==2,"planar triangle smoothing only","unsupported")
    require(not mesh.fields,"smoothing with fields requires explicit transfer policy","unsupported")
    require(type(iterations) is int and 1<=iterations<=100 and type(max_displacement) in (float,int) and math.isfinite(max_displacement) and max_displacement>0,"invalid smoothing limits")
    report=validate(mesh);require(report["status"]=="ok","invalid smoothing input","topology_failure")
    fixed=set(i for key in report["topology"]["boundary"] for i in key)
    for g in mesh.groups:
        if g.dimension==0:fixed.update(g.members)
        elif g.dimension==1:fixed.update(i for key in g.members for i in key)
    neighbors=[set() for _ in mesh.points]
    for row in mesh.cells:
        for i in row:neighbors[i].update(j for j in row if i!=j)
    current=mesh;initial=mesh.points.copy()
    objective=report["quality"]["aggregate"]["min"]
    for _ in range(iterations):
        p=current.points;delta=np.zeros_like(p)
        for i,adj in enumerate(neighbors):
            if int(mesh.point_ids[i]) not in fixed and adj:delta[i]=np.mean(p[sorted(adj)]-p[i],axis=0)
        accepted=False
        for level in range(16):
            candidate=p+delta*(.5**level);shift=candidate-initial
            lengths=np.linalg.norm(shift,axis=1);factor=np.minimum(1,max_displacement/np.maximum(lengths,np.finfo(float).tiny))
            candidate=initial+shift*factor[:,None]
            try:
                trial=replace(mesh,points=candidate);r=validate(trial)
            except MeshError:continue
            if r["status"]=="ok" and r["quality"]["aggregate"]["min"]>=objective:
                current=trial;objective=r["quality"]["aggregate"]["min"];accepted=True;break
        if not accepted:break
    return current
