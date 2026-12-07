"""Bounded neutral exchange; only explicitly admitted format subsets."""
from collections import Counter
from dataclasses import replace
import hashlib
import io
import json
import math
from pathlib import Path
import struct
import tempfile
import xml.etree.ElementTree as ET
import numpy as np
from .contracts import Mesh, Field, Group, MeshError, require, strict_json, json_bytes, MAX_BYTES, MAX_POINTS, MAX_CELLS, DIM, ARITY
from .projects import atomic_write, bounded_read
from .topology import oriented_incidence
from .validate import validate
from .domains import budget as operation_budget, limits

TYPES={"line2":"line","tri3":"triangle","quad4":"quad","tet4":"tetra","hex8":"hexahedron"}
REVERSE={v:k for k,v in TYPES.items()}
MSH_TYPES={"line2":1,"tri3":2,"quad4":3,"tet4":4,"hex8":5}
SUFFIX={".mesh":"canonical",".vtu":"vtu",".msh":"gmsh22",".stl":"stl"}
CAPABILITIES={
    "canonical":{"read":True,"write":True,"metadata":"lossless strict schema v1"},
    "vtu":{"read":True,"write":True,"subset":"ASCII XML, linear elements; no external references or compression","metadata":"sidecar for full metadata"},
    "gmsh22":{"read":True,"write":True,"subset":"ASCII MSH 2.2 linear elements","metadata":"physical tags plus sidecar"},
    "gmsh41":{"read":True,"write":True,"subset":"ASCII MSH 4.1 linear elements","metadata":"physical entities plus sidecar"},
    "stl":{"read":True,"write":True,"subset":"ASCII/binary triangle surfaces, explicit identity policy","metadata":"units/IDs/groups/fields absent natively"}
}

def sha(data):return hashlib.sha256(data).hexdigest()

def _meshio():
    try:import meshio
    except ImportError as exc:raise MeshError("meshio backend unavailable","unsupported") from exc
    return meshio

def _format(path,fmt):
    value=fmt or SUFFIX.get(Path(path).suffix.lower())
    require(value in CAPABILITIES,"unsupported exchange format","unsupported")
    return value

def _sidecar(path):
    return Path(str(path)+".aether.json")

def _validate_vtu(data):
    try:decoded=data.decode("utf-8")
    except UnicodeError as exc:raise MeshError("VTU requires UTF-8 XML","unsupported") from exc
    require("\x00" not in decoded,"NUL in VTU XML")
    low=data.lower()
    require(b"<!doctype" not in low and b"<!entity" not in low and b"<?xml-stylesheet" not in low,"external XML declarations prohibited")
    try:root=ET.fromstring(data)
    except ET.ParseError as exc:raise MeshError("malformed VTU XML") from exc
    require(root.tag=="VTKFile" and root.get("type")=="UnstructuredGrid","not a VTU unstructured grid")
    require("compressor" not in root.attrib,"compressed VTU unsupported","unsupported")
    require(len(root.findall("./UnstructuredGrid/Piece"))==1,"multiple pieces unsupported","unsupported")
    for element in root.iter():
        require(element.tag in ("VTKFile","UnstructuredGrid","Piece","Points","Cells","PointData","CellData","DataArray","FieldData"),"unsupported VTU element","unsupported")
        require(not any("href" in k.lower() or "source" in k.lower() or "external" in k.lower() for k in element.attrib),"external reference prohibited")
        if element.tag=="DataArray":
            require(element.get("format","ascii").lower()=="ascii","binary/appended VTU unsupported","unsupported")
            require(element.get("type") in ("Float32","Float64","Int8","UInt8","Int16","UInt16","Int32","UInt32","Int64","UInt64"),"unsupported VTU data type","unsupported")
            n=int(element.get("NumberOfComponents","1"))
            require(1<=n<=64,"invalid components")
    piece=root.find("./UnstructuredGrid/Piece")
    try:p,c=int(piece.get("NumberOfPoints","-1")),int(piece.get("NumberOfCells","-1"))
    except ValueError as exc:raise MeshError("bad VTU counts") from exc
    operation_budget(p,c)
    points=piece.find("./Points/DataArray")
    require(points is not None and len((points.text or "").split())==3*p,"VTU point length mismatch")
    cell_arrays=piece.findall("./Cells/DataArray")
    arrays={a.get("Name"):a for a in cell_arrays}
    require(len(cell_arrays)==3,"duplicate VTU cell array")
    require(set(arrays)=={"connectivity","offsets","types"},"invalid VTU cell arrays")
    offsets=[int(x) for x in (arrays["offsets"].text or "").split()]
    types=[int(x) for x in (arrays["types"].text or "").split()]
    require(len(offsets)==len(types)==c,"VTU cell count mismatch")
    vtk_arity={3:2,5:3,9:4,10:4,12:8}
    require(all(t in vtk_arity for t in types),"unsupported VTU high-order/mixed cells","unsupported")
    expected=np.cumsum([vtk_arity[t] for t in types]).tolist()
    require(offsets==expected and len((arrays["connectivity"].text or "").split())==expected[-1],"VTU connectivity mismatch")
    require(len(set(types))==1,"mixed top-dimensional types unsupported","unsupported")
    require(all(0<=int(x)<p for x in (arrays["connectivity"].text or "").split()),"VTU connectivity out of range")
    for parent,size in (("PointData",p),("CellData",c)):
        block=piece.findall("./"+parent+"/DataArray")
        require(len({a.get("Name") for a in block})==len(block),"duplicate VTU field name")
        for a in block:
            n=int(a.get("NumberOfComponents","1"))
            require(len((a.text or "").split())==size*n,"VTU data length mismatch")

def _msh_sections(data):
    try:lines=data.decode("ascii").splitlines()
    except UnicodeError as exc:raise MeshError("binary/non-ASCII MSH unsupported","unsupported") from exc
    sections={};i=0
    while i<len(lines):
        line=lines[i].strip();i+=1
        if not line:continue
        require(line.startswith("$") and not line.startswith("$End"),"invalid MSH section")
        name=line[1:]
        require(name in ("MeshFormat","PhysicalNames","Entities","Nodes","Elements","NodeData","ElementData"),"unsupported MSH section: "+name,"unsupported")
        require(name not in sections,"duplicate MSH section")
        end="$End"+name;start=i
        while i<len(lines) and lines[i].strip()!=end:i+=1
        require(i<len(lines),"truncated MSH section")
        sections[name]=lines[start:i];i+=1
    require(all(k in sections for k in ("MeshFormat","Nodes","Elements")),"missing MSH sections")
    require(len(sections["MeshFormat"])==1,"invalid MSH header")
    header=sections["MeshFormat"][0].split()
    require(len(header)==3 and header[0] in ("2.2","4.1") and header[1]=="0","only ASCII MSH 2.2/4.1 supported","unsupported")
    version=header[0]
    for key,limit in (("Nodes",MAX_POINTS),("Elements",MAX_CELLS*2)):
        require(bool(sections[key]),"empty MSH section")
        values=sections[key][0].split()
        try:n=int(values[0 if version=="2.2" else 1])
        except (ValueError,IndexError) as exc:raise MeshError("bad MSH count") from exc
        require(0<n<=limit,"MSH resource budget","resource_limit")
        if version=="2.2":require(len(sections[key])==n+1,"MSH section length mismatch")
        else:
            require(len(values)==4,"MSH 4.1 header mismatch")
            require(0<int(values[0])<=n,"invalid MSH block count")
    return version,sections

def _read_stl(data,unit,policy):
    require(unit is not None,"STL has no units; supply an explicit unit")
    require(policy in ("facet-local","exact"),"STL vertex policy must be facet-local or exact")
    triangles=[];normals=[]
    if len(data)>=84 and 84+50*struct.unpack_from("<I",data,80)[0]==len(data):
        n=struct.unpack_from("<I",data,80)[0];require(0<n<=MAX_CELLS and 3*n<=MAX_POINTS,"STL resource budget","resource_limit")
        for i in range(n):
            values=struct.unpack_from("<12fH",data,84+50*i)
            require(values[-1]==0,"unsupported STL attribute data","unsupported")
            normals.append(values[:3]);triangles.append([values[3:6],values[6:9],values[9:12]])
    else:
        try:lines=[s.strip().split() for s in data.decode("ascii").splitlines() if s.strip()]
        except UnicodeError as exc:raise MeshError("invalid STL encoding") from exc
        require(len(lines)>=2 and lines[0][0].lower()=="solid" and lines[-1][0].lower()=="endsolid","invalid ASCII STL")
        body=lines[1:-1]
        require(len(body)%7==0 and 0<len(body)//7<=MAX_CELLS and 3*(len(body)//7)<=MAX_POINTS,"invalid STL count")
        for i in range(0,len(body),7):
            a,b,c,d,e,f,g=body[i:i+7]
            require(a[:2]==["facet","normal"] and len(a)==5 and b==["outer","loop"] and f==["endloop"] and g==["endfacet"],"invalid STL facet")
            require(all(v[0]=="vertex" and len(v)==4 for v in (c,d,e)),"invalid STL vertex")
            normals.append(tuple(map(float,a[2:])));triangles.append([tuple(map(float,v[1:])) for v in (c,d,e)])
    operation_budget(3*len(triangles),len(triangles))
    points=[];cells=[];lookup={}
    for triangle,normal in zip(triangles,normals):
        require(np.isfinite(triangle).all() and np.isfinite(normal).all(),"nonfinite STL")
        a,b,c=np.array(triangle);cross=np.cross(b-a,c-a)
        require(np.isfinite(cross).all() and np.linalg.norm(cross)>0,"degenerate STL facet")
        if np.linalg.norm(normal)>0:require(float(np.dot(cross,normal))>0,"STL normal opposes vertex order","topology_failure")
        ids=[]
        for p in triangle:
            p=tuple(p)
            if policy=="exact" and p in lookup:ids.append(lookup[p]);continue
            ids.append(len(points));lookup[p]=len(points);points.append(p)
        cells.append(ids)
    return Mesh(points,cells,"tri3",unit)

def _padded(mesh):
    return np.pad(mesh.points,((0,0),(0,3-mesh.points.shape[1])))

def _cell_signature(mesh):
    p=_padded(mesh)
    return Counter(tuple(tuple(float(x) for x in p[i]) for i in c) for c in mesh.cells)

def _read_msh41(data,unit,coordinate_dimension=None):
    """Bounded ASCII reader for 4.1, including mixed tagged/untagged entities.

    meshio 5.3.5 drops physical-data blocks on untagged entities; the
    native entity table is the authoritative source of every physical tag.
    """
    version,sections=_msh_sections(data)
    require(version=="4.1","expected MSH 4.1")
    require(unit is not None,"external mesh has no authoritative units; specify unit")
    require(not any(k in sections for k in ("NodeData","ElementData")),"MSH 4.1 data sections unsupported; no silent loss","unsupported")
    try:
        entities={}
        if "Entities" in sections:
            lines=sections["Entities"];counts=list(map(int,lines[0].split()))
            require(len(counts)==4 and all(0<=n<=MAX_CELLS*2 for n in counts) and sum(counts)==len(lines)-1,"invalid entity counts")
            idx=1
            for dim,n in enumerate(counts):
                for _ in range(n):
                    t=lines[idx].split();idx+=1
                    tag=int(t[0]);offset=4 if dim==0 else 7
                    require(tag>0 and (dim,tag) not in entities,"duplicate/invalid entity")
                    require(all(math.isfinite(float(x)) for x in t[1:offset]),"nonfinite entity bounds")
                    num=int(t[offset]);require(0<=num<=len(t)-offset-1,"invalid physical tag count")
                    tags=tuple(int(x) for x in t[offset+1:offset+1+num])
                    require(all(x>0 for x in tags) and len(set(tags))==len(tags),"invalid physical tags")
                    rem=t[offset+1+num:]
                    if dim:
                        require(bool(rem) and int(rem[0])==len(rem)-1,"invalid entity boundary list")
                    else:require(not rem,"invalid point entity")
                    entities[(dim,tag)]=tags
        names={}
        if "PhysicalNames" in sections:
            lines=sections["PhysicalNames"];require(int(lines[0])==len(lines)-1,"physical names count mismatch")
            for line in lines[1:]:
                dim,tag,name=line.split(maxsplit=2);key=(int(dim),int(tag))
                require(0<=key[0]<=3 and key[1]>0 and key not in names and len(name)>=2 and name[0]==name[-1]=='"',"invalid physical name")
                names[key]=name[1:-1]
        tokens=iter(" ".join(sections["Nodes"]).split())
        nb,npnt,minid,maxid=(int(next(tokens)) for _ in range(4))
        points=[];point_ids=[];seen=set()
        require(0<npnt<=MAX_POINTS and 0<nb<=npnt,"node count budget","resource_limit")
        for _ in range(nb):
            dim,entity,parametric,n=(int(next(tokens)) for _ in range(4))
            require(0<=dim<=3 and entity>0 and parametric==0 and 0<n<=npnt-len(points),"unsupported/invalid node block")
            require(not entities or (dim,entity) in entities,"unknown node entity")
            ids=[int(next(tokens)) for _ in range(n)]
            require(all(0<x<=2**63-1 for x in ids) and len(set(ids))==n and not seen.intersection(ids),"invalid node IDs")
            seen.update(ids);point_ids.extend(ids)
            points.extend(tuple(float(next(tokens)) for _ in range(3)) for _ in range(n))
        require(next(tokens,None) is None and len(points)==npnt and min(point_ids)==minid and max(point_ids)==maxid,"node header mismatch")
        lookup={v:i for i,v in enumerate(point_ids)}
        tokens=iter(" ".join(sections["Elements"]).split())
        nb,ne,minid,maxid=(int(next(tokens)) for _ in range(4))
        require(0<ne<=MAX_CELLS*2 and 0<nb<=ne,"element count budget","resource_limit")
        inverse={v:k for k,v in MSH_TYPES.items()};inverse[15]="vertex"
        records=[];seen=set()
        for _ in range(nb):
            dim,entity,typ,n=(int(next(tokens)) for _ in range(4))
            require(typ in inverse,"unsupported MSH element type","unsupported")
            kind=inverse[typ];arity=1 if kind=="vertex" else ARITY[kind]
            require(dim==(0 if kind=="vertex" else DIM[kind]) and 0<n<=ne-len(records),"invalid element block")
            require(not entities or (dim,entity) in entities,"unknown element entity")
            tags=entities.get((dim,entity),())
            for _ in range(n):
                eid=int(next(tokens));ids=tuple(int(next(tokens)) for _ in range(arity))
                require(0<eid<=2**63-1 and eid not in seen and all(i in lookup for i in ids),"invalid element ID/connectivity")
                seen.add(eid);records.append((dim,kind,eid,ids,tags))
        require(next(tokens,None) is None and len(records)==ne and min(seen)==minid and max(seen)==maxid,"element header mismatch")
        d=max(r[0] for r in records);primary=[r for r in records if r[0]==d]
        kinds={r[1] for r in primary}
        require(d>0 and len(kinds)==1 and len(primary)<=MAX_CELLS,"unsupported mixed top-dimensional cells","unsupported")
        kind=next(iter(kinds));p=np.asarray(points)
        coord=3 if coordinate_dimension is None else coordinate_dimension
        require(type(coord) is int and d<=coord<=3 and np.all(p[:,coord:]==0),"invalid explicit coordinate dimension")
        mesh=Mesh(p[:,:coord],[[lookup[i] for i in r[3]] for r in primary],kind,unit,point_ids=point_ids,cell_ids=[r[2] for r in primary])
        by_group={}
        for dim,_,eid,ids,tags in records:
            require(dim in (0,d-1,d),"unsupported lower-dimensional feature","unsupported")
            require(dim==d or bool(tags),"untagged lower-dimensional elements cannot be preserved","unsupported")
            member=eid if dim==d else ids[0] if dim==0 else tuple(sorted(ids))
            for tag in tags:by_group.setdefault((dim,tag),set()).add(member)
        groups=[Group(f"gmsh:{dim}:{tag}",names.get((dim,tag),f"physical_{tag}"),dim,tuple(members)) for (dim,tag),members in sorted(by_group.items())]
        return replace(mesh,groups=tuple(groups))
    except (StopIteration,IndexError,TypeError,KeyError,OverflowError,ValueError) as exc:
        if isinstance(exc,MeshError):raise
        raise MeshError("malformed MSH 4.1 section") from exc

def _read_msh22(data,unit,coordinate_dimension=None):
    """Sparse IDs mapped through dictionaries; no max-tag sized allocation."""
    version,s=_msh_sections(data)
    require(version=="2.2" and unit is not None,"MSH 2.2 requires explicit units")
    require(not any(k in s for k in ("NodeData","ElementData","Entities")),"unsupported MSH 2.2 section; no silent loss","unsupported")
    try:
        ids=[];points=[];seen=set()
        for line in s["Nodes"][1:]:
            a=line.split();require(len(a)==4,"invalid MSH node")
            i=int(a[0]);require(0<i<=2**63-1 and i not in seen,"invalid or duplicate node ID")
            seen.add(i);ids.append(i);points.append(tuple(float(v) for v in a[1:]))
        lookup={v:i for i,v in enumerate(ids)}
        kinds={v:k for k,v in MSH_TYPES.items()};kinds[15]="vertex"
        names={}
        if "PhysicalNames" in s:
            lines=s["PhysicalNames"];require(int(lines[0])==len(lines)-1,"physical names count mismatch")
            for line in lines[1:]:
                d,t,n=line.split(maxsplit=2);key=(int(d),int(t))
                require(0<=key[0]<=3 and key[1]>0 and key not in names and len(n)>=2 and n[0]==n[-1]=='"',"invalid physical name")
                names[key]=n[1:-1]
        rows=[];seen=set()
        for line in s["Elements"][1:]:
            a=list(map(int,line.split()));require(len(a)>=3,"short MSH element")
            eid,typ,nt=a[:3];require(0<eid<=2**63-1 and eid not in seen,"invalid or duplicate element ID")
            require(typ in kinds,"unsupported MSH element type","unsupported")
            kind=kinds[typ];d=0 if kind=="vertex" else DIM[kind];arity=1 if kind=="vertex" else ARITY[kind]
            require(0<=nt<=2 and len(a)==3+nt+arity,"unsupported MSH tags or invalid connectivity","unsupported")
            tag=a[3] if nt else 0;verts=tuple(a[3+nt:])
            require(tag>=0 and all(v in lookup for v in verts),"invalid physical tag or node reference")
            seen.add(eid);rows.append((d,kind,eid,verts,tag))
        dim=max(r[0] for r in rows);primary=[r for r in rows if r[0]==dim]
        require(dim>0 and len({r[1] for r in primary})==1,"mixed top-dimensional cells unsupported","unsupported")
        p=np.asarray(points);coord=3 if coordinate_dimension is None else coordinate_dimension
        require(type(coord) is int and dim<=coord<=3 and np.all(p[:,coord:]==0),"invalid explicit coordinate dimension")
        mesh=Mesh(p[:,:coord],[[lookup[v] for v in r[3]] for r in primary],primary[0][1],unit,point_ids=ids,cell_ids=[r[2] for r in primary])
        by_group={}
        for d,kind,eid,verts,tag in rows:
            require(d in (0,dim-1,dim),"unsupported feature dimension","unsupported")
            require(d==dim or tag>0,"untagged lower-dimensional elements cannot be preserved","unsupported")
            if tag:
                member=eid if d==dim else verts[0] if d==0 else tuple(sorted(verts))
                by_group.setdefault((d,tag),set()).add(member)
        return replace(mesh,groups=tuple(Group(f"gmsh:{d}:{t}",names.get((d,t),f"physical_{t}"),d,tuple(m)) for (d,t),m in sorted(by_group.items())))
    except (ValueError,TypeError,KeyError,IndexError,OverflowError) as exc:
        if isinstance(exc,MeshError):raise
        raise MeshError("invalid MSH 2.2 data") from exc

def _meshio_read(data,fmt,unit,coordinate_dimension=None):
    if fmt=="vtu":_validate_vtu(data);backend="vtu";suffix=".vtu"
    else:
        version,_=_msh_sections(data)
        if version=="4.1":return _read_msh41(data,unit,coordinate_dimension)
        return _read_msh22(data,unit,coordinate_dimension)
    meshio=_meshio()
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/("input"+suffix);path.write_bytes(data)
        try:m=meshio.read(path,file_format=backend)
        except Exception as exc:raise MeshError("meshio rejected admitted input: "+str(exc)) from exc
    require(0<len(m.points)<=limits()[0],"point budget","resource_limit")
    require(all(b.type in REVERSE or b.type=="vertex" for b in m.cells),"unsupported cell type","unsupported")
    dims=[0 if b.type=="vertex" else DIM[REVERSE[b.type]] for b in m.cells]
    require(bool(dims) and max(dims)>0,"no admitted cells")
    d=max(dims)
    primary=[i for i,k in enumerate(dims) if k==d]
    kinds={m.cells[i].type for i in primary}
    require(len(kinds)==1,"mixed top-dimensional types unsupported","unsupported")
    kind=REVERSE[next(iter(kinds))]
    operation_budget(len(m.points),sum(len(m.cells[i].data) for i in primary))
    cells=np.concatenate([m.cells[i].data for i in primary],axis=0)
    points=np.asarray(m.points)
    require(np.isfinite(points).all(),"nonfinite meshio coordinates")
    if coordinate_dimension is None:coordinate_dimension=points.shape[1]
    require(type(coordinate_dimension) is int and d<=coordinate_dimension<=points.shape[1] and np.all(points[:,coordinate_dimension:]==0),"invalid explicit coordinate dimension")
    points=points[:,:coordinate_dimension]
    # Do not silently drop nonzero components or infer physical units.
    require(unit is not None,"external mesh has no authoritative units; specify unit")
    point_ids=np.asarray(m.point_data.get("aether_point_id",np.arange(len(points))))
    cell_id_blocks=m.cell_data.get("aether_cell_id")
    cell_ids=np.concatenate([cell_id_blocks[i] for i in primary]) if cell_id_blocks is not None else np.arange(len(cells))
    core=Mesh(points,cells,kind,unit,point_ids=point_ids,cell_ids=cell_ids)
    groups=[];fields=[]
    physical=m.cell_data.get("gmsh:physical")
    if physical is not None:
        names={(int(v[1]),int(v[0])):k for k,v in m.field_data.items() if len(v)==2}
        by_group={};offset=0
        for bi,block in enumerate(m.cells):
            dim=dims[bi]
            require(dim in (0,d-1,d),"unsupported feature dimension","unsupported")
            for j,(row,tag) in enumerate(zip(block.data,physical[bi])):
                tag=int(tag)
                if tag<=0:continue
                if dim==d:member=int(core.cell_ids[offset+j])
                elif dim==0:member=int(core.point_ids[row[0]])
                else:member=tuple(sorted(int(core.point_ids[k]) for k in row))
                by_group.setdefault((dim,tag),set()).add(member)
            if dim==d:offset+=len(block.data)
        groups=[Group(f"gmsh:{dim}:{tag}",names.get((dim,tag),f"physical_{tag}"),dim,tuple(members)) for (dim,tag),members in sorted(by_group.items())]
    else:
        require(all(k==d for k in dims),"untagged lower-dimensional cells unsupported","unsupported")
    for name,value in m.point_data.items():
        if name.startswith("gmsh:") or name=="aether_point_id":continue
        a=np.asarray(value)
        if a.dtype.kind not in "iuf":raise MeshError("unsupported point data dtype","unsupported")
        fields.append(Field(name,"point",tuple(a.tolist()),semantics="unknown"))
    for name,blocks in m.cell_data.items():
        if name.startswith("gmsh:") or name=="aether_cell_id":continue
        a=np.concatenate([blocks[i] for i in primary])
        if a.dtype.kind not in "iuf":raise MeshError("unsupported cell data dtype","unsupported")
        fields.append(Field(name,"cell",tuple(a.tolist()),semantics="unknown"))
    return replace(core,groups=tuple(groups),fields=tuple(fields))

def _native_tags(mesh):
    # Unique positive native tags per group; first tag used in MSH 2.2.
    tags={g.id:i+1 for i,g in enumerate(mesh.groups)}
    entries={}
    for g in mesh.groups:
        for member in g.members:entries.setdefault((g.dimension,member),[]).append(tags[g.id])
    return tags,entries

def _msh_write(mesh,fmt):
    tags,entries=_native_tags(mesh);d=mesh.dimension
    records=[]
    for cid,row in zip(mesh.cell_ids,mesh.cells):
        records.append((d,MSH_TYPES[mesh.cell_type],tuple(int(i)+1 for i in row),tuple(entries.get((d,int(cid)),()))))
    id_to_index={int(i):j+1 for j,i in enumerate(mesh.point_ids)}
    incidence=oriented_incidence(mesh)
    for (dim,member),ts in sorted(entries.items(),key=lambda item:(item[0][0],str(item[0][1]))):
        if dim==d:continue
        if dim==0:row=(id_to_index[member],);typ=15
        else:
            row=tuple(id_to_index[i] for i in incidence[member][0][1])
            typ={2:1,3:2,4:3}[len(row)]
        records.append((dim,typ,row,tuple(ts)))
    names=[]
    for g in mesh.groups:
        require(all(32<=ord(c)<127 and c not in '"\\' for c in g.name),"MSH physical names require printable ASCII without quotes","unsupported")
        names.append(f'{g.dimension} {tags[g.id]} "{g.name}"')
    header=["$MeshFormat","2.2 0 8" if fmt=="gmsh22" else "4.1 0 8","$EndMeshFormat"]
    if names:header+=["$PhysicalNames",str(len(names)),*names,"$EndPhysicalNames"]
    p=_padded(mesh)
    if fmt=="gmsh22":
        out=header+["$Nodes",str(len(p))]
        out.extend(f"{i+1} "+" ".join(format(float(v),".17g") for v in row) for i,row in enumerate(p))
        out+=["$EndNodes","$Elements",str(len(records))]
        for i,(dim,typ,row,ts) in enumerate(records,1):
            tag=ts[0] if ts else 0
            out.append(f"{i} {typ} 2 {tag} {tag or 1} "+" ".join(map(str,row)))
        return ("\n".join(out+["$EndElements",""])).encode("ascii")
    # Entity per (dimension, physical-tag set), no CAD boundary claims.
    keys=sorted({(dim,ts) for dim,typ,row,ts in records})
    entities={k:i+1 for i,k in enumerate(keys)}
    by_entity={k:[] for k in keys}
    for record in records:by_entity[(record[0],record[3])].append(record)
    counts=[sum(k[0]==dim for k in keys) for dim in range(4)]
    out=header+["$Entities"," ".join(map(str,counts))]
    for k in keys:
        dim,ts=k;node_ids={i for _,_,row,_ in by_entity[k] for i in row}
        xyz=p[[i-1 for i in sorted(node_ids)]]
        lo=xyz.min(axis=0);hi=xyz.max(axis=0)
        coords=lo if dim==0 else np.r_[lo,hi]
        if dim==0:require(len(node_ids)==1,"MSH 4.1 point entity with multiple nodes unsupported","unsupported")
        out.append(f"{entities[k]} "+" ".join(format(float(v),".17g") for v in coords)+f" {len(ts)}"+(" "+" ".join(map(str,ts)) if ts else "")+(" 0" if dim else ""))
    out+=["$EndEntities","$Nodes",f"1 {len(p)} 1 {len(p)}"]
    owner=next(k for k in keys if k[0]==d)
    out+=[f"{d} {entities[owner]} 0 {len(p)}"]
    out.extend(str(i+1) for i in range(len(p)))
    out.extend(" ".join(format(float(v),".17g") for v in row) for row in p)
    out+=["$EndNodes"]
    blocks=[]
    for k in keys:
        for typ in sorted({r[1] for r in by_entity[k]}):blocks.append((k,typ,[r for r in by_entity[k] if r[1]==typ]))
    out+=["$Elements",f"{len(blocks)} {len(records)} 1 {len(records)}"]
    eid=1
    for k,typ,rows in blocks:
        out.append(f"{k[0]} {entities[k]} {typ} {len(rows)}")
        for _,_,row,_ in rows:
            out.append(str(eid)+" "+" ".join(map(str,row)));eid+=1
    return ("\n".join(out+["$EndElements",""])).encode("ascii")

def _stl_write(mesh):
    require(mesh.cell_type=="tri3" and mesh.points.shape[1]==3,"STL requires explicit triangle surface","unsupported")
    out=["solid aethermesh"]
    for row in mesh.cells:
        p=mesh.points[row];cross=np.cross(p[1]-p[0],p[2]-p[0]);norm=np.linalg.norm(cross)
        require(np.isfinite(norm) and norm>0,"invalid STL triangle","topology_failure")
        out.append("  facet normal "+" ".join(format(float(x),".17g") for x in cross/norm))
        out.append("    outer loop")
        out.extend("      vertex "+" ".join(format(float(x),".17g") for x in pt) for pt in p)
        out+=["    endloop","  endfacet"]
    return ("\n".join(out+["endsolid aethermesh",""])).encode("ascii")

def write_mesh(mesh,path,loss_policy="reject",fmt=None):
    fmt=_format(path,fmt);path=Path(path)
    require(loss_policy in ("reject","sidecar","allow"),"invalid loss policy")
    require(validate(mesh)["status"]=="ok","mesh fails local validation","quality_rejected")
    if fmt=="canonical":atomic_write(path,mesh.encode());return {"format":fmt,"mesh_hash":mesh.digest,"losses":[]}
    losses=["native format does not encode complete AetherMesh units, frame, group/field semantics, masks and stable identity"]
    if fmt=="stl":losses.append("STL has no vertex identity or group/field metadata")
    if fmt=="gmsh22" and any(len(v)>1 for v in _native_tags(mesh)[1].values()):losses.append("MSH 2.2 stores only one physical tag per element")
    if fmt=="vtu":
        meshio=_meshio()
        pd={"aether_point_id":mesh.point_ids};cd={"aether_cell_id":[mesh.cell_ids]}
        for f in mesh.fields:
            a=np.asarray(f.values)
            if a.dtype.kind in "iuf" and f.association=="point" and f.name not in pd:pd[f.name]=a
            if a.dtype.kind in "iuf" and f.association=="cell" and f.name not in cd:cd[f.name]=[a]
        with tempfile.TemporaryDirectory() as d:
            temp=Path(d)/"mesh.vtu"
            meshio.write(temp,meshio.Mesh(_padded(mesh),[(TYPES[mesh.cell_type],mesh.cells)],point_data=pd,cell_data=cd),file_format="vtu",binary=False)
            data=bounded_read(temp)
            # meshio's ASCII formatter may round binary64 values. Preserve
            # exact round-trip values using the original arrays, not parsed text.
            root=ET.fromstring(data);piece=root.find("./UnstructuredGrid/Piece")
            def exact(array,values):
                a=np.asarray(values)
                if a.dtype.kind=="f":array.text="\n"+" ".join(format(float(v),".17g") for v in a.flat)+"\n"
            exact(piece.find("./Points/DataArray"),_padded(mesh))
            for a in piece.findall("./PointData/DataArray"):exact(a,pd[a.get("Name")])
            for a in piece.findall("./CellData/DataArray"):exact(a,cd[a.get("Name")][0])
            data=ET.tostring(root,encoding="utf-8",xml_declaration=True);_validate_vtu(data)
    elif fmt in ("gmsh22","gmsh41"):
        data=_msh_write(mesh,fmt);_msh_sections(data)
    else:data=_stl_write(mesh)
    # Reject native-only loss by default; sidecar makes the package lossless.
    sidecar={"schema":1,"format":fmt,"external_sha256":sha(data),"mesh_sha256":mesh.digest,"mesh":mesh.to_dict(),"native_losses":losses}
    encoded=json_bytes(sidecar)
    require(len(data)<=MAX_BYTES and len(encoded)<=MAX_BYTES,"exchange size budget","resource_limit")
    if loss_policy=="allow":
        require(not _sidecar(path).exists(),"existing sidecar would become stale; choose a fresh target","conflict")
        atomic_write(path,data)
    else:
        # The sidecar is published last; hash binding detects interrupted/mismatched pairs.
        atomic_write(path,data);atomic_write(_sidecar(path),encoded)
    return {"format":fmt,"mesh_hash":mesh.digest,"external_sha256":sha(data),"losses":losses,"sidecar":loss_policy!="allow"}

def read_mesh(path,unit=None,fmt=None,coordinate_dimension=None,stl_vertex_policy="facet-local"):
    path=Path(path);fmt=_format(path,fmt);data=bounded_read(path)
    if fmt=="canonical":return Mesh.decode(data)
    side=_sidecar(path)
    if side.exists():
        manifest=strict_json(bounded_read(side))
        require(isinstance(manifest,dict) and set(manifest)=={"schema","format","external_sha256","mesh_sha256","mesh","native_losses"} and manifest["schema"]==1,"unsupported sidecar schema")
        require(manifest["external_sha256"]==sha(data),"sidecar external hash mismatch","io_failure")
        actual_fmt=manifest["format"]
        require(actual_fmt==fmt or fmt=="gmsh22" and actual_fmt=="gmsh41","sidecar format mismatch")
        original=Mesh.decode(json_bytes(manifest["mesh"]))
        require(original.digest==manifest["mesh_sha256"],"sidecar mesh hash mismatch","io_failure")
        require(unit is None or unit==original.unit,"sidecar unit conflict")
        parsed=_read_stl(data,original.unit,"facet-local") if actual_fmt=="stl" else _meshio_read(data,actual_fmt,original.unit,original.points.shape[1])
        require(parsed.cell_type==original.cell_type and _cell_signature(parsed)==_cell_signature(original),"sidecar/external geometry mismatch","io_failure")
        return original
    return _read_stl(data,unit,stl_vertex_policy) if fmt=="stl" else _meshio_read(data,fmt,unit,coordinate_dimension)

def extract_surface(mesh):
    require(mesh.cell_type=="tet4","explicit tetra surface extraction only","unsupported")
    require(not mesh.fields,"surface field transfer unsupported","unsupported")
    require(validate(mesh)["status"]=="ok","invalid surface extraction input","topology_failure")
    incidence=oriented_incidence(mesh);boundary=[(key,entries[0][1]) for key,entries in sorted(incidence.items()) if len(entries)==1]
    rows=[row for key,row in boundary]
    used=sorted({i for row in rows for i in row});lookup={i:j for j,i in enumerate(used)};old={int(i):j for j,i in enumerate(mesh.point_ids)}
    face_ids={key:i for i,(key,row) in enumerate(boundary)}
    groups=[]
    for g in mesh.groups:
        if g.dimension==2:
            require(set(g.members)<=set(face_ids),"surface extraction cannot represent interior face groups","unsupported")
            groups.append(replace(g,members=tuple(face_ids[k] for k in g.members)))
        elif g.dimension==0:
            require(set(g.members)<=set(used),"surface extraction cannot represent interior point groups","unsupported")
            groups.append(g)
        else:raise MeshError("surface extraction cannot preserve group dimension","unsupported")
    return Mesh(mesh.points[[old[i] for i in used]],[[lookup[i] for i in row] for row in rows],"tri3",mesh.unit,mesh.frame,point_ids=used,groups=groups)
