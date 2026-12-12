"""APP073 R3 facade integration witnesses. No historical test methods executed."""
import json,subprocess,sys,unittest,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
APPS=HERE.parent
REPO=HERE.parents[2]
FACADE=APPS/"app068_unified_runtime/agent_runtime.py"
sys.path.insert(0,str(APPS/"app036_signed_reception_ack"))
import test_app036 as fixture
import ack_app036 as app
CONTEXT=("sender","receiver","nonce","transfer-pin","archive-pin","key-pin","receiver-key-pin","challenge-pin")
SIGNED=("ack","ack-signature","receiver-public-key")
REG="evidence-ack-registry";JOURNAL="evidence-conflict-journal"
FLAGS={REG:{"register-ack":("registry",)+CONTEXT,"accept-ack":("registry",)+CONTEXT+SIGNED,"audit-ack":("registry",)+CONTEXT},JOURNAL:{"preserve-conflict":("registry","journal")+CONTEXT+SIGNED,"audit-conflict":("registry","journal")+CONTEXT+("conflict-pin",)}}
def cmd(*args):return [sys.executable,"-I","-B","-S",str(FACADE),*map(str,args)]
def launch(*args):return subprocess.run(cmd(*args),cwd=REPO,stdin=subprocess.DEVNULL,capture_output=True,timeout=45)
def flat(d):return [v for k,x in d.items() for v in ("--"+k,str(x))]
def call(ns,op,d):return launch(ns,op,*flat(d))
def fake(flags):return {f:("a"*64 if f.endswith("-pin") or f=="nonce" else "placeholder") for f in flags}
def snapshot(root):
    return {p.relative_to(root).as_posix():("DIR" if p.is_dir() else hashlib.sha256(p.read_bytes()).hexdigest()) for p in root.rglob("*")}
class Dispatcher(unittest.TestCase):
    def denied(self,p,code):
        self.assertEqual(p.returncode,2,(p.stdout,p.stderr));self.assertFalse(p.stderr)
        self.assertEqual((json.loads(p.stdout)["error_code"],json.loads(p.stdout)["publication"]),(code,"NOT_STARTED"))
    def test_catalogs(self):
        for ns,flags in FLAGS.items():
            p=launch(ns+"-catalog");self.assertEqual(p.returncode,0,p.stderr);self.assertFalse(p.stderr);c=json.loads(p.stdout)
            self.assertEqual({x["name"]:tuple(x["required_flags"]) for x in c["operations"]},{k:tuple("--"+f for f in v) for k,v in flags.items()})
            for k in ("execution_authorized","reservation_release_authorized","nonce_reset_authorized","current_remote_state_proven"):self.assertFalse(c[k])
            self.assertEqual(c["global_antirollback"],"NOT_PROVEN")
    def test_namespace(self):
        for ns,flags in FLAGS.items():
            other=JOURNAL if ns==REG else REG
            for op in flags:
                for prefix in ((),("evidence-acknowledgment",),(other,)):self.denied(launch(*prefix,op),"UNKNOWN_OPERATION")
    def test_native(self):
        for ns,code in ((REG,"NATIVE_ACK_REGISTRY_NOT_ADMITTED"),(JOURNAL,"NATIVE_CONFLICT_JOURNAL_NOT_ADMITTED")):
            self.denied(launch("--backend","native",ns,next(iter(FLAGS[ns]))),code)
    def test_missing(self):
        for ns,flags in FLAGS.items():
            for op in flags:self.denied(call(ns,op,{}),"ARGUMENT_COUNT")
    def test_duplicate_flags(self):
        for ns,flags in FLAGS.items():
            for op,keys in flags.items():
                a=flat(fake(keys));a[-2]=a[0];self.denied(launch(ns,op,*a),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_private_key_refused(self):
        for ns,flags in FLAGS.items():
            for op,keys in flags.items():
                a=fake(keys);a["private-key"]=a.pop("registry");self.denied(call(ns,op,a),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_pin_validation(self):
        for ns,flags in FLAGS.items():
            for op,keys in flags.items():
                for k in keys:
                    if k.endswith("-pin") or k=="nonce":
                        a=fake(keys);a[k]="bad";self.denied(call(ns,op,a),"INVALID_PIN_FORMAT")
    def test_no_reset_retry_release(self):
        for ns in FLAGS:
            for op in ("reset-nonce","release","retry","delete","execute"):self.denied(launch(ns,op),"UNKNOWN_OPERATION")
class RealRoutes(unittest.TestCase):
    def setup_fixture(self):
        f=fixture.Ack("test_01_real_signed_ack");self.addCleanup(f.doCleanups);f.setUp();f.complete()
        self.f=f;self.registry=f.base/"sender-registry";self.registry.mkdir();self.journal=f.base/"conflicts";self.journal.mkdir()
        self.marker=self.registry/f.args()["nonce"]/"accepted"
        self.good(self.reg("register-ack"),"ACK_EXPECTATION_REGISTERED")
    def context(self):return {k.replace("_","-"):v for k,v in self.f.args().items() if k not in ("ack","ack_signature","receiver_public_key")}
    def signed(self):return {k.replace("_","-"):v for k,v in self.f.args().items() if k in ("ack","ack_signature","receiver_public_key")}
    def args(self,ns,op,**change):
        a={"registry":self.registry,**self.context()}
        if ns==JOURNAL:a["journal"]=self.journal
        if op in ("accept-ack","preserve-conflict"):a.update(self.signed())
        if op=="audit-conflict":a["conflict-pin"]=self.pin
        a.update(change);return a
    def reg(self,op,**change):return call(REG,op,self.args(REG,op,**change))
    def journal_call(self,op,**change):return call(JOURNAL,op,self.args(JOURNAL,op,**change))
    def verdict(self,p,rc,status):
        self.assertEqual(p.returncode,rc,(p.stdout,p.stderr));self.assertFalse(p.stderr,p.stderr);r=json.loads(p.stdout)
        self.assertEqual(r["status"],status)
        for k in ("execution_authorized","reservation_release_authorized","nonce_reset_authorized","automatic_retry","current_remote_state_proven"):self.assertFalse(r[k])
        return r
    def good(self,p,status):return self.verdict(p,0,status)
    def blocked(self,p,status="UNCERTAIN_BLOCKED"):return self.verdict(p,3,status)
    def accept(self):return self.good(self.reg("accept-ack"),"ACK_ACCEPTED_ONCE")["record"]
    def conflict(self):
        o=json.loads(self.f.ack.read_bytes());o["receipt_sha256"]="0"*64 if o["receipt_sha256"]!="0"*64 else "1"*64
        self.f.ack.write_bytes(app.portable.serialize(o));self.f.sign();self.pin=app.transfer.sha(self.f.ack.read_bytes());self.directory=self.journal/self.f.args()["nonce"]/self.pin
    def preserve(self):return self.good(self.journal_call("preserve-conflict"),"SIGNED_CONTRADICTION_RECORDED")["record"]
    def audit_conflict(self):return self.good(self.journal_call("audit-conflict"),"SIGNED_CONTRADICTION_VERIFIED")["record"]
    def race(self,ns,op):
        command=cmd(ns,op,*flat(self.args(ns,op)))
        ps=[]
        try:
            for _ in range(2):ps.append(subprocess.Popen(command,cwd=REPO,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE))
            outputs=[p.communicate(timeout=45) for p in ps]
            self.assertEqual(sorted(p.returncode for p in ps),[0,3],outputs)
            for p,(out,err) in zip(ps,outputs):
                self.assertFalse(err);r=json.loads(out);self.assertFalse(r["execution_authorized"])
                if p.returncode==0:self.assertEqual(r["status"],"ACK_ACCEPTED_ONCE" if ns==REG else "SIGNED_CONTRADICTION_RECORDED")
                else:self.assertIn(r["status"],("DUPLICATE_ACK_BLOCKED","UNCERTAIN_BLOCKED") if ns==REG else ("CONTRADICTION_ALREADY_RECORDED","UNCERTAIN_BLOCKED"))
        finally:
            for p in ps:
                if p.poll() is None:p.kill();p.communicate()
    def test_accept_and_readonly_audit(self):
        self.setup_fixture();self.good(self.reg("audit-ack"),"ACK_PENDING")
        record=self.accept();before=snapshot(self.registry);self.assertEqual(self.good(self.reg("audit-ack"),"ACK_ACCEPTED_VERIFIED")["record"],record)
        self.assertEqual(snapshot(self.registry),before);self.assertEqual(record["recipient_asserted_native_jobs"],6)
    def test_duplicate_after_restart(self):
        self.setup_fixture();self.accept();before=snapshot(self.registry);self.blocked(self.reg("accept-ack"),"DUPLICATE_ACK_BLOCKED");self.blocked(self.reg("register-ack"));self.assertEqual(snapshot(self.registry),before)
    def test_contradiction_and_explicit_preservation(self):
        self.setup_fixture();old=self.accept();before=snapshot(self.registry);self.conflict()
        b=self.blocked(self.reg("accept-ack"),"CONTRADICTORY_SIGNED_ACK_BLOCKED");self.assertFalse(b["conflict_persisted"]);self.assertEqual(list(self.journal.iterdir()),[])
        r=self.preserve();self.assertEqual(r["accepted_ack_sha256"],old["ack_sha256"]);self.assertEqual(r["conflicting_ack_sha256"],self.pin)
        self.assertEqual(self.audit_conflict(),r);self.assertEqual(snapshot(self.registry),before)
    def test_journal_replay_no_overwrite(self):
        self.setup_fixture();self.accept();self.conflict();r=self.preserve();before=snapshot(self.journal);b=self.blocked(self.journal_call("preserve-conflict"),"CONTRADICTION_ALREADY_RECORDED");self.assertEqual(b["record"],r);self.assertEqual(self.audit_conflict(),r);self.assertEqual(snapshot(self.journal),before)
    def test_invalid_signature_no_acceptance(self):
        self.setup_fixture();self.f.sign(namespace="wrong");before=snapshot(self.registry);self.blocked(self.reg("accept-ack"));self.assertFalse(self.marker.exists());self.assertEqual(snapshot(self.registry),before)
    def test_invalid_conflict_no_publication(self):
        self.setup_fixture();self.accept();self.conflict();self.f.sign(namespace="wrong");before=snapshot(self.registry);self.blocked(self.journal_call("preserve-conflict"));self.assertEqual(list(self.journal.iterdir()),[]);self.assertEqual(snapshot(self.registry),before)
    def test_concurrent_accept(self):
        self.setup_fixture();self.race(REG,"accept-ack");self.good(self.reg("audit-ack"),"ACK_ACCEPTED_VERIFIED")
    def test_concurrent_conflict(self):
        self.setup_fixture();self.accept();self.conflict();before=snapshot(self.registry);self.race(JOURNAL,"preserve-conflict");self.audit_conflict();self.assertEqual(snapshot(self.registry),before)
    def test_incomplete_acceptance(self):
        self.setup_fixture();self.marker.mkdir();before=snapshot(self.registry);self.blocked(self.reg("accept-ack"));self.blocked(self.reg("audit-ack"));self.assertEqual(snapshot(self.registry),before)
    def test_incomplete_conflict(self):
        self.setup_fixture();self.accept();self.conflict();self.directory.mkdir(parents=True);before=snapshot(self.journal);self.blocked(self.journal_call("preserve-conflict"));self.blocked(self.journal_call("audit-conflict"));self.assertEqual(snapshot(self.journal),before)
    def test_tampered_conflict_signature(self):
        self.setup_fixture();self.accept();self.conflict();self.preserve();(self.directory/"conflict-ACK.sig").write_bytes(b"invalid");before=snapshot(self.journal);self.blocked(self.journal_call("audit-conflict"));self.assertEqual(snapshot(self.journal),before)
    def test_overlap_and_duplicate_not_published(self):
        self.setup_fixture();self.accept();before=snapshot(self.registry);self.blocked(self.journal_call("preserve-conflict",journal=self.registry));self.blocked(self.journal_call("preserve-conflict"),"DUPLICATE_ACK_BLOCKED");self.assertEqual(list(self.journal.iterdir()),[]);self.assertEqual(snapshot(self.registry),before)
if __name__=="__main__":unittest.main(verbosity=2)
