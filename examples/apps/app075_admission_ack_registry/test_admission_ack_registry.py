"""APP075 R3: exclusive local admission acknowledgment registry facade witnesses."""
import json,subprocess,sys,unittest,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
APPS=HERE.parent
REPO=HERE.parents[2]
FACADE=APPS/"app068_unified_runtime/agent_runtime.py"
sys.path.insert(0,str(APPS/"app048_sender_admission_ack_registry"))
import test_app048 as historical
N="evidence-admission-ack-registry"
C=("ack-registry","sender","receiver","nonce","key-pin","archive-pin","source-plan-pin","anchor-pin","head-pin","receiver-key-pin")
A=C+("package","ack","ack-signature","receiver-public-key","package-pin","receipt-pin")
FLAGS={"register-ack-expectation":C,"accept-recipient-ack":A,"audit-recipient-ack":C}
def flat(d):return [v for k,x in d.items() for v in ("--"+k.replace("_","-"),str(x))]
def command(*args):return [sys.executable,"-I","-B","-S",str(FACADE),*map(str,args)]
def launch(*args):return subprocess.run(command(*args),cwd=REPO,stdin=subprocess.DEVNULL,capture_output=True,timeout=100)
def call(op,d):return launch(N,op,*flat(d))
def fake(flags):return {f:"a"*64 if f.endswith("-pin") or f=="nonce" else "placeholder" for f in flags}
def snapshot(root):
    return {p.relative_to(root).as_posix():"DIR" if p.is_dir() else hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob("*")}
class Dispatcher(unittest.TestCase):
    def denied(self,p,code):
        self.assertEqual(p.returncode,2,(p.stdout,p.stderr));self.assertFalse(p.stderr)
        r=json.loads(p.stdout);self.assertEqual((r["error_code"],r["publication"]),(code,"NOT_STARTED"))
    def test_catalog(self):
        p=launch(N+"-catalog");self.assertEqual(p.returncode,0,p.stderr);self.assertFalse(p.stderr);c=json.loads(p.stdout)
        self.assertEqual({x["name"]:tuple(x["required_flags"]) for x in c["operations"]},{k:tuple("--"+f for f in v) for k,v in FLAGS.items()})
        for k in ("execution_authorized","reservation_release_authorized","nonce_reset_authorized","private_key_accepted"):self.assertFalse(c[k])
        self.assertEqual(c["distributed_anti_replay"],"NOT_PROVEN");self.assertEqual(c["global_antirollback"],"NOT_PROVEN")
    def test_namespace(self):
        for op in FLAGS:
            for prefix in ((),("evidence-admission-package",),("evidence-signed-admission",),("evidence-ack-registry",)):
                self.denied(launch(*prefix,op),"UNKNOWN_OPERATION")
    def test_native(self):
        for op in FLAGS:self.denied(launch("--backend","native",N,op),"NATIVE_ADMISSION_ACK_REGISTRY_NOT_ADMITTED")
    def test_missing(self):
        for op in FLAGS:self.denied(call(op,{}),"ARGUMENT_COUNT")
    def test_duplicate(self):
        for op,keys in FLAGS.items():
            a=flat(fake(keys));a[-2]=a[0];self.denied(launch(N,op,*a),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_unknown_flag(self):
        for op,keys in FLAGS.items():
            a=fake(keys);a["private-key"]=a.pop(keys[0]);self.denied(call(op,a),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_pins(self):
        for op,keys in FLAGS.items():
            for k in keys:
                if k.endswith("-pin") or k=="nonce":
                    a=fake(keys);a[k]="bad";self.denied(call(op,a),"INVALID_PIN_FORMAT")
    def test_no_authority_extension(self):
        for op in ("reset-nonce","release","retry","delete","execute","sign","force-accept","record-conflict"):self.denied(launch(N,op),"UNKNOWN_OPERATION")
class RealRoutes(unittest.TestCase):
    def fixture(self):
        f=historical.Sender("test_01_real_acceptance_and_audit");self.addCleanup(f.doCleanups);f.setUp();return f
    def verdict(self,p,rc,status):
        self.assertEqual(p.returncode,rc,(p.stdout,p.stderr));self.assertFalse(p.stderr,p.stderr);r=json.loads(p.stdout);self.assertEqual(r["status"],status)
        for k in ("execution_authorized","reservation_release_authorized","nonce_reset_authorized","automatic_retry"):self.assertIs(r[k],False)
        self.assertEqual(r["production"],"NOT_AUTHORIZED");self.assertEqual(r["distributed_anti_replay"],"NOT_PROVEN");return r
    def register(self,f):return self.verdict(call("register-ack-expectation",f.context()),0,"ACK_EXPECTATION_REGISTERED")
    def accept(self,f,**kw):return call("accept-recipient-ack",f.args(**kw))
    def audit(self,f):return call("audit-recipient-ack",f.context())
    def test_real_register_accept_audit_duplicate(self):
        f=self.fixture();self.register(f);self.verdict(self.audit(f),0,"ACK_PENDING")
        r=self.verdict(self.accept(f),0,"ACK_ACCEPTED_ONCE")
        before=snapshot(f.root)
        self.verdict(self.accept(f),3,"DUPLICATE_ACK_BLOCKED")
        self.assertEqual(self.verdict(self.audit(f),0,"ACK_ACCEPTED_VERIFIED")["record"],r["record"])
        self.assertEqual(snapshot(f.root),before)
        for i,p in enumerate((f.t.t.output,f.t.ack,f.t.sig,f.t.public)):p.rename(f.base/("moved-"+str(i)))
        self.assertEqual(self.verdict(self.audit(f),0,"ACK_ACCEPTED_VERIFIED")["record"],r["record"])
        self.assertEqual(snapshot(f.root),before)
    def test_two_competing_facade_senders(self):
        f=self.fixture();self.register(f)
        cmd=command(N,"accept-recipient-ack",*flat(f.args()))
        ps=[subprocess.Popen(cmd,cwd=REPO,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE) for _ in range(2)]
        try:
            outs=[p.communicate(timeout=90) for p in ps]
            self.assertEqual(sorted(p.returncode for p in ps),[0,3],outs);self.assertFalse(any(o[1] for o in outs))
            results=[json.loads(o[0]) for o in outs]
            self.assertEqual(sum(r["status"]=="ACK_ACCEPTED_ONCE" for r in results),1)
            self.assertIn(next(r["status"] for r in results if r["status"]!="ACK_ACCEPTED_ONCE"),("DUPLICATE_ACK_BLOCKED","UNCERTAIN_BLOCKED"))
            before=snapshot(f.root);v=self.verdict(self.audit(f),0,"ACK_ACCEPTED_VERIFIED")
            self.assertEqual(v["record"],next(r["record"] for r in results if r["status"]=="ACK_ACCEPTED_ONCE"));self.assertEqual(snapshot(f.root),before)
        finally:
            for p in ps:
                if p.poll() is None:p.kill();p.communicate()
    def test_authentic_contradiction_preserves_first(self):
        f=self.fixture();self.register(f);r=self.verdict(self.accept(f),0,"ACK_ACCEPTED_ONCE");other=f.alternate();before=snapshot(f.root)
        v=self.verdict(self.accept(f,**other),3,"CONTRADICTORY_SIGNED_ACK_BLOCKED")
        self.assertNotEqual(v["accepted_ack_sha256"],v["conflicting_ack_sha256"]);self.assertFalse(v["conflict_persisted"])
        self.assertEqual(self.verdict(self.audit(f),0,"ACK_ACCEPTED_VERIFIED")["record"],r["record"]);self.assertEqual(snapshot(f.root),before)
    def test_invalid_signature_context_and_incomplete_marker(self):
        f=self.fixture();self.verdict(self.accept(f),3,"UNCERTAIN_BLOCKED");self.assertFalse(f.entry.exists())
        self.register(f);self.verdict(self.accept(f,receiver="other"),3,"UNCERTAIN_BLOCKED")
        f.t.sign(namespace="wrong-domain");self.verdict(self.accept(f),3,"UNCERTAIN_BLOCKED");self.assertFalse(f.marker.exists())
        f.t.sign();f.marker.mkdir();before=snapshot(f.root)
        self.verdict(self.accept(f),3,"UNCERTAIN_BLOCKED");self.verdict(self.audit(f),3,"UNCERTAIN_BLOCKED");self.assertEqual(snapshot(f.root),before)
if __name__=="__main__":unittest.main(verbosity=2)
