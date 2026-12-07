"""Strict version-1 homogeneous mesh contract. IDs are independent of array positions."""
from dataclasses import dataclass, field
import hashlib
import json
import math
import numpy as np

ARITY = {"line2": 2, "tri3": 3, "quad4": 4, "tet4": 4, "hex8": 8}
DIM = {"line2": 1, "tri3": 2, "quad4": 2, "tet4": 3, "hex8": 3}
MAX_POINTS, MAX_CELLS, MAX_BYTES = 500_000, 1_000_000, 128 * 1024**2
UNITS = {"m", "cm", "mm", "um", "km", "in", "ft"}

class MeshError(ValueError):
    def __init__(self, message, status="invalid_input"):
        super().__init__(message)
        self.status = status

def require(condition, message, status="invalid_input"):
    if not condition:
        raise MeshError(message, status)

def int_value(value):
    return isinstance(value, (int, np.integer)) and not isinstance(value, (bool, np.bool_))

def strict_ints(x, shape=None):
    raw = np.asarray(x, dtype=object)
    require(shape is None or raw.shape == shape, "integer shape mismatch")
    require(all(int_value(v) and 0 <= v <= 2**63-1 for v in raw.flat), "expected nonnegative int64")
    return np.asarray(raw, dtype=np.int64)

def json_bytes(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")

def strict_json(data):
    require(len(data) <= MAX_BYTES, "input exceeds byte limit", "resource_limit")
    def unique(pairs):
        result = {}
        for k, v in pairs:
            require(k not in result, "duplicate JSON key: " + k)
            result[k] = v
        return result
    def reject(s):
        raise MeshError("nonfinite JSON value: " + s)
    try:
        return json.loads(data, object_pairs_hook=unique, parse_constant=reject)
    except (ValueError, RecursionError, UnicodeError) as exc:
        if isinstance(exc, MeshError):
            raise
        raise MeshError("invalid JSON") from exc

def fields_exact(obj, keys):
    require(isinstance(obj, dict) and set(obj) == set(keys), "unknown or missing schema fields")

def immutable(a):
    # Own bytes backed by immutable bytes; consumers cannot re-enable writing.
    return np.frombuffer(a.tobytes(order="C"), dtype=a.dtype).reshape(a.shape)

@dataclass(frozen=True)
class Group:
    id: str
    name: str
    dimension: int
    members: tuple
    def __post_init__(self):
        require(isinstance(self.id,str) and bool(self.id) and isinstance(self.name,str) and bool(self.name),"invalid group identity")
        require(int_value(self.dimension) and 0 <= self.dimension <= 3,"invalid group dimension")
        require(isinstance(self.members,(list,tuple)), "invalid group members")
        normalized=[]
        for m in self.members:
            if isinstance(m,(tuple,list)):
                require(len(m)>0 and all(int_value(x) and 0<=x<=2**63-1 for x in m),"invalid facet member")
                require(len(set(m))==len(m),"repeated facet vertex")
                normalized.append(tuple(sorted(int(x) for x in m)))
            else:
                require(int_value(m) and 0<=m<=2**63-1,"invalid group member")
                normalized.append(int(m))
        require(len(set(normalized))==len(normalized),"duplicate group member")
        require(not normalized or all(isinstance(m,tuple)==isinstance(normalized[0],tuple) for m in normalized),"mixed group membership")
        object.__setattr__(self,"members",tuple(sorted(normalized)))

@dataclass(frozen=True)
class Field:
    name: str
    association: str
    values: tuple
    unit: str = "1"
    semantics: str = "unknown"
    mask: tuple | None = None
    interpolation: str = "none"
    @property
    def components(self):return len(self.values[0]) if self.values and isinstance(self.values[0],tuple) else 1
    @property
    def dtype(self):
        values=[x for v in self.values for x in (v if isinstance(v,tuple) else (v,))]
        return "utf8" if any(isinstance(v,str) for v in values) else "float64" if any(isinstance(v,float) for v in values) else "int64"
    def __post_init__(self):
        require(isinstance(self.name,str) and bool(self.name) and isinstance(self.unit,str) and bool(self.unit),"invalid field name/unit")
        require(self.association in ("point","cell","facet"),"invalid field association")
        require(self.semantics in ("intensive","extensive","categorical","unknown"),"invalid field semantics")
        require(self.interpolation in ("none","linear","constant","measure"),"invalid interpolation")
        require(isinstance(self.values,(list,tuple)),"invalid field values")
        shape=None
        values=[]
        for v in self.values:
            row = tuple(v) if isinstance(v,(list,tuple)) else (v,)
            scalar=not isinstance(v,(list,tuple))
            require(bool(row),"empty field vector")
            sh=(scalar,len(row))
            require(shape is None or shape==sh,"ragged field")
            shape=sh
            for x in row:
                require((isinstance(x,str) or int_value(x) or isinstance(x,(float,np.floating)) and math.isfinite(float(x))) and not isinstance(x,bool),"invalid field value")
            require(self.semantics=="categorical" or all(not isinstance(x,str) for x in row),"non-numeric field")
            require(all(not int_value(x) or -2**63<=x<2**63 for x in row),"field integer outside int64")
            row=tuple(int(x) if int_value(x) else float(x) if isinstance(x,np.floating) else x for x in row)
            values.append(row[0] if scalar else row)
        raw_values=[x for v in values for x in (v if isinstance(v,tuple) else (v,))]
        require(not any(isinstance(x,str) for x in raw_values) or all(isinstance(x,str) for x in raw_values),"mixed string/numeric field dtype")
        object.__setattr__(self,"values",tuple(values))
        if self.mask is not None:
            require(len(self.mask)==len(values) and all(type(v) is bool for v in self.mask),"invalid field validity mask")
            object.__setattr__(self,"mask",tuple(self.mask))

@dataclass(frozen=True)
class Mesh:
    points: object
    cells: object
    cell_type: str
    unit: str = "m"
    frame: str = "cartesian"
    point_ids: object = None
    cell_ids: object = None
    groups: tuple = ()
    fields: tuple = ()
    schema_version: int = 1

    def __post_init__(self):
        require(type(self.schema_version) is int and self.schema_version == 1, "unsupported mesh schema", "unsupported")
        require(isinstance(self.cell_type,str) and self.cell_type in ARITY, "unsupported cell type", "unsupported")
        require(isinstance(self.unit,str) and self.unit in UNITS and isinstance(self.frame,str) and bool(self.frame),"invalid physical units/frame")
        require(isinstance(self.points,(list,tuple,np.ndarray)) and isinstance(self.cells,(list,tuple,np.ndarray)),"invalid array types")
        require(isinstance(self.groups,(list,tuple)) and isinstance(self.fields,(list,tuple)),"invalid metadata sequence")
        require(all(isinstance(g,Group) for g in self.groups),"invalid groups")
        require(len(self.points)<=MAX_POINTS and len(self.cells)<=MAX_CELLS,"mesh exceeds budget","resource_limit")
        raw=np.asarray(self.points,dtype=object)
        require(raw.ndim==2 and DIM[self.cell_type]<=raw.shape[1]<=3 and len(raw)>0,"invalid coordinate shape")
        require(all(isinstance(x,(int,float,np.integer,np.floating)) and not isinstance(x,(bool,np.bool_)) for x in raw.flat),"non-numeric coordinates")
        try:
            p=np.asarray(raw,dtype="<f8")
        except (OverflowError,ValueError) as exc:
            raise MeshError("coordinates not representable") from exc
        require(np.isfinite(p).all(),"nonfinite geometry")
        p[p==0]=0
        c=strict_ints(self.cells)
        require(c.ndim==2 and c.shape[1]==ARITY[self.cell_type] and len(c)>0,"invalid cell shape")
        require(np.all(c<len(p)),"connectivity index out of bounds")
        pi=strict_ints(np.arange(len(p)) if self.point_ids is None else self.point_ids,(len(p),))
        ci=strict_ints(np.arange(len(c)) if self.cell_ids is None else self.cell_ids,(len(c),))
        require(len(set(pi))==len(pi) and len(set(ci))==len(ci),"duplicate stable IDs")
        require(all(isinstance(g,Group) for g in self.groups),"invalid groups")
        require(len({g.id for g in self.groups})==len(self.groups),"duplicate group IDs")
        facets=facet_keys(self.cell_type,pi[c]) if any(g.dimension==DIM[self.cell_type]-1 and g.dimension>0 for g in self.groups) or any(isinstance(f,Field) and f.association=="facet" for f in self.fields) else set()
        for g in self.groups:
            require(g.dimension<=DIM[self.cell_type],"group dimension exceeds topology")
            if g.dimension==DIM[self.cell_type]:
                allowed=set(ci.tolist())
            elif g.dimension==0:
                allowed=set(pi.tolist())
            elif g.dimension==DIM[self.cell_type]-1:
                allowed=facets
            else:
                raise MeshError("unsupported group association","unsupported")
            require(all(m in allowed for m in g.members),"unknown group member")
        require(all(isinstance(f,Field) for f in self.fields),"invalid fields")
        require(len({(f.association,f.name) for f in self.fields})==len(self.fields),"duplicate field")
        sizes={"point":len(p),"cell":len(c),"facet":len(facets)}
        for f in self.fields:
            require(len(f.values)==sizes[f.association],"field length mismatch")
        object.__setattr__(self,"points",immutable(p))
        object.__setattr__(self,"cells",immutable(c.astype("<i8")))
        object.__setattr__(self,"point_ids",immutable(pi.astype("<i8")))
        object.__setattr__(self,"cell_ids",immutable(ci.astype("<i8")))
        object.__setattr__(self,"groups",tuple(sorted(self.groups,key=lambda g:g.id)))
        object.__setattr__(self,"fields",tuple(sorted(self.fields,key=lambda f:(f.association,f.name))))

    @property
    def dimension(self):
        return DIM[self.cell_type]

    def to_dict(self):
        return {"schema_version":1,"points":self.points.tolist(),"cells":self.cells.tolist(),"cell_type":self.cell_type,
                "unit":self.unit,"frame":self.frame,"point_ids":self.point_ids.tolist(),"cell_ids":self.cell_ids.tolist(),
                "groups":[{"id":g.id,"name":g.name,"dimension":g.dimension,"members":g.members} for g in self.groups],
                "fields":[{"name":f.name,"association":f.association,"values":f.values,"unit":f.unit,"semantics":f.semantics,
                           "mask":f.mask,"interpolation":f.interpolation} for f in self.fields]}

    def encode(self):
        raw=json_bytes(self.to_dict());require(len(raw)<=MAX_BYTES,"mesh encoding exceeds logical budget","resource_limit");return raw

    @property
    def digest(self):
        return hashlib.sha256(self.encode()).hexdigest()

    @classmethod
    def decode(cls,data):
        d=strict_json(data)
        fields_exact(d,("schema_version","points","cells","cell_type","unit","frame","point_ids","cell_ids","groups","fields"))
        require(isinstance(d["groups"],list) and isinstance(d["fields"],list),"invalid metadata arrays")
        for g in d["groups"]:
            fields_exact(g,("id","name","dimension","members"))
        for f in d["fields"]:
            fields_exact(f,("name","association","values","unit","semantics","mask","interpolation"))
        d["groups"]=tuple(Group(**g) for g in d["groups"])
        d["fields"]=tuple(Field(**f) for f in d["fields"])
        return cls(**d)

# Oriented local facets. Hex ordering 000,100,110,010,001,101,111,011.
FACETS={"line2":((0,),(1,)),"tri3":((0,1),(1,2),(2,0)),
        "quad4":((0,1),(1,2),(2,3),(3,0)),
        "tet4":((1,2,3),(0,3,2),(0,1,3),(0,2,1)),
        "hex8":((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7))}

def facet_keys(kind, ids):
    if kind=="line2":
        return {int(i) for i in ids.flat}
    return {tuple(sorted(int(row[i]) for i in loc)) for row in ids for loc in FACETS[kind]}
