"""Offline scientific report artifacts derived from authoritative mesh data."""
import base64,csv,html,io,math,hashlib
from pathlib import Path
from .contracts import json_bytes, MeshError
from .projects import atomic_write
from .validate import validate
from .quality import quality
from .fields import boundary_manifest
from .visualization import view_data

def _figure(view, histogram, fmt):
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.collections import LineCollection, PolyCollection
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection, Line3DCollection
    import numpy as np
    fig=Figure(figsize=(8,5),dpi=120,layout="constrained")
    FigureCanvasAgg(fig)
    if histogram:
        ax=fig.add_subplot()
        h=view["quality"].get("histogram")
        if h:ax.bar(h["edges"][:-1],h["counts"],width=np.diff(h["edges"]),align="edge",edgecolor="white")
        ax.set(xlabel=view["quality_metric"],ylabel="Cell count",title="Quality distribution — full mesh")
    else:
        p=np.asarray(view["points"]); three=view["coordinate_dimension"]==3
        ax=fig.add_subplot(projection="3d" if three else None)
        if p.size:
            if p.shape[1]==1:p=np.column_stack([p,np.zeros(len(p))])
            nodes=[p[r["nodes"]] for r in view["primitives"]]
            colors=["#d62728" if r["invalid"] else "#73b5ce" for r in view["primitives"]]
            polygons=[i for i,n in enumerate(nodes) if len(n)>=3]; lines=[i for i,n in enumerate(nodes) if len(n)==2]
            if three:
                if polygons:ax.add_collection3d(Poly3DCollection([nodes[i] for i in polygons],facecolors=[colors[i] for i in polygons],edgecolors="#24475b",linewidths=.5,alpha=.8))
                if lines:ax.add_collection3d(Line3DCollection([nodes[i] for i in lines],colors=[colors[i] for i in lines]))
                ax.auto_scale_xyz(*p.T);ax.set_zlabel("z ["+view["unit"]+"]")
                ax.set_box_aspect(np.maximum(np.ptp(p,axis=0),1e-12))
            else:
                if polygons:ax.add_collection(PolyCollection([nodes[i] for i in polygons],facecolors=[colors[i] for i in polygons],edgecolors="#24475b",linewidths=.5))
                if lines:ax.add_collection(LineCollection([nodes[i] for i in lines],colors=[colors[i] for i in lines]))
                ax.autoscale();ax.set_aspect("equal",adjustable="box")
        ax.set(xlabel="x ["+view["unit"]+"]",ylabel="y ["+view["unit"]+"]",title="Mesh view"+(" — display decimated" if view["decimated"] else ""))
    b=io.BytesIO();fig.savefig(b,format=fmt);return b.getvalue()

def report(mesh,directory):
    out=Path(directory);out.mkdir(parents=True,exist_ok=True)
    validation=validate(mesh)
    try:q=quality(mesh)
    except MeshError as exc:q={"metric":"unavailable","rows":[],"aggregate":{},"diagnostic":str(exc)}
    try:groups=boundary_manifest(mesh)
    except MeshError as exc:groups={"groups":[],"diagnostic":str(exc)}
    v=view_data(mesh)
    data={"schema":1,"mesh_hash":mesh.digest,"cell_type":mesh.cell_type,"unit":mesh.unit,"dimension":mesh.dimension,"validation":validation,
          "quality":q,"boundary":groups,"view":v,"metric_definitions":{"mean_ratio":"1 for equilateral triangle or regular tetrahedron; lower is worse","minimum_scaled_jacobian":"Minimum sampled normalized determinant; not a global certificate for warped cells","normalized_length_quality":"1 for positive length, 0 otherwise"},
          "certification":"diagnostic report; not solver certification"}
    artifacts={"report.json":json_bytes(data)}
    cols=sorted(set().union(*(r.keys() for r in q["rows"]))) if q["rows"] else ["id","measure","invalid"]
    b=io.StringIO(newline="");w=csv.DictWriter(b,fieldnames=cols);w.writeheader();w.writerows(q["rows"]);artifacts["quality.csv"]=b.getvalue().encode()
    for name,hist in (("mesh",False),("histogram",True)):
        for fmt in ("png","svg"):artifacts[name+"."+fmt]=_figure(v,hist,fmt)
    esc=lambda x:html.escape(str(x))
    table=lambda rows,keys:"<table><thead><tr>"+ "".join("<th scope='col'>"+esc(k)+"</th>" for k in keys)+"</tr></thead><tbody>"+"".join("<tr>"+"".join("<td>"+esc(r.get(k,""))+"</td>" for k in keys)+"</tr>" for r in rows)+"</tbody></table>"
    pics="".join("<figure><img alt='"+n+" plot' src='data:image/png;base64,"+base64.b64encode(artifacts[n+".png"]).decode()+"'></figure>" for n in ("mesh","histogram"))
    doc="<!doctype html><html lang='en'><meta charset='utf-8'><title>AetherMesh report</title><style>body{font:16px system-ui;max-width:1100px;margin:auto;padding:2rem;color:#203040}img{max-width:100%}td,th{padding:.4rem;border-bottom:1px solid #ccc}table{border-collapse:collapse}code{overflow-wrap:anywhere}</style><h1>AetherMesh scientific report</h1><p>Validation: <strong>"+esc(validation["status"])+"</strong> — diagnostic only, not solver certification.</p><p>Mesh SHA-256: <code>"+mesh.digest+"</code></p><p>Units: "+esc(mesh.unit)+"; measure dimension: "+str(mesh.dimension)+"; cell count: "+str(len(mesh.cells))+"</p>"+pics+"<h2>Metric definitions</h2>"+table([{"metric":k,"definition":v} for k,v in data["metric_definitions"].items()],["metric","definition"])+"<h2>Boundary groups</h2>"+table(groups["groups"],["id","name","dimension","measure"])+"<h2>Validation diagnostics</h2><pre>"+esc(json_bytes(validation).decode())+"</pre><h2>Quality data (first 200 rows; complete CSV and JSON accompany report)</h2>"+table(q["rows"][:200],cols)+"</html>"
    artifacts["report.html"]=doc.encode()
    for name,raw in artifacts.items():atomic_write(out/name,raw)
    manifest={"schema":1,"mesh_hash":mesh.digest,"status":validation["status"],"artifacts":{k:{"sha256":hashlib.sha256(v).hexdigest(),"bytes":len(v)} for k,v in artifacts.items()}}
    atomic_write(out/"manifest.json",json_bytes(manifest));return manifest

def regenerate_plots(report_json,directory):
    """Regenerate figures from exported numeric view; no mesh recomputation."""
    from .projects import bounded_read
    from .contracts import strict_json,require
    data=strict_json(bounded_read(report_json))
    require(data.get("schema")==1 and isinstance(data.get("view"),dict),"unsupported report schema")
    out=Path(directory);out.mkdir(parents=True,exist_ok=True)
    view=data["view"];artifacts={}
    for name,hist in (("mesh",False),("histogram",True)):
        for fmt in ("png","svg"):
            raw=_figure(view,hist,fmt);filename=name+"."+fmt
            atomic_write(out/filename,raw);artifacts[filename]=hashlib.sha256(raw).hexdigest()
    return {"mesh_hash":data["mesh_hash"],"artifacts":artifacts,"scope":"numeric-data regeneration; pixel identity not promised"}
