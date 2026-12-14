"""APP075 R4: authenticated conflict preservation and externally pinned inventory seal facade."""
import json,subprocess,sys,unittest,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
APPS=HERE.parent
REPO=HERE.parents[2]
FACADE=APPS/"app068_unified_runtime/agent_runtime.py"
sys.path.insert(0,str(APPS/"app049_admission_conflict_journal"))
sys.path.insert(0,str(APPS/"app050_conflict_journal_seal"))
import test_app049 as conflicts
import test_app050 as seals
J="evidence-admission-conflict-journal"
S="evidence-admission-journal-seal"
C=("journal","sender","receiver","nonce","key-pin","archive-pin","source-plan-pin","anchor-pin","head-pin","receiver-key-pin","package-pin","receipt-pin","original-record-pin","conflicting-ack-pin")
P=C+("ack-registry","package","ack","ack-signature","receiver-public-key")
I=("journal-id","journal","plan","plan-pin")
G=I+("output",)
E=G+("parent","parent-pin")
A=I+("seal-file","seal-pin")
T=("journal-id","parent","child","parent-pin","child-pin")
FLAGS={J:{"preserve-admission-conflict":P,"audit-admission-conflict":C},S:{"seal-admission-genesis":G,"extend-admission-seal":E,"audit-admission-seal":A,"verify-admission-transition":T}}
def flat(d):return [v for k,x in d.items() for v in ("--"+k.replace("_","-"),str(x))]
def launch(*args):return subprocess.run([sys.executable,"-I","-B","-S",str(FACADE),*map(str,args)],cwd=REPO,stdin=subprocess.DEVNULL,capture_output=True,timeout=100)
def call(ns,op,d):return launch(ns,op,*flat(d))
def fake(flags):return {f:"a"*64 if f.endswith("-pin") or f in ("nonce","journal-id") else "placeholder" for f in flags}
def snapshot(root):
    return {p.relative_to(root).as_posix():"DIR" if p.is_dir() else hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob("*")}
class Dispatcher(unittest.TestCase):
    def denied(self,p,code):
        self.assertEqual(p.returncode,2,(p.stdout,p.stderr));self.assertFalse(p.stderr)
        r=json.loads(p.stdout);self.assertEqual((r["error_code"],r["publication"]),(code,"NOT_STARTED"))
    def test_catalogs(self):
        for ns,ops in FLAGS.items():
            p=launch(ns+"-catalog");self.assertEqual(p.returncode,0,p.stderr);self.assertFalse(p.stderr);c=json.loads(p.stdout)
            self.assertEqual({x["name"]:tuple(x["required_flags"]) for x in c["operations"]},{k:tuple("--"+f for f in v) for k,v in ops.items()})
            for k in ("execution_authorized","reservation_release_authorized","nonce_reset_authorized","private_key_accepted","fraud_proven"):self.assertFalse(c[k])
            self.assertEqual(c["global_antirollback"],"NOT_PROVEN")
    def test_namespace(self):
        for ns,ops in FLAGS.items():
            for op in ops:
                for prefix in ((),(S if ns==J else J,),("evidence-admission-ack-registry",)):
                    self.denied(launch(*prefix,op),"UNKNOWN_OPERATION")
    def test_native(self):
        for ns,ops in FLAGS.items():
            for op in ops:self.denied(launch("--backend","native",ns,op),"NATIVE_ADMISSION_CONFLICT_NOT_ADMITTED")
    def test_missing(self):
        for ns,ops in FLAGS.items():
            for op in ops:self.denied(call(ns,op,{}),"ARGUMENT_COUNT")
    def test_duplicate(self):
        for ns,ops in FLAGS.items():
            for op,keys in ops.items():
                a=flat(fake(keys));a[-2]=a[0];self.denied(launch(ns,op,*a),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_unknown_flag(self):
        for ns,ops in FLAGS.items():
            for op,keys in ops.items():
                a=fake(keys);a["private-key"]=a.pop(keys[0]);self.denied(call(ns,op,a),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_pins(self):
        for ns,ops in FLAGS.items():
            for op,keys in ops.items():
                for k in keys:
                    if k.endswith("-pin") or k in ("nonce","journal-id"):
                        a=fake(keys);a[k]="bad";self.denied(call(ns,op,a),"INVALID_PIN_FORMAT")
    def test_no_authority_extension(self):
        for ns in FLAGS:
            for op in ("reset-nonce","release","retry","delete","execute","sign","force-accept","rewrite-seal"):self.denied(launch(ns,op),"UNKNOWN_OPERATION")
class RealRoutes(unittest.TestCase):
    def fixture(self,cls,name):
        f=cls(name);self.addCleanup(f.doCleanups);f.setUp();return f
    def verdict(self,p,rc,status):
        self.assertEqual(p.returncode,rc,(p.stdout,p.stderr));self.assertFalse(p.stderr,p.stderr);r=json.loads(p.stdout);self.assertEqual(r["status"],status)
        for k in ("execution_authorized","reservation_release_authorized","nonce_reset_authorized","automatic_retry","fraud_proven"):self.assertIs(r[k],False)
        self.assertEqual(r["production"],"NOT_AUTHORIZED");self.assertEqual(r["global_antirollback"],"NOT_PROVEN");return r
    def blocked(self,p):return self.verdict(p,3,"UNCERTAIN_BLOCKED")
    def preserve(self,f):return self.verdict(call(J,"preserve-admission-conflict",f.args()),0,"CONFLICT_PRESERVED")
    def audit(self,f):return call(J,"audit-admission-conflict",f.audit_args())
    def test_conflict_preserve_duplicate_detached_audit(self):
        f=self.fixture(conflicts.Conflict,"test_01_real_conflict_preserved")
        original=f.t.snapshot();r=self.preserve(f);before=snapshot(f.journal)
        self.assertNotEqual(r["record"]["original_ack_sha256"],r["record"]["conflicting_ack_sha256"])
        self.assertEqual(f.t.snapshot(),original)
        self.verdict(call(J,"preserve-admission-conflict",f.args()),3,"DUPLICATE_CONFLICT_BLOCKED")
        self.assertEqual(snapshot(f.journal),before)
        a=f.audit_args()
        f.t.root.rename(f.t.base/"relocated-registry")
        for i,k in enumerate(("package","ack","ack_signature")):f.alt[k].rename(f.t.base/("moved-"+str(i)))
        self.assertEqual(self.verdict(call(J,"audit-admission-conflict",a),0,"CONFLICT_VERIFIED")["record"],r["record"])
        self.assertEqual(snapshot(f.journal),before)
    def test_conflict_invalid_signature_pins_and_interrupted(self):
        f=self.fixture(conflicts.Conflict,"test_01_real_conflict_preserved")
        self.blocked(call(J,"preserve-admission-conflict",f.args(original_record_pin="0"*64)))
        sig=f.alt["ack_signature"];raw=sig.read_bytes();sig.write_bytes(b"invalid")
        self.blocked(call(J,"preserve-admission-conflict",f.args()));self.assertFalse(list(f.journal.iterdir()));sig.write_bytes(raw)
        f.folder().mkdir();before=snapshot(f.journal)
        self.blocked(call(J,"preserve-admission-conflict",f.args()));self.blocked(self.audit(f))
        self.assertEqual(snapshot(f.journal),before)
    def test_seal_genesis_append_transition_and_audit(self):
        f=self.fixture(seals.Seal,"test_02_append_only_transition")
        old=self.verdict(call(S,"seal-admission-genesis",f.seal_args(plan=f.plan0,plan_pin=f.p0,output=f.zero)),0,"JOURNAL_SEALED")
        self.assertEqual(old["record"]["sequence"],0);self.assertEqual(old["record"]["entries"],{})
        self.preserve(f.t)
        a=f.seal_args(parent=f.zero,parent_pin=old["seal_sha256"])
        new=self.verdict(call(S,"extend-admission-seal",a),0,"JOURNAL_SEALED")
        self.assertEqual(new["record"]["sequence"],1);self.assertEqual(set(new["record"]["entries"]),{f.ident})
        t=dict(journal_id=f.jid,parent=f.zero,parent_pin=old["seal_sha256"],child=f.one,child_pin=new["seal_sha256"])
        v=self.verdict(call(S,"verify-admission-transition",t),0,"SEAL_TRANSITION_VERIFIED");self.assertEqual(v["added"],1);self.assertEqual(v["snapshot_authenticity"],"REQUIRES_LIVE_AUDIT")
        before=snapshot(f.journal);self.assertEqual(self.verdict(call(S,"audit-admission-seal",f.audit_args(new["seal_sha256"])),0,"JOURNAL_SEAL_VERIFIED")["record"],new["record"]);self.assertEqual(snapshot(f.journal),before)
        self.blocked(call(S,"verify-admission-transition",dict(t,parent_pin="0"*64)))
    def test_seal_tamper_missing_entry_and_no_overwrite(self):
        f=self.fixture(seals.Seal,"test_01_real_seal_and_audit");self.preserve(f.t)
        r=self.verdict(call(S,"seal-admission-genesis",f.seal_args()),0,"JOURNAL_SEALED")
        before=f.one.read_bytes();self.blocked(call(S,"seal-admission-genesis",f.seal_args()));self.assertEqual(f.one.read_bytes(),before)
        self.blocked(call(S,"audit-admission-seal",f.audit_args(r["seal_sha256"],plan_pin="0"*64)))
        path=f.t.folder()/"OTHER-ACK.sig";raw=path.read_bytes();path.write_bytes(b"invalid")
        self.blocked(call(S,"audit-admission-seal",f.audit_args(r["seal_sha256"])));path.write_bytes(raw)
        f.t.folder().rename(f.base/"removed-conflict")
        self.blocked(call(S,"audit-admission-seal",f.audit_args(r["seal_sha256"])))
        self.assertEqual(f.one.read_bytes(),before)
if __name__=="__main__":unittest.main(verbosity=2)
