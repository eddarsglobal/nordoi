"""APP075 R2: facade-only admission evidence and recipient signature witnesses."""
import json,subprocess,sys,unittest,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
APPS=HERE.parent
REPO=HERE.parents[2]
FACADE=APPS/"app068_unified_runtime/agent_runtime.py"
sys.path.insert(0,str(APPS/"app046_portable_admission_evidence"))
sys.path.insert(0,str(APPS/"app047_signed_admission_evidence"))
import test_app046 as historical
import test_app047 as signed
P="evidence-admission-package"
S="evidence-signed-admission"
C=("receipt-pin","sender","receiver","nonce","key-pin","archive-pin","source-plan-pin","anchor-pin","head-pin")
L=("challenges","archive","statement","signature","public-key")
A=("package","ack","package-pin","receiver-key-pin")+C
FLAGS={P:{"pack-admission-evidence":("output",)+C+L,"verify-admission-evidence":("output",)+C+("package-pin",)},S:{"prepare-recipient-ack":A+L,"verify-recipient-ack":A+("ack-signature","receiver-public-key")}}
def flat(d):return [v for k,x in d.items() for v in ("--"+k.replace("_","-"),str(x))]
def launch(*args):return subprocess.run([sys.executable,"-I","-B","-S",str(FACADE),*map(str,args)],cwd=REPO,stdin=subprocess.DEVNULL,capture_output=True,timeout=100)
def call(ns,op,d):return launch(ns,op,*flat(d))
def fake(flags):return {f:"a"*64 if f.endswith("-pin") or f=="nonce" else "placeholder" for f in flags}
class Dispatcher(unittest.TestCase):
    def denied(self,p,code):
        self.assertEqual(p.returncode,2,(p.stdout,p.stderr));self.assertFalse(p.stderr)
        r=json.loads(p.stdout);self.assertEqual((r["error_code"],r["publication"]),(code,"NOT_STARTED"))
    def test_catalogs(self):
        for ns,ops in FLAGS.items():
            p=launch(ns+"-catalog");self.assertEqual(p.returncode,0,p.stderr);self.assertFalse(p.stderr);c=json.loads(p.stdout)
            self.assertEqual({x["name"]:tuple(x["required_flags"]) for x in c["operations"]},{k:tuple("--"+f for f in v) for k,v in ops.items()})
            for k in ("execution_authorized","reservation_release_authorized","nonce_reset_authorized","private_key_accepted"):self.assertFalse(c[k])
            self.assertEqual(c["independent_historical_acceptance"],"NOT_PROVEN");self.assertEqual(c["live_nonce_state"],"NOT_VERIFIED")
    def test_namespace(self):
        for ns,ops in FLAGS.items():
            for op in ops:
                for prefix in ((),(S if ns==P else P,),("evidence-chain-archive-admission",)):
                    self.denied(launch(*prefix,op),"UNKNOWN_OPERATION")
    def test_native(self):
        for ns,ops in FLAGS.items():
            for op in ops:self.denied(launch("--backend","native",ns,op),"NATIVE_ADMISSION_EVIDENCE_NOT_ADMITTED")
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
                    if k.endswith("-pin") or k=="nonce":
                        a=fake(keys);a[k]="bad";self.denied(call(ns,op,a),"INVALID_PIN_FORMAT")
    def test_no_authority_extension(self):
        for ns in FLAGS:
            for op in ("reset-nonce","release","retry","delete","execute","sign","force-accept"):self.denied(launch(ns,op),"UNKNOWN_OPERATION")
class RealRoutes(unittest.TestCase):
    def fixture(self,cls,name):
        f=cls(name);self.addCleanup(f.doCleanups);f.setUp();return f
    def verdict(self,p,rc,status):
        self.assertEqual(p.returncode,rc,(p.stdout,p.stderr));self.assertFalse(p.stderr,p.stderr);r=json.loads(p.stdout);self.assertEqual(r["status"],status)
        self.assertIs(r["execution_authorized"],False);self.assertEqual(r["production"],"NOT_AUTHORIZED")
        for k in ("reservation_release_authorized","nonce_reset_authorized","automatic_retry"):
            if k in r:self.assertIs(r[k],False)
        return r
    def blocked(self,p):return self.verdict(p,3,"UNCERTAIN_BLOCKED")
    def pack(self,f):
        return self.verdict(call(P,"pack-admission-evidence",f.t.args(output=f.output,receipt_pin=f.receipt_pin)),0,"ADMISSION_EVIDENCE_PACKED")
    def prepare(self,f):
        a=f.t.t.args();a.update(f.common())
        return self.verdict(call(S,"prepare-recipient-ack",a),0,"ACK_PREPARED_UNSIGNED")
    def test_real_pack_verify_relocated(self):
        f=self.fixture(historical.Evidence,"test_01_real_acceptance_evidence");f.accept()
        p=self.pack(f);before=f.output.read_bytes()
        v=self.verdict(call(P,"verify-admission-evidence",f.args(p["package_sha256"])),0,"ADMISSION_EVIDENCE_VERIFIED")
        self.assertEqual(v["record"],f.result["record"]);f.relocate()
        self.assertEqual(self.verdict(call(P,"verify-admission-evidence",f.args(p["package_sha256"])),0,"ADMISSION_EVIDENCE_VERIFIED"),v)
        self.assertEqual(f.output.read_bytes(),before)
    def test_bad_pins_and_no_overwrite(self):
        f=self.fixture(historical.Evidence,"test_01_real_acceptance_evidence");f.accept()
        self.blocked(call(P,"pack-admission-evidence",f.t.args(output=f.output,receipt_pin="0"*64)));self.assertFalse(f.output.exists())
        p=self.pack(f);before=f.output.read_bytes()
        self.blocked(call(P,"pack-admission-evidence",f.t.args(output=f.output,receipt_pin=f.receipt_pin)))
        self.blocked(call(P,"verify-admission-evidence",f.args(p["package_sha256"],receipt_pin="0"*64)))
        self.assertEqual(f.output.read_bytes(),before)
        pin=f.mutate(lambda o:o["members"].update({"statement.sig":"eA=="}))
        self.blocked(call(P,"verify-admission-evidence",f.args(pin)))
    def test_recipient_signature_and_portable_replay(self):
        f=self.fixture(signed.Ack,"test_01_real_recipient_ack")
        self.prepare(f);self.assertFalse(f.sig.exists());f.sign()
        before={p:p.read_bytes() for p in (f.t.output,f.ack,f.sig,f.public)}
        v=self.verdict(call(S,"verify-recipient-ack",f.args()),0,"RECIPIENT_ACCEPTANCE_SIGNATURE_VERIFIED")
        self.assertEqual(v["record"],f.t.result["record"]);self.assertEqual(v["crypto_signature"],"SSHSIG_ED25519_VERIFIED")
        f.t.relocate();self.assertEqual(self.verdict(call(S,"verify-recipient-ack",f.args()),0,"RECIPIENT_ACCEPTANCE_SIGNATURE_VERIFIED"),v)
        self.assertEqual({p:p.read_bytes() for p in before},before)
    def test_wrong_recipient_and_domain(self):
        f=self.fixture(signed.Ack,"test_01_real_recipient_ack")
        self.prepare(f);before=f.ack.read_bytes()
        f.sign(key=f.t.t.t.key);self.blocked(call(S,"verify-recipient-ack",f.args()))
        f.sign(namespace="nordoi-chain-archive@eddarsglobal");self.blocked(call(S,"verify-recipient-ack",f.args()))
        f.sign();self.blocked(call(S,"verify-recipient-ack",f.args(receiver_key_pin="0"*64)))
        self.verdict(call(S,"verify-recipient-ack",f.args()),0,"RECIPIENT_ACCEPTANCE_SIGNATURE_VERIFIED")
        a=f.t.t.args();a.update(f.common());self.blocked(call(S,"prepare-recipient-ack",a));self.assertEqual(f.ack.read_bytes(),before)
if __name__=="__main__":unittest.main(verbosity=2)
