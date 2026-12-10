"""APP072 R4 new facade witnesses. Historic suites not executed."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
HERE=Path(__file__).resolve().parent
APPS=HERE.parent
REPO=HERE.parents[2]
FACADE=APPS/"app068_unified_runtime/agent_runtime.py"
sys.path.insert(0,str(APPS/"app035_destination_bound_reception"))
import test_app035 as fixture
import bound_app035 as bound
ISSUE=("registry","target","sender","receiver","transfer-pin","archive-pin","key-pin")
RECEIVE=("registry","packet","target","transfer-pin","archive-pin","sender","receiver","nonce","key-pin","public-key","signed-statement","signature")
FLAGS={"issue-bound-challenge":ISSUE,"receive-bound":RECEIVE,"audit-bound":RECEIVE}
def digest(b):return hashlib.sha256(b).hexdigest()
def inv(path):
    return {p.relative_to(path).as_posix():("DIR" if p.is_dir() else digest(p.read_bytes())) for p in path.rglob("*")}
def flat(a):return [v for k,x in a.items() for v in ("--"+k,str(x))]
def command(*args):return [sys.executable,"-I","-B","-S",str(FACADE),*map(str,args)]
def launch(*args):
    return subprocess.run(command(*args),cwd=REPO,stdin=subprocess.DEVNULL,capture_output=True,timeout=120)
def call(op,a):return launch("evidence-bound-reception",op,*flat(a))
def fake(flags):return {f:("a"*64 if f.endswith("-pin") or f=="nonce" else "placeholder") for f in flags}
class Dispatcher(unittest.TestCase):
    def denied(self,p,code):
        self.assertEqual(p.returncode,2,(p.stdout,p.stderr));self.assertFalse(p.stderr,p.stderr)
        r=json.loads(p.stdout);self.assertEqual((r["error_code"],r["publication"]),(code,"NOT_STARTED"))
    def test_catalog(self):
        p=launch("evidence-bound-reception-catalog");self.assertEqual(p.returncode,0,p.stderr);c=json.loads(p.stdout)
        self.assertEqual({x["name"]:tuple(x["required_flags"]) for x in c["operations"]},{k:tuple("--"+f for f in v) for k,v in FLAGS.items()})
        self.assertEqual(c["destination_binding"],"LOCAL_DEVICE_INODE_AND_PATH")
        self.assertFalse(c["destination_signed_by_sender"]);self.assertFalse(c["cryptographic_hardware_identity"])
        self.assertEqual(c["prior_transfer_and_reception_routes"],"UNCHANGED_NOT_COVERED")
        self.assertFalse(c["nonce_reset_authorized"]);self.assertFalse(c["execution_authorized"])
    def test_namespace(self):
        for prefix in ((),("trust",),("trust-lifecycle",),("recovery",),("recovery-custody",),("recovery-reservation",),("recovery-archive",),("evidence-transfer",),("evidence-reception",)):
            self.denied(launch(*prefix,"receive-bound"),"UNKNOWN_OPERATION")
    def test_native(self):
        self.denied(launch("--backend","native","evidence-bound-reception","receive-bound"),"NATIVE_BOUND_RECEPTION_NOT_ADMITTED")
    def test_missing(self):
        for op in FLAGS:self.denied(call(op,{}),"ARGUMENT_COUNT")
    def test_duplicate(self):
        a=flat(fake(RECEIVE));a[-2]=a[0];self.denied(launch("evidence-bound-reception","receive-bound",*a),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_unknown_flag(self):
        a=fake(RECEIVE);a["private-key"]=a.pop("public-key");self.denied(call("receive-bound",a),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_pins(self):
        for op,flags in FLAGS.items():
            for k in flags:
                if k.endswith("-pin") or k=="nonce":
                    a=fake(flags);a[k]="bad";self.denied(call(op,a),"INVALID_PIN_FORMAT")
    def test_reset_unavailable(self):
        for op in ("reset-nonce","release","retry"):self.denied(launch("evidence-bound-reception",op),"UNKNOWN_OPERATION")
class RealRoutes(unittest.TestCase):
    def fixture(self):
        f=fixture.Bound("test_01_real_bound_receipt");self.addCleanup(f.doCleanups);f.setUp();return f
    def args(self,f,**change):
        a={k.replace("_","-"):v for k,v in f.args().items()};a.update(change);return a
    def good(self,p):
        self.assertEqual(p.returncode,0,(p.stdout,p.stderr));self.assertFalse(p.stderr,p.stderr);return json.loads(p.stdout)
    def blocked(self,p):
        self.assertEqual(p.returncode,3,(p.stdout,p.stderr));self.assertFalse(p.stderr,p.stderr);r=json.loads(p.stdout)
        self.assertEqual(r["status"],"BLOCK")
        for k in ("execution_authorized","reservation_release_authorized","nonce_reset_authorized","automatic_retry"):self.assertFalse(r[k])
        return r
    def accept(self,f):
        r=self.good(call("receive-bound",self.args(f)))
        self.assertEqual((r["status"],r["verified_native_jobs"]),("DESTINATION_BOUND_ACCEPTED_ONCE",6))
        self.assertEqual(r["destination_identity"],bound.identity(f.target))
        self.assertEqual(r["destination"],f.issued["challenge"]["destination"])
        self.assertFalse(r["destination_signed_by_sender"]);self.assertFalse(r["execution_authorized"])
        self.assertEqual(json.loads((f.marker/"COMPLETE.json").read_bytes()),r)
        return r
    def audit(self,f,blocked=False,**change):
        a=self.args(f,**change);before=inv(f.registry);target=Path(a["target"])
        evidence=inv(target) if target.exists() else None
        p=call("audit-bound",a);r=self.blocked(p) if blocked else self.good(p)
        if not blocked:
            self.assertEqual(r["status"],"DESTINATION_BOUND_VERIFIED")
            self.assertEqual(r["destination_identity"],bound.identity(target))
        self.assertEqual(inv(f.registry),before)
        self.assertEqual(inv(target) if target.exists() else None,evidence)
        return r
    def test_issue_bound_challenge(self):
        f=self.fixture();a=self.args(f);a={k:a[k] for k in ISSUE};target=f.parent/"new-target";a["target"]=target
        old=inv(f.registry);r=self.good(call("issue-bound-challenge",a))
        self.assertEqual(r["status"],"DESTINATION_CHALLENGE_ISSUED")
        self.assertNotEqual(r["nonce"],f.t.nonce);self.assertRegex(r["nonce"],r"^[0-9a-f]{64}$")
        self.assertEqual(r["challenge"]["destination"],bound.binding(f.registry,target)[1])
        self.assertEqual(json.loads((f.registry/r["nonce"]/"CHALLENGE.json").read_bytes()),r["challenge"])
        self.assertTrue(all(inv(f.registry)[k]==v for k,v in old.items()));self.assertFalse(target.exists())
    def test_real_receive_audit_replay(self):
        f=self.fixture();old=inv(f.t.t.archive);r=self.accept(f)
        self.assertEqual(inv(f.target),old);self.assertEqual(inv(f.t.t.archive),old)
        a=self.audit(f);self.assertEqual(a["verified_native_jobs"],6)
        self.assertEqual(a["destination_identity"],r["destination_identity"])
        before=inv(f.registry);self.blocked(call("receive-bound",self.args(f)));self.assertEqual(inv(f.registry),before)
    def test_wrong_destination(self):
        f=self.fixture();other=f.parent/"other";before=inv(f.registry)
        self.blocked(call("receive-bound",self.args(f,target=other)))
        self.assertFalse(other.exists());self.assertFalse(f.marker.exists());self.assertEqual(inv(f.registry),before)
    def test_parent_substitution(self):
        f=self.fixture();old=f.t.base/"retained-parent";f.parent.rename(old);f.parent.mkdir()
        self.assertNotEqual(bound.identity(old),bound.identity(f.parent));before=inv(f.registry)
        self.blocked(call("receive-bound",self.args(f)));self.assertFalse(f.target.exists());self.assertFalse(f.marker.exists())
        self.assertEqual(inv(f.registry),before)
    def test_identical_bytes_replacement(self):
        f=self.fixture();self.accept(f);old=f.parent/"retained";f.target.rename(old);shutil.copytree(old,f.target)
        self.assertEqual(inv(old),inv(f.target));self.assertNotEqual(bound.identity(old),bound.identity(f.target))
        self.audit(f,blocked=True)
    def test_moved_destination(self):
        f=self.fixture();self.accept(f);other=f.parent/"moved";f.target.rename(other)
        self.audit(f,blocked=True,target=other);self.assertFalse(f.target.exists())
    def test_identity_record_tampering(self):
        f=self.fixture();self.accept(f);p=f.marker/"DESTINATION.json";v=json.loads(p.read_bytes());v["inode"]+=1
        p.write_bytes(bound.portable.serialize(v));self.audit(f,blocked=True)
    def test_receipt_tampering(self):
        f=self.fixture();self.accept(f);p=f.marker/"COMPLETE.json";v=json.loads(p.read_bytes());v["verified_native_jobs"]=99
        p.write_bytes(bound.portable.serialize(v));self.audit(f,blocked=True)
    def test_concurrent_bound_receivers(self):
        f=self.fixture();cmd=command("evidence-bound-reception","receive-bound",*flat(self.args(f)))
        ps=[subprocess.Popen(cmd,cwd=REPO,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE) for _ in range(2)]
        try:
            outputs=[p.communicate(timeout=120) for p in ps]
            self.assertEqual(sorted(p.returncode for p in ps),[0,3],outputs)
            self.assertTrue((f.marker/"COMPLETE.json").is_file());self.audit(f)
        finally:
            for p in ps:
                if p.poll() is None:p.kill();p.communicate()
    def test_invalid_signature_no_consumption(self):
        f=self.fixture();f.t.sign(namespace="wrong");before=inv(f.registry)
        self.blocked(call("receive-bound",self.args(f)));self.assertFalse(f.marker.exists());self.assertFalse(f.target.exists())
        self.assertEqual(inv(f.registry),before)
    def test_incomplete_marker_permanent_block(self):
        f=self.fixture();bound.previous.consume(f.marker.parent,f.issued["challenge"])
        before=inv(f.registry)
        self.blocked(call("receive-bound",self.args(f)));self.audit(f,blocked=True)
        self.assertFalse(f.target.exists());self.assertEqual(inv(f.registry),before)
    def test_legacy_challenge_not_bound(self):
        f=self.fixture();a=f.args();legacy=bound.previous.issue(f.registry,**{k:a[k] for k in ("sender","receiver","transfer_pin","archive_pin","key_pin")})
        f.t.nonce=legacy["nonce"];f.t.document.write_bytes(bound.portable.serialize(legacy["challenge"]["statement"]));f.t.sign()
        before=inv(f.registry);self.blocked(call("receive-bound",self.args(f)))
        self.assertFalse((f.registry/legacy["nonce"]/"consumed").exists());self.assertFalse(f.target.exists())
        self.assertEqual(inv(f.registry),before)
if __name__=="__main__":unittest.main(verbosity=2)
