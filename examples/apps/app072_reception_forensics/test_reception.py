"""APP072 R3 new facade witnesses. Historic suites not executed."""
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
sys.path.insert(0,str(APPS/"app033_local_nonce_consumption"))
import test_app033 as fixture
import nonce_app033 as nonce_engine
ISSUE=("registry","sender","receiver","transfer-pin","archive-pin","key-pin")
RECEIVE=("registry","packet","target","transfer-pin","archive-pin","sender","receiver","nonce","key-pin","public-key","signed-statement","signature")
FLAGS={"issue-challenge":ISSUE,"receive-once":RECEIVE,"audit-reception":RECEIVE}
def digest(b):return hashlib.sha256(b).hexdigest()
def inv(path):
    return {p.relative_to(path).as_posix():("DIR" if p.is_dir() else digest(p.read_bytes())) for p in path.rglob("*")}
def flat(a):return [v for k,x in a.items() for v in ("--"+k,str(x))]
def command(*args):return [sys.executable,"-I","-B","-S",str(FACADE),*map(str,args)]
def launch(*args):
    return subprocess.run(command(*args),cwd=REPO,stdin=subprocess.DEVNULL,capture_output=True,timeout=120)
def call(op,a):return launch("evidence-reception",op,*flat(a))
def fake(flags):return {f:("a"*64 if f.endswith("-pin") or f=="nonce" else "placeholder") for f in flags}
class Dispatcher(unittest.TestCase):
    def denied(self,p,code):
        self.assertEqual(p.returncode,2,(p.stdout,p.stderr));self.assertFalse(p.stderr,p.stderr)
        r=json.loads(p.stdout);self.assertEqual((r["error_code"],r["publication"]),(code,"NOT_STARTED"))
    def test_catalog(self):
        p=launch("evidence-reception-catalog");self.assertEqual(p.returncode,0,p.stderr);c=json.loads(p.stdout)
        self.assertEqual({x["name"]:tuple(x["required_flags"]) for x in c["operations"]},{k:tuple("--"+f for f in v) for k,v in FLAGS.items()})
        self.assertEqual(c["prior_transfer_routes"],"UNCHANGED_NOT_COVERED")
        self.assertEqual(c["distributed_anti_replay"],"NOT_PROVEN");self.assertFalse(c["nonce_reset_authorized"])
    def test_namespace(self):
        for prefix in ((),("trust",),("trust-lifecycle",),("recovery",),("recovery-custody",),("recovery-reservation",),("recovery-archive",),("evidence-transfer",)):
            self.denied(launch(*prefix,"receive-once"),"UNKNOWN_OPERATION")
    def test_native(self):
        self.denied(launch("--backend","native","evidence-reception","receive-once"),"NATIVE_RECEPTION_NOT_ADMITTED")
    def test_missing(self):
        for op in FLAGS:self.denied(call(op,{}),"ARGUMENT_COUNT")
    def test_duplicate(self):
        a=flat(fake(RECEIVE));a[-2]=a[0];self.denied(launch("evidence-reception","receive-once",*a),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_unknown_flag(self):
        a=fake(RECEIVE);a["private-key"]=a.pop("public-key");self.denied(call("receive-once",a),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_pins(self):
        for op,flags in FLAGS.items():
            for k in flags:
                if k.endswith("-pin") or k=="nonce":
                    a=fake(flags);a[k]="bad";self.denied(call(op,a),"INVALID_PIN_FORMAT")
    def test_reset_unavailable(self):
        self.denied(launch("evidence-reception","reset-nonce"),"UNKNOWN_OPERATION")
class RealRoutes(unittest.TestCase):
    def fixture(self):
        f=fixture.Nonce("test_01_signed_acceptance_and_receipt");self.addCleanup(f.doCleanups);f.setUp();return f
    def args(self,f,**change):
        a={k.replace("_","-"):v for k,v in f.args().items()};a.update(change);return a
    def good(self,p):
        self.assertEqual(p.returncode,0,(p.stdout,p.stderr));self.assertFalse(p.stderr,p.stderr);return json.loads(p.stdout)
    def blocked(self,p):
        self.assertEqual(p.returncode,3,(p.stdout,p.stderr));self.assertFalse(p.stderr,p.stderr);r=json.loads(p.stdout)
        self.assertFalse(r["execution_authorized"]);self.assertFalse(r["automatic_retry"]);return r
    def accept(self,f):
        r=self.good(call("receive-once",self.args(f)))
        self.assertEqual((r["status"],r["verified_native_jobs"]),("SIGNED_TRANSFER_ACCEPTED_ONCE",6))
        self.assertFalse(r["execution_authorized"]);self.assertFalse(r["reservation_release_authorized"])
        self.assertTrue((f.marker()/"COMPLETE.json").is_file());return r
    def audit(self,f,status):
        before=inv(f.registry);target=inv(f.target) if f.target.exists() else None
        p=call("audit-reception",self.args(f))
        r=self.blocked(p) if status=="UNCERTAIN_BLOCKED" else self.good(p)
        self.assertEqual(r["status"],status);self.assertFalse(r["nonce_reset_authorized"]);self.assertFalse(r["execution_authorized"])
        self.assertEqual(inv(f.registry),before)
        self.assertEqual(inv(f.target) if f.target.exists() else None,target)
        return r
    def test_issue_challenge(self):
        f=self.fixture();a=self.args(f);a={k:a[k] for k in ISSUE}
        old=inv(f.registry)
        r=self.good(call("issue-challenge",a))
        self.assertEqual(r["status"],"CHALLENGE_ISSUED");self.assertNotEqual(r["nonce"],f.t.nonce)
        self.assertRegex(r["nonce"],r"^[0-9a-f]{64}$")
        self.assertEqual(json.loads((f.registry/r["nonce"]/"CHALLENGE.json").read_bytes()),r["challenge"])
        self.assertTrue(all(inv(f.registry)[k]==v for k,v in old.items()))
    def test_receive_and_audit(self):
        f=self.fixture();before=inv(f.t.t.archive);r=self.accept(f)
        self.assertEqual(json.loads((f.marker()/"COMPLETE.json").read_bytes()),r)
        a=self.audit(f,"CONSUMED_VERIFIED");self.assertTrue(a["signature_reverified"]);self.assertEqual(a["verified_native_jobs"],6)
        self.assertEqual(inv(f.target),before);self.assertEqual(inv(f.t.t.archive),before)
    def test_replay_new_process(self):
        f=self.fixture();self.accept(f);before=inv(f.registry);dest=f.t.base/"replay"
        self.assertEqual(self.blocked(call("receive-once",self.args(f,target=dest)))["status"],"BLOCK")
        self.assertFalse(dest.exists());self.assertEqual(inv(f.registry),before)
    def test_concurrent_receivers(self):
        f=self.fixture();dest=[f.t.base/"race-a",f.t.base/"race-b"]
        ps=[subprocess.Popen(command("evidence-reception","receive-once",*flat(self.args(f,target=d))),cwd=REPO,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE) for d in dest]
        try:
            outputs=[p.communicate(timeout=120) for p in ps]
            self.assertEqual(sorted(p.returncode for p in ps),[0,3],outputs)
            self.assertEqual(sum(d.exists() for d in dest),1)
            self.assertTrue((f.marker()/"COMPLETE.json").is_file())
            win=next(d for d in dest if d.exists())
            r=self.good(call("audit-reception",self.args(f,target=win)));self.assertEqual(r["status"],"CONSUMED_VERIFIED")
        finally:
            for p in ps:
                if p.poll() is None:p.kill();p.communicate()
    def test_invalid_signature_no_consumption(self):
        f=self.fixture();f.t.sign(namespace="wrong")
        self.blocked(call("receive-once",self.args(f)));self.assertFalse(f.marker().exists());self.assertFalse(f.target.exists())
        self.audit(f,"ISSUED")
    def test_unissued_nonce(self):
        f=self.fixture();before=inv(f.registry)
        self.blocked(call("receive-once",self.args(f,nonce="0"*64)))
        self.assertEqual(inv(f.registry),before);self.assertFalse(f.target.exists())
    def test_issued_readonly(self):
        f=self.fixture();r=self.audit(f,"ISSUED");self.assertFalse(r["signature_reverified"])
    def test_empty_marker(self):
        f=self.fixture();f.marker().mkdir();self.audit(f,"CONSUMED_INCOMPLETE")
        self.blocked(call("receive-once",self.args(f)));self.assertFalse(f.target.exists())
    def test_started_marker(self):
        f=self.fixture();nonce_engine.consume(f.marker().parent,f.issued["challenge"]);self.audit(f,"CONSUMED_INCOMPLETE")
        self.blocked(call("receive-once",self.args(f)));self.assertFalse(f.target.exists())
    def test_forged_completion(self):
        f=self.fixture();self.accept(f);p=f.marker()/"COMPLETE.json";obj=json.loads(p.read_bytes());obj["verified_native_jobs"]=99;p.write_bytes(nonce_engine.portable.serialize(obj))
        self.audit(f,"UNCERTAIN_BLOCKED")
if __name__=="__main__":unittest.main(verbosity=2)
