"""Content addressed immutable revisions; SQLite transaction protects HEAD across processes."""
import hashlib
import os
from pathlib import Path
import sqlite3
import tempfile
from .contracts import Mesh, MeshError, MAX_BYTES, json_bytes, strict_json, require

def digest(data):
    return hashlib.sha256(data).hexdigest()

def atomic_write(path,data):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".stage-",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def bounded_read(path,limit=MAX_BYTES):
    with open(path,"rb") as stream:
        data=stream.read(limit+1)
    require(len(data)<=limit,"artifact too large","resource_limit")
    return data

class Project:
    def __init__(self,root):
        self.root=Path(root).resolve()
        self.root.mkdir(parents=True,exist_ok=True)
        self.db=self.root/"project.sqlite3"
        with sqlite3.connect(self.db) as c:
            c.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            c.execute("CREATE TABLE IF NOT EXISTS revisions (id TEXT PRIMARY KEY, parent TEXT, mesh TEXT NOT NULL, plan BLOB NOT NULL)")
            c.execute("INSERT OR IGNORE INTO meta VALUES ('schema','1')")
            require(c.execute("SELECT value FROM meta WHERE key='schema'").fetchone()[0]=="1","unknown project schema","unsupported")
    def _path(self,key):
        require(isinstance(key,str) and len(key)==64 and all(x in "0123456789abcdef" for x in key),"invalid artifact hash")
        path=self.root/"objects"/key
        require(path.resolve().is_relative_to(self.root),"artifact path escape")
        return path
    def put(self,data):
        require(isinstance(data,bytes) and len(data)<=MAX_BYTES,"artifact too large","resource_limit")
        key=digest(data); p=self._path(key)
        if p.exists():
            require(digest(bounded_read(p))==key,"corrupt existing artifact","io_failure")
        else:
            atomic_write(p,data)
        return key
    def get(self,key):
        data=bounded_read(self._path(key))
        require(digest(data)==key,"artifact integrity failure","io_failure")
        return data
    @property
    def head(self):
        with sqlite3.connect(self.db) as c:
            row=c.execute("SELECT value FROM meta WHERE key='head'").fetchone()
            return row[0] if row else None
    def stage_raw(self,path):
        return self.put(bounded_read(path))
    def save(self,mesh,plan,expected_head):
        require(isinstance(mesh,Mesh),"expected mesh")
        require(isinstance(plan,dict),"revision plan must be an object")
        encoded=json_bytes(plan)
        require(len(encoded)<=MAX_BYTES,"revision plan exceeds byte budget","resource_limit")
        key=self.put(mesh.encode())
        revision=digest(json_bytes({"parent":expected_head,"mesh":key,"plan":plan}))
        with sqlite3.connect(self.db,timeout=10,isolation_level=None) as c:
            c.execute("BEGIN IMMEDIATE")
            row=c.execute("SELECT value FROM meta WHERE key='head'").fetchone()
            actual=row[0] if row else None
            require(actual==expected_head,"stale revision","conflict")
            c.execute("INSERT INTO revisions VALUES (?,?,?,?)",(revision,actual,key,encoded))
            c.execute("INSERT INTO meta VALUES ('head',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(revision,))
            c.execute("COMMIT")
        return revision
    def load(self,revision=None):
        revision=self.head if revision is None else revision
        with sqlite3.connect(self.db) as c:
            row=c.execute("SELECT parent,mesh,plan FROM revisions WHERE id=?",(revision,)).fetchone()
        require(row is not None,"unknown revision")
        require(digest(json_bytes({"parent":row[0],"mesh":row[1],"plan":strict_json(row[2])}))==revision,"revision integrity failure","io_failure")
        return Mesh.decode(self.get(row[1]))

    def history(self,limit=20):
        require(type(limit) is int and 1<=limit<=20,"history limit must be 1..20")
        with sqlite3.connect(self.db) as c:
            rows=c.execute("SELECT id,parent,mesh,plan FROM revisions ORDER BY rowid DESC LIMIT ?",(limit,)).fetchall()
        result=[]
        for rid,parent,mesh,raw in rows:
            plan=strict_json(raw)
            result.append({"id":rid,"parent":parent,"mesh":mesh,"operation":plan.get("operation",plan.get("plan",{}).get("operation","save"))})
        return result

    def revision(self,revision):
        with sqlite3.connect(self.db) as c:
            row=c.execute("SELECT parent,mesh,plan FROM revisions WHERE id=?",(revision,)).fetchone()
        require(row is not None,"unknown revision")
        self.load(revision)
        return {"id":revision,"parent":row[0],"mesh":row[1],"plan":strict_json(row[2])}
