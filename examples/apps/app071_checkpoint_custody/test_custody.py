"""APP071 R2 facade witnesses. Historic suites are not executed."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

HERE=Path(__file__).resolve().parent
APPS=HERE.parent
REPO=HERE.parents[2]
FACADE=APPS/"app068_unified_runtime/agent_runtime.py"
sys.path.insert(0,str(APPS/"app025_interrupted_dag_forensics"))
import test_app025 as fixture
sys.path.insert(0,str(APPS/"app026_verified_checkpoint_reconstruction"))
import reconstruct_app026 as reconstruct
RECON=("portable-dir","expected-portable-sha256","restore-root","suffix-events","expected-suffix-sha256","destination")
RESUME=("old","old-pin","root","suffix","suffix-pin","new","new-pin","engine","engine-pin","source","source-pin","workers","attempt","consent")
CONSENT="EXECUTE_REMAINING_NATIVE_RESEARCH_TASKS"
def digest(b):return hashlib.sha256(b).hexdigest()
def inv(path):
    return {p.relative_to(path).as_posix():("DIR" if p.is_dir() else digest(p.read_bytes())) for p in path.rglob("*")}
def flat(a):return [v for k,x in a.items() for v in ("--"+k,str(x))]
def launch(*args):
    return subprocess.run([sys.executable,"-I","-B","-S",str(FACADE),*map(str,args)],
        cwd=REPO,stdin=subprocess.DEVNULL,capture_output=True,timeout=180)
def call(op,a):return launch("recovery-custody",op,*flat(a))
def fake(flags):
    return {f:("a"*64 if f.endswith("-sha256") or f.endswith("-pin") else "2" if f=="workers" else CONSENT if f=="consent" else "placeholder") for f in flags}
class Dispatcher(unittest.TestCase):
    def denied(self,p,code):
        self.assertEqual(p.returncode,2,(p.stdout,p.stderr))
        self.assertFalse(p.stderr,p.stderr)
        r=json.loads(p.stdout)
        self.assertEqual((r["error_code"],r["publication"]),(code,"NOT_STARTED"))
    def test_catalog(self):
        p=launch("recovery-custody-catalog")
        self.assertEqual(p.returncode,0,p.stderr)
        c=json.loads(p.stdout)
        self.assertEqual({x["name"]:tuple(x["required_flags"]) for x in c["operations"]},
            {k:tuple("--"+f for f in v) for k,v in {"reconstruct-checkpoint":RECON,"resume-reconstructed":RESUME}.items()})
        self.assertEqual((c["automatic_retry"],c["automatic_resume"],c["fallback"],c["production"]),("NONE","NONE","NONE","NOT_AUTHORIZED"))
    def test_namespace(self):
        for prefix in ((),("recovery",),("trust",),("trust-lifecycle",)):
            self.denied(launch(*prefix,"resume-reconstructed"),"UNKNOWN_OPERATION")
    def test_native(self):
        self.denied(launch("--backend","native","recovery-custody","resume-reconstructed"),"NATIVE_CUSTODY_NOT_ADMITTED")
    def test_missing(self):
        self.denied(call("reconstruct-checkpoint",{}),"ARGUMENT_COUNT")
    def test_duplicate(self):
        a=flat(fake(RECON));a[-2]=a[0]
        self.denied(launch("recovery-custody","reconstruct-checkpoint",*a),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_unknown_flag(self):
        a=fake(RECON);a["unknown"]=a.pop("destination")
        self.denied(call("reconstruct-checkpoint",a),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_reconstruct_pin(self):
        a=fake(RECON);a["expected-suffix-sha256"]="not-a-pin"
        self.denied(call("reconstruct-checkpoint",a),"INVALID_PIN_FORMAT")
    def test_resume_pins(self):
        for key in ("old-pin","suffix-pin","new-pin","engine-pin","source-pin"):
            a=fake(RESUME);a[key]="not-a-pin"
            self.denied(call("resume-reconstructed",a),"INVALID_PIN_FORMAT")
    def test_workers(self):
        a=fake(RESUME);a["workers"]="3"
        self.denied(call("resume-reconstructed",a),"INVALID_CONCURRENCY_BOUND")
    def test_consent(self):
        a=fake(RESUME);a["consent"]="NO"
        self.denied(call("resume-reconstructed",a),"EXPLICIT_RESEARCH_EXECUTION_REQUIRED")
    def test_missing_consent(self):
        a=fake(RESUME);del a["consent"]
        self.denied(call("resume-reconstructed",a),"ARGUMENT_COUNT")
class RealRoutes(unittest.TestCase):
    def setup_fixture(self,partial=True):
        f=fixture.NativeInterruptedForensicTests("test_03_single_verified_new_job_requires_new_checkpoint")
        try:f.setUp()
        except BaseException:
            if hasattr(f,"fixture") and hasattr(f.fixture,"temp"):f.tearDown()
            raise
        self.addCleanup(f.tearDown)
        if partial:f.fresh_partial(1)
        return f
    def recon_args(self,f,dest):
        return dict(zip(RECON,(f.bundle,f.pin,f.root,f.suffix,f.suffix_pin,dest)))
    def resume_args(self,f,dest,pin,attempt):
        g=f.fixture
        return dict(zip(RESUME,(f.bundle,f.pin,f.root,f.suffix,f.suffix_pin,dest,pin,g.engine,g.engine_pin,g.source,g.source_pin,2,attempt,CONSENT)))
    def good(self,p):
        self.assertEqual(p.returncode,0,(p.stdout,p.stderr))
        self.assertFalse(p.stderr,p.stderr)
        return json.loads(p.stdout)
    def blocked(self,p):
        self.assertEqual(p.returncode,3,(p.stdout,p.stderr))
        self.assertFalse(p.stderr,p.stderr)
        r=json.loads(p.stdout)
        self.assertEqual(r["status"],"BLOCK")
        self.assertEqual(r["next_action"],"STOP_NO_AUTOMATIC_NATIVE_REPLAY")
    def originals(self,f):
        return inv(f.bundle),inv(f.root),f.suffix.read_bytes()
    def test_reconstruct_and_controlled_real_suffix(self):
        f=self.setup_fixture();dest=f.base/"app071-new";attempt=f.base/"app071-attempt"
        before=self.originals(f)
        r=self.good(call("reconstruct-checkpoint",self.recon_args(f,dest)))
        self.assertEqual((r["status"],r["native_processes_started"],r["verified_events"],r["remaining_nodes"]),("CHECKPOINT_RECONSTRUCTED",0,3,3))
        self.assertEqual(r["next_action"],"INDEPENDENTLY_PIN_AND_VERIFY_NEW_CHECKPOINT_BEFORE_RESUME")
        self.assertEqual(self.originals(f),before)
        pin=r["new_checkpoint_sha256"]
        self.assertEqual(len(reconstruct.portable.verify(dest,pin)[2]),3)
        new_before=inv(dest)
        a=self.resume_args(f,dest,pin,attempt)
        result=self.good(call("resume-reconstructed",a))
        self.assertEqual((result["status"],result["historical_events"],result["new_verified_events"],result["verified_events_total"]),("COMPLETE_VERIFIED",3,3,6))
        self.assertEqual(result["new_suffix_sha256"],digest((attempt/"native-suffix.jsonl").read_bytes()))
        self.assertEqual(json.loads((attempt/"COMPLETE.json").read_bytes()),result)
        self.assertFalse(result["automatic_retry"])
        self.assertEqual(inv(f.bundle),before[0])
        self.assertEqual(f.suffix.read_bytes(),before[2])
        self.assertEqual(inv(dest),new_before)
        after=inv(f.root)
        self.assertTrue(all(after[k]==v for k,v in before[1].items()))
        second=f.base/"second-attempt";a["attempt"]=second
        self.blocked(call("resume-reconstructed",a))
        self.assertFalse(second.exists())
        self.assertEqual(inv(f.root),after)
    def test_wrong_reconstruction_pin(self):
        f=self.setup_fixture();dest=f.base/"app071-new";before=self.originals(f)
        a=self.recon_args(f,dest);a["expected-suffix-sha256"]="0"*64
        self.blocked(call("reconstruct-checkpoint",a))
        self.assertFalse(dest.exists());self.assertEqual(self.originals(f),before)
    def test_unchanged_is_not_reconstruction(self):
        f=self.setup_fixture(False);dest=f.base/"app071-new";before=self.originals(f)
        self.blocked(call("reconstruct-checkpoint",self.recon_args(f,dest)))
        self.assertFalse(dest.exists());self.assertEqual(self.originals(f),before)
    def test_wrong_reconstructed_pin_no_attempt(self):
        f=self.setup_fixture();dest=f.base/"app071-new";attempt=f.base/"app071-attempt"
        r=self.good(call("reconstruct-checkpoint",self.recon_args(f,dest)))
        before=self.originals(f);d=inv(dest)
        a=self.resume_args(f,dest,"0"*64,attempt)
        self.blocked(call("resume-reconstructed",a))
        self.assertFalse(attempt.exists());self.assertEqual(self.originals(f),before);self.assertEqual(inv(dest),d)
    def test_existing_destination_preserved(self):
        f=self.setup_fixture();dest=f.base/"app071-new";dest.mkdir()
        (dest/"sentinel").write_bytes(b"keep")
        before=self.originals(f);d=inv(dest)
        self.blocked(call("reconstruct-checkpoint",self.recon_args(f,dest)))
        self.assertEqual(inv(dest),d);self.assertEqual(self.originals(f),before)
if __name__=="__main__":unittest.main(verbosity=2)
