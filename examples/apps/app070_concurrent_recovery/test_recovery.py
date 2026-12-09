"""APP070 R3: new facade-only witnesses, real Rust fixtures; no legacy test replay."""
import hashlib,json,os,shutil,subprocess,sys,unittest
from pathlib import Path
HERE=Path(__file__).resolve().parent
APPS=HERE.parent
REPO=HERE.parents[2]
FACADE=APPS/"app068_unified_runtime/agent_runtime.py"
sys.path.insert(0,str(APPS/"app023_bounded_concurrent_dag"))
import test_app023 as dag
sys.path.insert(0,str(APPS/"app024_verified_concurrent_resume"))
import test_app024 as resume
sys.path.insert(0,str(APPS/"app025_interrupted_dag_forensics"))
import audit_app025 as forensic
def sha(raw):return hashlib.sha256(raw).hexdigest()
def launch(*args):
    return subprocess.run([sys.executable,"-I","-B","-S",str(FACADE),*map(str,args)],
        cwd=REPO,stdin=subprocess.DEVNULL,capture_output=True,timeout=180)
def flat(d):return [x for k,v in d.items() for x in ("--"+k,str(v))]
def rows(p):return [json.loads(x) for x in p.stdout.splitlines()]
def inventory(path):
    return {p.relative_to(path).as_posix():("DIR" if p.is_dir() else sha(p.read_bytes())) for p in path.rglob("*")}
DAG_FLAGS=("plan","engine","source-root","expected-engine-sha256","expected-source-sha256","grant-output-dir","expected-plan-sha256","max-in-flight")
RESUME_FLAGS=("portable-dir","expected-portable-sha256","restore-root","engine","source-root","expected-engine-sha256","expected-source-sha256","max-in-flight")
AUDIT_FLAGS=("portable-dir","expected-portable-sha256","restore-root","suffix-events","expected-suffix-sha256")
class Dispatcher(unittest.TestCase):
    def denied(self,p,code):
        self.assertEqual(p.returncode,2,(p.stdout,p.stderr))
        self.assertEqual(len(rows(p)),1)
        self.assertEqual(rows(p)[0]["error_code"],code)
        self.assertEqual(rows(p)[0]["publication"],"NOT_STARTED")
    def fake(self):
        return {k:("a"*64 if k.endswith("-sha256") else "2" if k=="max-in-flight" else "placeholder") for k in DAG_FLAGS}
    def test_catalog(self):
        p=launch("recovery-catalog")
        self.assertEqual(p.returncode,0,p.stderr)
        c=rows(p)[0]
        self.assertEqual(c["automatic_retry"],"NONE")
        self.assertEqual(c["fallback"],"NONE")
        self.assertEqual({x["name"]:tuple(x["required_flags"]) for x in c["operations"]},{k:tuple("--"+f for f in v) for k,v in {"concurrent-dag":DAG_FLAGS,"concurrent-resume":RESUME_FLAGS,"audit-interruption":AUDIT_FLAGS}.items()})
    def test_legacy_namespace(self):
        self.denied(launch("concurrent-dag"),"UNKNOWN_OPERATION")
        self.denied(launch("trust","recovery","concurrent-dag"),"UNKNOWN_OPERATION")
        self.denied(launch("trust-lifecycle","recovery","concurrent-dag"),"UNKNOWN_OPERATION")
    def test_native_namespace(self):self.denied(launch("--backend","native","recovery","concurrent-dag"),"NATIVE_RECOVERY_NOT_ADMITTED")
    def test_missing(self):self.denied(launch("recovery","concurrent-dag"),"ARGUMENT_COUNT")
    def test_duplicate(self):
        a=flat(self.fake());a[-2]=a[0];self.denied(launch("recovery","concurrent-dag",*a),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_unknown(self):
        a=self.fake();a["unknown"]=a.pop("plan");self.denied(launch("recovery","concurrent-dag",*flat(a)),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_invalid_pin(self):
        a=self.fake();a["expected-plan-sha256"]="wrong";self.denied(launch("recovery","concurrent-dag",*flat(a)),"INVALID_PIN_FORMAT")
    def test_invalid_workers(self):
        a=self.fake();a["max-in-flight"]="3";self.denied(launch("recovery","concurrent-dag",*flat(a)),"INVALID_CONCURRENCY_BOUND")
class RealRoutes(unittest.TestCase):
    def fixture(self,kind):
        if kind=="dag":f=dag.NativeConcurrentDAG("test_01_three_node_parallel_roots_and_native_join")
        else:f=resume.RealPortableConcurrentResume("test_01_real_parallel_native_checkpoint_resume")
        try:f.setUp()
        except BaseException:
            try:f.tearDown()
            finally:raise
        self.addCleanup(f.tearDown);return f
    def good(self,p):
        self.assertEqual(p.returncode,0,(p.stdout,p.stderr))
        self.assertFalse(p.stderr,p.stderr)
        return rows(p)
    def denied(self,p,code=None):
        self.assertEqual(p.returncode,2,(p.stdout,p.stderr))
        r=rows(p);self.assertEqual(len(r),1)
        self.assertEqual(r[0]["status"],"REJECTED")
        self.assertEqual(r[0]["publication"],"NOT_STARTED")
        if code:self.assertEqual(r[0]["error_code"],code)
    def dag_call(self,f,**changes):
        a=dict(zip(DAG_FLAGS,(f.plan,f.engine,f.source,f.engine_pin,f.source_pin,f.grant,sha(f.plan.read_bytes()),2)))
        a.update(changes);return launch("recovery","concurrent-dag",*flat(a))
    def resume_call(self,f,**changes):
        a=dict(zip(RESUME_FLAGS,(f.bundle,f.outer_pin,f.restored,f.engine,f.source,f.engine_pin,f.source_pin,2)))
        a.update(changes);return launch("recovery","concurrent-resume",*flat(a))
    def suffix(self,f,raw):
        p=f.base/"app070-captured.jsonl";p.write_bytes(raw);return p
    def audit_call(self,f,suffix,root=None,**changes):
        a=dict(zip(AUDIT_FLAGS,(f.bundle,f.outer_pin,root or f.restored,suffix,sha(suffix.read_bytes()))))
        a.update(changes);return launch("recovery","audit-interruption",*flat(a))
    def audit(self,f,suffix,state,root=None,**changes):
        root=root or f.restored
        before=inventory(root),inventory(f.bundle),suffix.read_bytes()
        p=self.audit_call(f,suffix,root,**changes)
        self.assertEqual(p.returncode,3 if state=="UNCERTAIN_BLOCKED" else 0,(p.stdout,p.stderr))
        self.assertFalse(p.stderr,p.stderr)
        r=rows(p);self.assertEqual(len(r),1)
        r=r[0];self.assertEqual(r["status"],state)
        self.assertEqual(r["actual_user_data_files_written"],0)
        self.assertEqual(r["native_rust_processes_started_by_auditor"],0)
        if state=="UNCERTAIN_BLOCKED":self.assertEqual(r["next_action"],"STOP_NO_AUTOMATIC_NATIVE_REPLAY")
        self.assertEqual(before,(inventory(root),inventory(f.bundle),suffix.read_bytes()))
        return r
    def capture(self,f):
        p=self.resume_call(f)
        r=self.good(p);self.assertEqual([x["step"] for x in r],[3,4,5,6])
        self.assertEqual([x["status"] for x in r],["COMMITTED"]*4)
        return p,r
    def test_dag_parity_and_real_receipts(self):
        f=self.fixture("dag")
        a=self.good(self.dag_call(f,**{"max-in-flight":1}))
        other=f.root/"parallel";other.mkdir()
        b=self.good(self.dag_call(f,**{"grant-output-dir":other,"max-in-flight":2}))
        self.assertEqual(a,b);self.assertEqual([r["decision"] for r in b],[1,0,1])
        self.assertEqual([r["step"] for r in b],[1,2,3])
        self.assertTrue(all(r["plan_sha256"]==sha(f.plan.read_bytes()) for r in b))
        self.assertEqual(inventory(f.grant),inventory(other))
        for r in b:dag.concurrent.audit.verify_native_record(r["native_receipt"],r["step"],other)
    def test_dag_skip(self):
        f=self.fixture("dag");f.write([dag.node(73),dag.node(59),dag.node(60,[1,2],"all_approved")])
        r=self.good(self.dag_call(f));self.assertEqual([x["status"] for x in r],["COMMITTED","COMMITTED","SKIPPED"])
        self.assertFalse((f.grant/"job-0003").exists())
    def test_dag_plan_pin(self):
        f=self.fixture("dag");self.denied(self.dag_call(f,**{"expected-plan-sha256":"0"*64}),"PLAN_PIN_MISMATCH");self.assertEqual(list(f.grant.iterdir()),[])
    def test_dag_engine_pin(self):
        f=self.fixture("dag");self.denied(self.dag_call(f,**{"expected-engine-sha256":"0"*64}),"ENGINE_PIN_MISMATCH");self.assertEqual(list(f.grant.iterdir()),[])
    def test_dag_forward_dependency(self):
        f=self.fixture("dag");f.write([dag.node(73,[2],"all_committed"),dag.node(59)])
        self.denied(self.dag_call(f),"DAG_REFERENCE_NOT_PRIOR");self.assertEqual(list(f.grant.iterdir()),[])
    def test_resume_only_missing_suffix(self):
        f=self.fixture("resume");before=inventory(f.restored);bundle=inventory(f.bundle)
        p,r=self.capture(f);after=inventory(f.restored)
        self.assertTrue(all(after[k]==v for k,v in before.items()))
        self.assertEqual(inventory(f.bundle),bundle)
        self.assertEqual([x["decision"] for x in r],[1,0,1,1])
        self.assertEqual(f.full_audit(r)["events_checked"],6)
    def test_resume_wrong_checkpoint_pin(self):
        f=self.fixture("resume");before=inventory(f.restored)
        self.denied(self.resume_call(f,**{"expected-portable-sha256":"0"*64}))
        self.assertEqual(inventory(f.restored),before)
    def test_resume_completed_denied(self):
        f=self.fixture("resume");self.capture(f);before=inventory(f.restored)
        self.denied(self.resume_call(f));self.assertEqual(inventory(f.restored),before)
    def test_forensics_original(self):
        f=self.fixture("resume");s=self.suffix(f,b"")
        self.assertEqual(self.audit(f,s,"ORIGINAL_CHECKPOINT_REUSABLE")["new_verified_events"],0)
    def test_forensics_complete(self):
        f=self.fixture("resume");p,r=self.capture(f);s=self.suffix(f,p.stdout)
        self.assertEqual(self.audit(f,s,"COMPLETE_VERIFIED")["verified_events_total"],6)
    def test_forensics_clean_partial(self):
        f=self.fixture("resume");p,r=self.capture(f)
        partial=f.base/"partial";partial.mkdir()
        resume.app.portable.restore(f.bundle,f.outer_pin,partial)
        shutil.copytree(f.restored/"job-0003",partial/"job-0003")
        s=self.suffix(f,p.stdout.splitlines(keepends=True)[0])
        a=self.audit(f,s,"CLEAN_PREFIX_NEEDS_NEW_CHECKPOINT",partial)
        self.assertEqual(a["next_action"],"SEAL_NEW_CHECKPOINT_BEFORE_ANY_FURTHER_RESUME")
    def test_forensics_orphan(self):
        f=self.fixture("resume");self.capture(f);s=self.suffix(f,b"")
        self.assertEqual(self.audit(f,s,"UNCERTAIN_BLOCKED")["reason"],"ROOT_UNEXPECTED_JOB_OR_FILE")
    def test_forensics_suffix_pin(self):
        f=self.fixture("resume");s=self.suffix(f,b"")
        self.assertEqual(self.audit(f,s,"UNCERTAIN_BLOCKED",**{"expected-suffix-sha256":"0"*64})["reason"],"SUFFIX_EXTERNAL_PIN_MISMATCH")
    def test_forensics_truncated(self):
        f=self.fixture("resume");p,r=self.capture(f);s=self.suffix(f,p.stdout[:-1])
        self.assertEqual(self.audit(f,s,"UNCERTAIN_BLOCKED")["reason"],"SUFFIX_TRUNCATED_OR_UNTERMINATED")
