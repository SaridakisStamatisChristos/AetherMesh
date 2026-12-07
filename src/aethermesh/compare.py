"""Mesh studies compare explicit contracts, not solver accuracy."""
import math
from .contracts import require
from .fields import boundary_manifest, convert_units
from .quality import quality
from .topology import cell_measures

def compare(a,b,convert=False,parents=None):
    require(a.dimension==b.dimension and a.frame==b.frame,"incompatible dimension/frame")
    if a.unit!=b.unit:
        require(convert,"incompatible units; explicit conversion required")
        b=convert_units(b,a.unit)
    qa,qb=quality(a),quality(b)
    ma,mb=math.fsum(cell_measures(a)),math.fsum(cell_measures(b))
    ga={g["id"]:g for g in boundary_manifest(a)["groups"]};gb={g["id"]:g for g in boundary_manifest(b)["groups"]}
    groups={}
    for i in sorted(set(ga)|set(gb)):
        if i not in ga or i not in gb:groups[i]={"status":"unmatched"}
        else:
            require(ga[i]["dimension"]==gb[i]["dimension"],"group dimension mismatch")
            groups[i]={"before":ga[i]["measure"],"after":gb[i]["measure"],"delta":gb[i]["measure"]-ga[i]["measure"]}
    result={"unit":a.unit,"dimension":a.dimension,"before_hash":a.digest,"after_hash":b.digest,"cells":[len(a.cells),len(b.cells)],"points":[len(a.points),len(b.points)],"measure":[ma,mb],"measure_delta":mb-ma,"groups":groups,
            "quality_before":qa["aggregate"],"quality_after":qb["aggregate"],"quality_metrics":[qa["metric"],qb["metric"]],"correspondence":"none","pde_error_claim":False}
    if parents is not None:
        source=set(map(int,a.cell_ids));target=set(map(int,b.cell_ids))
        require(set(parents)==target and set(parents.values())==source,"invalid parent correspondence")
        counts={i:0 for i in source}
        for v in parents.values():counts[v]+=1
        result.update(correspondence="explicit parent map",children_per_parent=counts)
    elif a.digest==b.digest:result["correspondence"]="identical semantic hash"
    return result
