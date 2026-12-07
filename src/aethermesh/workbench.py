"""Loopback-only local scientific workstation; no external assets or arbitrary paths."""
import json
import secrets
import tempfile
from pathlib import Path
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from urllib.parse import urlsplit, parse_qs
from .contracts import MeshError, require, json_bytes, strict_json
from .operations import OperationPlan
from .projects import Project
from .jobs import JobManager
from .gallery import examples
from .registry import doctor
from .visualization import view_data

MAX_REQUEST=16*1024**2
CSP="default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"

def create_server(root,host="127.0.0.1",port=8765):
    require(host=="127.0.0.1","workbench binds IPv4 loopback only")
    project=Project(root);jobs=JobManager(project);token=secrets.token_urlsafe(32)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,format,*args):pass
        def _send(self,status,body,mime="application/json; charset=utf-8",filename=None):
            self.send_response(status);self.send_header("Content-Type",mime);self.send_header("Content-Length",str(len(body)))
            self.send_header("Cache-Control","no-store");self.send_header("Content-Security-Policy",CSP)
            self.send_header("X-Content-Type-Options","nosniff");self.send_header("Referrer-Policy","no-referrer")
            if filename:self.send_header("Content-Disposition",'attachment; filename="'+filename+'"')
            self.end_headers();self.wfile.write(body)
        def _json(self,data,status=200):self._send(status,json_bytes(data))
        def _host(self):
            expected="127.0.0.1:"+str(self.server.server_address[1])
            require(self.headers.get("Host")==expected,"invalid host")
            origin=self.headers.get("Origin")
            require(origin is None or origin=="http://"+expected,"invalid origin")
        def _body(self):
            self._host();require(self.headers.get("Origin")=="http://127.0.0.1:"+str(self.server.server_address[1]),"origin required")
            require(secrets.compare_digest(self.headers.get("X-Aether-Token",""),token),"invalid CSRF token")
            require(self.headers.get("Content-Type","").split(";")[0]=="application/json","JSON required")
            n=int(self.headers.get("Content-Length","-1"));require(0<=n<=MAX_REQUEST,"request body budget","resource_limit")
            data=self.rfile.read(n);require(len(data)==n,"truncated request")
            return strict_json(data)
        def _error(self,exc):
            status=exc.status if isinstance(exc,MeshError) else "invalid_input"
            self._json({"status":status,"diagnostics":[str(exc)]},409 if status=="conflict" else 413 if status=="resource_limit" else 400)
        def do_GET(self):
            try:
                self._host();url=urlsplit(self.path);path=url.path
                assets={"/":"index.html","/app.js":"app.js","/style.css":"style.css"}
                if path in assets:
                    name=assets[path];mime={"index.html":"text/html","app.js":"text/javascript","style.css":"text/css"}[name]
                    return self._send(200,files("aethermesh").joinpath("static",name).read_bytes(),mime+"; charset=utf-8")
                if path=="/api/state":
                    head=project.head
                    view=view_data(project.load(head)) if head else None
                    if view:
                        # Browser JSON cannot exactly represent all int64 IDs.
                        view["point_ids"]=[str(i) for i in view["point_ids"]]
                        view["invalid_point_ids"]=[str(i) for i in view["invalid_point_ids"]]
                        for item in view["primitives"]:item["cell_id"]=str(item["cell_id"])
                    return self._json({"csrf":token,"head":head,"view":view,"history":project.history(),"gallery":examples()})
                if path=="/api/doctor":return self._json(doctor())
                if path=="/api/job":
                    job_id=parse_qs(url.query).get("id",[""])[0];return self._json(jobs.get(job_id))
                if path=="/api/download":
                    return self._send(200,project.load().encode(),"application/octet-stream","mesh.mesh")
                if path=="/api/report":
                    from .reports import report
                    with tempfile.TemporaryDirectory() as d:
                        report(project.load(),d)
                        return self._send(200,(Path(d)/"report.html").read_bytes(),"text/html; charset=utf-8","report.html")
                if path=="/api/bundle":
                    from .bundles import bundle
                    revision=project.revision(project.head);plan=revision["plan"].get("plan")
                    require(isinstance(plan,dict),"current revision has no replayable operation","unsupported")
                    op=OperationPlan(**plan);mesh=project.load(revision["parent"]) if op.input_hash else None
                    with tempfile.TemporaryDirectory() as d:
                        p=Path(d)/"research.zip";bundle(op,p,mesh)
                        return self._send(200,p.read_bytes(),"application/zip","research.zip")
                if path=="/api/metadata":
                    d=project.load().to_dict();return self._json({"groups":d["groups"],"fields":d["fields"]})
                self._json({"status":"unsupported"},404)
            except (MeshError,ValueError,TypeError,KeyError,OSError) as exc:self._error(exc)
        def do_POST(self):
            try:
                data=self._body();path=urlsplit(self.path).path
                if path=="/api/jobs":
                    raw=data["plan"]
                    if raw.get("operation")=="refine":
                        p=raw["parameters"]
                        if p.get("marked") is not None:
                            marked=p["marked"]
                            require(isinstance(marked,list),"marked IDs must be a list")
                            require(all(type(i) is int or isinstance(i,str) and i.isascii() and i.isdecimal() and len(i)<=19 for i in marked),"invalid marked ID")
                            p["marked"]=[int(i) for i in marked]
                    plan=OperationPlan(**raw)
                    return self._json({"id":jobs.submit(plan,data["revision"])},202)
                if path=="/api/cancel":return self._json({"requested":jobs.cancel(data["id"])})
                if path=="/api/undo":
                    require(data["revision"]==project.head,"stale revision","conflict")
                    old=project.load(data["target"])
                    rev=project.save(old,{"operation":"restore","target":data["target"]},data["revision"])
                    return self._json({"head":rev})
                self._json({"status":"unsupported"},404)
            except (MeshError,ValueError,TypeError,KeyError,OSError) as exc:self._error(exc)
    server=ThreadingHTTPServer((host,port),Handler);server.daemon_threads=True
    server.jobs=jobs;server.project=project
    return server

def serve(root,host="127.0.0.1",port=8765):
    server=create_server(root,host,port)
    print("AetherMesh workbench: http://127.0.0.1:"+str(server.server_address[1]),flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close();server.jobs.close()
