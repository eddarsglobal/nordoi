"""APP071 R3 new facade witnesses. Only this test suite is executed."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import unittest

HERE=Path(__file__).resolve().parent
APPS=HERE.parent
REPO=HERE.parents[2]
FACADE=APPS/"app068_unified_runtime/agent_runtime.py"
sys.path.insert(0,str(APPS/"app025_interrupted_dag_forensics"))
import test_app025 as fixture
sys.path.insert(0,str(APPS/"app028_local_exclusive_resume"))
import exclusive_app028 as exclusive
RECON=("portable-dir","expected-portable-sha256","restore-root","suffix-events","expected-suffix-sha256","destination")
RUN=("old","old-pin","root","suffix","suffix-pin","new","new-pin","engine","engine-pin","source","source-pin","workers","consent")
AUDIT=("old","root","suffix","new","old-pin","suffix-pin","new-pin","engine-pin","source-pin","final-suffix-pin")
CONSENT="EXECUTE_REMAINING_NATIVE_RESEARCH_TASKS"
def digest(b):return hashlib.sha256(b).hexdigest()
def inv(path):
    return {p.relative_to(path).as_posix():("DIR" if p.is_dir() else digest(p.read_bytes())) for p in path.rglob("*")}
def flat(a):return [v for k,x in a.items() for v in ("--"+k,str(x))]
def cmd(*args):return [sys.executable,"-I","-B","-S",str(FACADE),*map(str,args)]
def launch(*args):
    return subprocess.run(cmd(*args),cwd=REPO,stdin=subprocess.DEVNULL,capture_output=True,timeout=120)
def call(op,a):return launch("recovery-reservation",op,*flat(a))
def fake(flags):
    return {f:("a"*64 if f.endswith("-pin") else "2" if f=="workers" else CONSENT if f=="consent" else "placeholder") for f in flags}
class Dispatcher(unittest.TestCase):
    def denied(self,p,code):
        self.assertEqual(p.returncode,2,(p.stdout,p.stderr))
        self.assertFalse(p.stderr,p.stderr)
        r=json.loads(p.stdout)
        self.assertEqual((r["error_code"],r["publication"]),(code,"NOT_STARTED"))
    def test_catalog(self):
        p=launch("recovery-reservation-catalog")
        self.assertEqual(p.returncode,0,p.stderr)
        c=json.loads(p.stdout)
        self.assertEqual({x["name"]:tuple(x["required_flags"]) for x in c["operations"]},
            {k:tuple("--"+f for f in v) for k,v in {"reservation-status":("root",),"resume-exclusive":RUN,"audit-reservation":AUDIT}.items()})
        self.assertEqual((c["exclusivity"],c["prior_unreserved_routes"],c["automatic_reclaim"],c["reservation_release"]),("COOPERATING_APP028_CALLERS_ONLY","UNCHANGED_NOT_COVERED","NONE","NOT_AUTHORIZED"))
    def test_namespace(self):
        for prefix in ((),("recovery",),("trust",),("trust-lifecycle",),("recovery-custody",)):
            self.denied(launch(*prefix,"resume-exclusive"),"UNKNOWN_OPERATION")
    def test_native(self):
        self.denied(launch("--backend","native","recovery-reservation","resume-exclusive"),"NATIVE_RESERVATION_NOT_ADMITTED")
    def test_missing(self):
        self.denied(call("resume-exclusive",{}),"ARGUMENT_COUNT")
    def test_duplicate(self):
        a=flat(fake(RUN));a[-2]=a[0]
        self.denied(launch("recovery-reservation","resume-exclusive",*a),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_unknown_flag(self):
        a=fake(RUN);a["attempt"]=a.pop("root")
        self.denied(call("resume-exclusive",a),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_pins(self):
        for flags,op in ((RUN,"resume-exclusive"),(AUDIT,"audit-reservation")):
            for k in flags:
                if k.endswith("-pin"):
                    a=fake(flags);a[k]="invalid"
                    self.denied(call(op,a),"INVALID_PIN_FORMAT")
    def test_workers(self):
        a=fake(RUN);a["workers"]="3"
        self.denied(call("resume-exclusive",a),"INVALID_CONCURRENCY_BOUND")
    def test_consent(self):
        a=fake(RUN);a["consent"]="NO"
        self.denied(call("resume-exclusive",a),"EXPLICIT_RESEARCH_EXECUTION_REQUIRED")
    def test_no_release_or_reclaim(self):
        for op in ("release","reclaim","retry"):
            self.denied(call(op,{}),"UNKNOWN_OPERATION")
class RealRoutes(unittest.TestCase):
    def good(self,p):
        self.assertEqual(p.returncode,0,(p.stdout,p.stderr))
        self.assertFalse(p.stderr,p.stderr)
        return json.loads(p.stdout)
    def blocked(self,p,audit=False):
        self.assertEqual(p.returncode,3,(p.stdout,p.stderr))
        self.assertFalse(p.stderr,p.stderr)
        r=json.loads(p.stdout)
        self.assertEqual(r["status"],"UNCERTAIN_BLOCKED" if audit else "BLOCK")
        self.assertEqual(r["next_action"],"STOP_NO_AUTOMATIC_NATIVE_REPLAY")
        if audit:
            self.assertFalse(r["execution_authorized"])
            self.assertFalse(r["reservation_release_authorized"])
            self.assertEqual(r["native_processes_started"],0)
        return r
    def setup_fixture(self):
        f=fixture.NativeInterruptedForensicTests("test_03_single_verified_new_job_requires_new_checkpoint")
        try:f.setUp()
        except BaseException:
            if hasattr(f,"fixture") and hasattr(f.fixture,"temp"):f.tearDown()
            raise
        self.addCleanup(f.tearDown)
        f.fresh_partial(1)
        dest=f.base/"app071-r3-new"
        r=self.good(launch("recovery-custody","reconstruct-checkpoint",*flat(dict(zip(RECON,(f.bundle,f.pin,f.root,f.suffix,f.suffix_pin,dest))))))
        g=f.fixture
        a=dict(zip(RUN,(f.bundle,f.pin,f.root,f.suffix,f.suffix_pin,dest,r["new_checkpoint_sha256"],g.engine,g.engine_pin,g.source,g.source_pin,2,CONSENT)))
        return f,a,exclusive.location(f.root)[2]
    def audit_args(self,a,pin):
        return {k:(pin if k=="final-suffix-pin" else a[k]) for k in AUDIT}
    def status(self,f):
        r=self.good(call("reservation-status",{"root":f.root}))
        self.assertFalse(r["execution_authorized"]);self.assertFalse(r["automatic_retry"])
        return r
    @staticmethod
    def close(p):
        if p.poll() is None:p.kill()
        p.communicate(timeout=10)
    def start(self,a):
        p=subprocess.Popen(cmd("recovery-reservation","resume-exclusive",*flat(a)),cwd=REPO,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        self.addCleanup(self.close,p)
        return p
    def finish(self,a):
        r=self.good(call("resume-exclusive",a))
        self.assertEqual(r["status"],"COMPLETE_VERIFIED")
        self.assertTrue(r["reservation_retained"])
        return r["continuation"]["new_suffix_sha256"]
    def test_status_not_authority(self):
        f,a,claim=self.setup_fixture()
        before=inv(f.base)
        self.assertEqual(self.status(f)["status"],"NO_LOCAL_RESERVATION_OBSERVED")
        self.assertFalse(claim.exists());self.assertEqual(inv(f.base),before)
    def test_competing_continuations_and_readonly_audit(self):
        f,a,claim=self.setup_fixture()
        before=inv(f.root);old=inv(f.bundle);new=inv(Path(a["new"]))
        ps=[self.start(a),self.start(a)]
        results=[]
        for p in ps:
            out,err=p.communicate(timeout=120)
            self.assertFalse(err,err)
            results.append((p.returncode,json.loads(out)))
        self.assertEqual(sorted(x[0] for x in results),[0,3],results)
        good=next(x[1] for x in results if x[0]==0)
        bad=next(x[1] for x in results if x[0]==3)
        self.assertEqual(good["status"],"COMPLETE_VERIFIED")
        self.assertTrue(good["reservation_retained"])
        self.assertEqual(bad["next_action"],"STOP_NO_AUTOMATIC_NATIVE_REPLAY")
        r=good["continuation"]
        self.assertEqual((r["historical_events"],r["new_verified_events"],r["verified_events_total"]),(3,3,6))
        rows=[json.loads(x) for x in (claim/"native-attempt/native-suffix.jsonl").read_bytes().splitlines()]
        self.assertEqual([x["step"] for x in rows],[4,5,6])
        self.assertEqual(json.loads((claim/"COMPLETE.json").read_bytes()),good)
        after=inv(f.root)
        self.assertTrue(all(after[k]==v for k,v in before.items()))
        self.assertEqual(inv(f.bundle),old);self.assertEqual(inv(Path(a["new"])),new)
        whole=inv(f.base)
        audit=self.good(call("audit-reservation",self.audit_args(a,r["new_suffix_sha256"])))
        self.assertEqual(audit["status"],"COMPLETE_EVIDENCE_VERIFIED")
        self.assertEqual((audit["historical_events"],audit["new_verified_events"],audit["verified_events_total"]),(3,3,6))
        self.assertFalse(audit["execution_authorized"]);self.assertFalse(audit["reservation_release_authorized"])
        self.assertFalse(audit["engine_execution_identity_attested"])
        self.assertEqual(audit["native_processes_started"],0)
        self.assertEqual(inv(f.base),whole)
        self.assertEqual(self.status(f)["status"],"COMPLETION_RECEIPT_PRESENT_UNVERIFIED_BLOCKED")
        self.blocked(call("resume-exclusive",a))
        self.assertEqual(inv(f.base),whole)
    def test_killed_reservation_owner_blocks(self):
        f,a,claim=self.setup_fixture()
        helper="import sys,time; from pathlib import Path; sys.path.insert(0,sys.argv[1]); import exclusive_app028 as app; app.reserve(Path(sys.argv[2]),{}); print('RESERVED',flush=True); time.sleep(60)"
        p=subprocess.Popen([sys.executable,"-I","-B","-S","-c",helper,str(APPS/"app028_local_exclusive_resume"),str(f.root)],cwd=REPO,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        self.addCleanup(self.close,p)
        deadline=time.monotonic()+15
        while not (claim/"START.json").is_file() and p.poll() is None and time.monotonic()<deadline:time.sleep(.02)
        self.assertTrue((claim/"START.json").is_file())
        p.kill();p.communicate(timeout=10)
        before=inv(f.base)
        self.assertEqual(self.status(f)["status"],"RESERVATION_PRESENT_ACTIVE_OR_INTERRUPTED_BLOCKED")
        self.blocked(call("resume-exclusive",a))
        self.blocked(call("audit-reservation",self.audit_args(a,"0"*64)),True)
        self.assertEqual(inv(f.base),before)
    def test_obstacle_untouched(self):
        f,a,claim=self.setup_fixture();claim.write_bytes(b"keep")
        before=inv(f.base)
        self.assertEqual(self.status(f)["status"],"RESERVATION_OBSTACLE_BLOCKED")
        self.blocked(call("resume-exclusive",a))
        self.assertEqual(inv(f.base),before)
    def test_wrong_pin_no_reservation(self):
        f,a,claim=self.setup_fixture();a["new-pin"]="0"*64
        before=inv(f.base)
        self.blocked(call("resume-exclusive",a))
        self.assertFalse(claim.exists());self.assertEqual(inv(f.base),before)
    def test_no_reservation_audit(self):
        f,a,claim=self.setup_fixture()
        before=inv(f.base)
        self.blocked(call("audit-reservation",self.audit_args(a,"0"*64)),True)
        self.assertFalse(claim.exists());self.assertEqual(inv(f.base),before)
    def test_tampered_receipt_readonly(self):
        f,a,claim=self.setup_fixture();pin=self.finish(a)
        path=claim/"COMPLETE.json"
        r=json.loads(path.read_bytes());r["continuation"]["new_verified_events"]=99
        path.write_text(json.dumps(r),encoding="utf-8")
        before=inv(f.base)
        self.blocked(call("audit-reservation",self.audit_args(a,pin)),True)
        self.assertEqual(inv(f.base),before)
    def test_wrong_final_pin_readonly(self):
        f,a,claim=self.setup_fixture();self.finish(a)
        before=inv(f.base)
        self.blocked(call("audit-reservation",self.audit_args(a,"0"*64)),True)
        self.assertEqual(inv(f.base),before)
if __name__=="__main__":unittest.main(verbosity=2)
