"""APP072 R2 new facade witnesses. Historic suites not executed."""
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
sys.path.insert(0,str(APPS/"app031_pinned_evidence_transfer"))
import test_app031 as fixture
sys.path.insert(0,str(APPS/"app032_signed_evidence_transfer"))
import test_app032 as signed_fixture
EXPORT=("archive","packet","archive-pin")
RECEIVE=("packet","target","archive-pin","transfer-pin")
PREPARE=("packet","target","transfer-pin","archive-pin","sender","receiver","nonce","key-pin")
SIGNED=PREPARE+("public-key","signed-statement","signature")
FLAGS={"export":EXPORT,"receive":RECEIVE,"prepare-signed":PREPARE,"receive-signed":SIGNED}
def digest(b):return hashlib.sha256(b).hexdigest()
def inv(path):
    return {p.relative_to(path).as_posix():("DIR" if p.is_dir() else digest(p.read_bytes())) for p in path.rglob("*")}
def flat(a):return [v for k,x in a.items() for v in ("--"+k,str(x))]
def launch(*args):
    return subprocess.run([sys.executable,"-I","-B","-S",str(FACADE),*map(str,args)],
        cwd=REPO,stdin=subprocess.DEVNULL,capture_output=True,timeout=120)
def call(op,a):return launch("evidence-transfer",op,*flat(a))
def fake(flags):return {f:("a"*64 if f.endswith("-pin") or f=="nonce" else "placeholder") for f in flags}
class Dispatcher(unittest.TestCase):
    def denied(self,p,code):
        self.assertEqual(p.returncode,2,(p.stdout,p.stderr))
        self.assertFalse(p.stderr,p.stderr)
        r=json.loads(p.stdout)
        self.assertEqual((r["error_code"],r["publication"]),(code,"NOT_STARTED"))
    def test_catalog(self):
        p=launch("evidence-transfer-catalog");self.assertEqual(p.returncode,0,p.stderr)
        c=json.loads(p.stdout)
        self.assertEqual({x["name"]:tuple(x["required_flags"]) for x in c["operations"]},{k:tuple("--"+f for f in v) for k,v in FLAGS.items()})
        self.assertEqual((c["fallback"],c["automatic_retry"],c["automatic_resume"],c["production"]),("NONE","NONE","NONE","NOT_AUTHORIZED"))
        self.assertFalse(c["execution_authorized"]);self.assertFalse(c["reservation_release_authorized"])
    def test_namespace(self):
        for prefix in ((),("trust",),("trust-lifecycle",),("recovery",),("recovery-custody",),("recovery-reservation",),("recovery-archive",)):
            self.denied(launch(*prefix,"receive-signed"),"UNKNOWN_OPERATION")
    def test_native(self):
        self.denied(launch("--backend","native","evidence-transfer","receive-signed"),"NATIVE_TRANSFER_NOT_ADMITTED")
    def test_missing(self):
        for op in FLAGS:self.denied(call(op,{}),"ARGUMENT_COUNT")
    def test_duplicate(self):
        a=flat(fake(SIGNED));a[-2]=a[0]
        self.denied(launch("evidence-transfer","receive-signed",*a),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_unknown_flag(self):
        a=fake(SIGNED);a["private-key"]=a.pop("public-key")
        self.denied(call("receive-signed",a),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_export_pin(self):
        a=fake(EXPORT);a["archive-pin"]="not-a-pin";self.denied(call("export",a),"INVALID_PIN_FORMAT")
    def test_receive_pins(self):
        for k in ("archive-pin","transfer-pin"):
            a=fake(RECEIVE);a[k]="bad";self.denied(call("receive",a),"INVALID_PIN_FORMAT")
    def test_signed_pins_and_nonce(self):
        for op in ("prepare-signed","receive-signed"):
            for k in ("archive-pin","transfer-pin","key-pin","nonce"):
                a=fake(FLAGS[op]);a[k]="bad";self.denied(call(op,a),"INVALID_PIN_FORMAT")
    def test_no_private_key_input(self):
        a=fake(PREPARE);a["private-key"]="placeholder"
        self.denied(call("prepare-signed",a),"ARGUMENT_COUNT")
class RealRoutes(unittest.TestCase):
    def setup_fixture(self,signed=False):
        f=signed_fixture.SignedTransfer("test_01_actual_signature_and_native_evidence") if signed else fixture.Transfer("test_01_real_receiver_separate_process")
        self.addCleanup(f.doCleanups)
        f.setUp()
        return f
    def good(self,p):
        self.assertEqual(p.returncode,0,(p.stdout,p.stderr));self.assertFalse(p.stderr,p.stderr)
        return json.loads(p.stdout)
    def blocked(self,p):
        self.assertEqual(p.returncode,3,(p.stdout,p.stderr));self.assertFalse(p.stderr,p.stderr)
        r=json.loads(p.stdout);self.assertEqual(r["status"],"BLOCK")
        self.assertFalse(r["execution_authorized"]);self.assertFalse(r["reservation_release_authorized"]);self.assertFalse(r["automatic_retry"])
    def make_archive(self,f):return f.t.make()["archive_sha256"]
    def export(self,f):
        ap=self.make_archive(f)
        before=inv(f.archive)
        r=self.good(call("export",dict(zip(EXPORT,(f.archive,f.packet,ap)))))
        self.assertEqual(r["status"],"TRANSFER_EXPORTED")
        self.assertEqual(r["archive_sha256"],ap);self.assertEqual(r["transfer_sha256"],digest(f.packet.read_bytes()))
        self.assertEqual(r["verified_native_jobs"],6);self.assertFalse(r["execution_authorized"])
        self.assertEqual(inv(f.archive),before)
        return ap,r["transfer_sha256"]
    def signed_args(self,f):return {k.replace("_","-"):v for k,v in f.args().items()}
    def test_real_export_receive(self):
        f=self.setup_fixture();ap,tp=self.export(f)
        old=inv(f.archive);raw=f.packet.read_bytes()
        r=self.good(call("receive",dict(zip(RECEIVE,(f.packet,f.receiver,ap,tp)))))
        self.assertEqual((r["status"],r["verified_native_jobs"]),("TRANSFER_RECEIVED_VERIFIED",6))
        self.assertFalse(r["execution_authorized"]);self.assertFalse(r["reservation_release_authorized"])
        self.assertEqual(inv(f.archive),old);self.assertEqual(f.packet.read_bytes(),raw)
        self.assertEqual(inv(f.receiver),old)
    def test_wrong_transfer_pin(self):
        f=self.setup_fixture();ap,tp=self.export(f);before=inv(f.archive)
        self.blocked(call("receive",dict(zip(RECEIVE,(f.packet,f.receiver,ap,"0"*64)))))
        self.assertFalse(f.receiver.exists());self.assertEqual(inv(f.archive),before)
    def test_existing_packet_preserved(self):
        f=self.setup_fixture();ap=self.make_archive(f);f.packet.write_bytes(b"keep")
        self.blocked(call("export",dict(zip(EXPORT,(f.archive,f.packet,ap)))))
        self.assertEqual(f.packet.read_bytes(),b"keep")
    def test_signed_prepare_parity(self):
        f=self.setup_fixture(True);a=self.signed_args(f)
        a={k:a[k] for k in PREPARE};target=f.base/"facade-statement.json";a["target"]=target
        r=self.good(call("prepare-signed",a))
        self.assertEqual(target.read_bytes(),f.document.read_bytes());self.assertEqual(r,json.loads(f.document.read_bytes()))
        self.assertFalse(r["execution_authorized"])
    def test_real_signed_receive(self):
        f=self.setup_fixture(True);a=self.signed_args(f);before=inv(f.t.archive);packet=f.t.packet.read_bytes()
        r=self.good(call("receive-signed",a))
        self.assertEqual((r["status"],r["crypto_signature"],r["verified_native_jobs"]),("SIGNED_TRANSFER_VERIFIED","SSHSIG_ED25519_VERIFIED",6))
        self.assertTrue(r["nonce_matches_receiver_expectation"]);self.assertEqual(r["nonce_consumption"],"NOT_IMPLEMENTED")
        self.assertFalse(r["execution_authorized"]);self.assertFalse(r["reservation_release_authorized"])
        self.assertEqual(inv(f.t.receiver),before);self.assertEqual(inv(f.t.archive),before);self.assertEqual(f.t.packet.read_bytes(),packet)
    def test_wrong_receiver_no_publication(self):
        f=self.setup_fixture(True);a=self.signed_args(f);a["receiver"]="agent-c"
        self.blocked(call("receive-signed",a));self.assertFalse(f.t.receiver.exists())
    def test_wrong_signature_no_publication(self):
        f=self.setup_fixture(True);f.sign(namespace="nordoi-other")
        self.blocked(call("receive-signed",self.signed_args(f)));self.assertFalse(f.t.receiver.exists())
    def test_existing_signed_destination_preserved(self):
        f=self.setup_fixture(True);f.t.receiver.mkdir();p=f.t.receiver/"keep";p.write_bytes(b"keep")
        self.blocked(call("receive-signed",self.signed_args(f)));self.assertEqual(inv(f.t.receiver),{"keep":digest(b"keep")})
if __name__=="__main__":unittest.main(verbosity=2)
