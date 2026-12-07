"""Bounded local worker queue with persisted states and optimistic revision commits."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
import base64
import sqlite3
import threading
import time
import uuid
from .contracts import MeshError, require, json_bytes, strict_json
from .operations import OperationPlan, execute

TERMINAL={"completed","failed","cancelled","interrupted","conflict"}

def _acquire_owner(project):
    path=project.root/".worker.lock"
    require(path.resolve().is_relative_to(project.root),"worker lock path escape")
    stream=path.open("a+b")
    try:
        if path.stat().st_size==0:stream.write(b"0");stream.flush()
        stream.seek(0)
        if os.name=="nt":
            import msvcrt
            msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(stream.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        return stream
    except OSError as exc:
        stream.close()
        raise MeshError("project already has an active worker owner","conflict") from exc

class JobManager:
    def __init__(self,project,max_queue=4):
        require(type(max_queue) is int and 1<=max_queue<=16,"invalid queue limit")
        self.project=project;self.max_queue=max_queue;self.lock=threading.RLock()
        self.owner=_acquire_owner(project)
        self.pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix="aethermesh-worker")
        self.events={}
        with sqlite3.connect(project.db) as c:
            c.execute("CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, payload BLOB NOT NULL)")
            # Recover exact committed revisions by persisted job ID if publication preceded a crash.
            revisions=c.execute("SELECT id,plan FROM revisions").fetchall()
            by_job={}
            for revision,raw in revisions:
                plan=strict_json(raw)
                if isinstance(plan,dict) and plan.get("job_id"):by_job[plan["job_id"]]=revision
            for job_id,raw in c.execute("SELECT id,payload FROM jobs").fetchall():
                job=strict_json(raw)
                if job["state"] not in TERMINAL:
                    job["state"]="completed" if job_id in by_job else "interrupted"
                    job["revision"]=by_job.get(job_id);job["recovered"]=True
                    if job["revision"] is not None:
                        # Recovered publication has authoritative output even if result logging was interrupted.
                        job["output_hash"]=project.load(job["revision"]).digest
                    c.execute("UPDATE jobs SET payload=? WHERE id=?",(json_bytes(job),job_id))
    def _put(self,job):
        with sqlite3.connect(self.project.db) as c:
            c.execute("INSERT INTO jobs VALUES (?,?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload",(job["id"],json_bytes(job)))
    def get(self,job_id):
        with sqlite3.connect(self.project.db) as c:
            row=c.execute("SELECT payload FROM jobs WHERE id=?",(job_id,)).fetchone()
        require(row is not None,"unknown job")
        return strict_json(row[0])
    def submit(self,plan,revision=None):
        require(isinstance(plan,OperationPlan),"expected operation plan")
        with self.lock:
            require(len(self.events)<self.max_queue,"local job queue full","resource_limit")
            head=self.project.head
            require(revision==head and plan.expected_revision==revision,"stale job revision","conflict")
            if plan.input_hash is not None:
                require(head is not None and self.project.load(head).digest==plan.input_hash,"job input hash mismatch","conflict")
            job_id=uuid.uuid4().hex;event=threading.Event()
            job={"id":job_id,"state":"queued","progress":0,"plan":plan.to_dict(),"revision":revision,"submitted":time.time(),"cancellation":"safe checkpoints; heavy library calls may be noninterruptible"}
            self._put(job);self.events[job_id]=event
            self.pool.submit(self._run,job,event)
            return job_id
    def _run(self,job,event):
        try:
            with self.lock:
                if event.is_set():
                    job.update(state="cancelled",progress=0);self._put(job);return
                job.update(state="running",progress=.1);self._put(job)
            plan=OperationPlan(**job["plan"])
            mesh=self.project.load(job["revision"]) if plan.input_hash is not None else None
            if plan.operation=="import":
                for name in ("raw","sidecar"):
                    if plan.parameters.get(name):self.project.put(base64.b64decode(plan.parameters[name],validate=True))
            result=execute(plan,mesh,cancel=event.is_set)
            with self.lock:
                if event.is_set() or result.status=="cancelled":
                    job.update(state="cancelled",progress=1,result=result.to_dict(include_execution=True))
                elif result.status!="ok":
                    job.update(state="failed" if result.status!="conflict" else "conflict",progress=1,result=result.to_dict(include_execution=True))
                else:
                    if result.mesh is not None:
                        rev=self.project.save(result.mesh,{"job_id":job["id"],"plan":plan.to_dict(),"result_hash":result.output_hash},job["revision"])
                        job["revision"]=rev
                    job.update(state="completed",progress=1,result=result.to_dict(include_execution=True))
                self._put(job)
        except Exception as exc:
            with self.lock:
                job.update(state="conflict" if isinstance(exc,MeshError) and exc.status=="conflict" else "failed",progress=1,error=str(exc));self._put(job)
        finally:
            with self.lock:self.events.pop(job["id"],None)
    def cancel(self,job_id):
        with self.lock:
            job=self.get(job_id)
            if job_id in self.events:
                self.events[job_id].set();return True
            return False
    def close(self):
        self.pool.shutdown(wait=True,cancel_futures=False)
        if not self.owner.closed:self.owner.close()
