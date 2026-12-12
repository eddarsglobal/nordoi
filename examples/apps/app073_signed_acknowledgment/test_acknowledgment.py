"""APP073 R2 new scoped facade witnesses, no historical suite replay."""
import hashlib,json,subprocess,sys,unittest
from pathlib import Path
HERE=Path(__file__).resolve().parent
APPS=HERE.parent
REPO=HERE.parents[2]
FACADE=APPS/"app068_unified_runtime/agent_runtime.py"
sys.path.insert(0,str(APPS/"app036_signed_reception_ack"))
import test_app036 as fixture
import ack_app036 as app
PREP=("registry","packet","target","transfer-pin","archive-pin","sender","receiver","nonce","key-pin","public-key","signed-statement","signature","receiver-key-pin","challenge-pin","ack")
VERIFY=("sender","receiver","nonce","transfer-pin","archive-pin","key-pin","receiver-key-pin","challenge-pin","ack","ack-signature","receiver-public-key")
FLAGS={"prepare-ack":PREP,"verify-ack":VERIFY}
def launch(*args):
    return subprocess.run([sys.executable,"-I","-B","-S",str(FACADE),*map(str,args)],cwd=REPO,stdin=subprocess.DEVNULL,capture_output=True,timeout=90)
def flat(d):return [v for k,x in d.items() for v in ("--"+k,str(x))]
def call(op,d):return launch("evidence-acknowledgment",op,*flat(d))
def fake(flags):return {f:("a"*64 if f.endswith("-pin") or f=="nonce" else "placeholder") for f in flags}
class Dispatcher(unittest.TestCase):
    def denied(self,p,code):
        self.assertEqual(p.returncode,2,(p.stdout,p.stderr));self.assertFalse(p.stderr);r=json.loads(p.stdout)
        self.assertEqual((r["error_code"],r["publication"]),(code,"NOT_STARTED"))
    def test_catalog(self):
        p=launch("evidence-acknowledgment-catalog");self.assertEqual(p.returncode,0,p.stderr);c=json.loads(p.stdout)
        self.assertEqual({x["name"]:tuple(x["required_flags"]) for x in c["operations"]},{k:tuple("--"+f for f in v) for k,v in FLAGS.items()})
        self.assertFalse(c["execution_authorized"]);self.assertFalse(c["current_remote_state_proven"]);self.assertEqual(c["ack_replay_prevention"],"NOT_IMPLEMENTED")
    def test_namespace(self):
        for prefix in ((),("trust",),("trust-lifecycle",),("recovery",),("recovery-custody",),("recovery-reservation",),("recovery-archive",),("evidence-transfer",),("evidence-reception",),("evidence-bound-reception",)):
            for op in FLAGS:self.denied(launch(*prefix,op),"UNKNOWN_OPERATION")
    def test_native(self):
        self.denied(launch("--backend","native","evidence-acknowledgment","verify-ack"),"NATIVE_ACKNOWLEDGMENT_NOT_ADMITTED")
    def test_missing(self):
        for op in FLAGS:self.denied(call(op,{}),"ARGUMENT_COUNT")
    def test_duplicate(self):
        for op,flags in FLAGS.items():
            a=flat(fake(flags));a[-2]=a[0];self.denied(launch("evidence-acknowledgment",op,*a),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_private_key_refused(self):
        for op,flags in FLAGS.items():
            a=fake(flags);a["private-key"]=a.pop("ack");self.denied(call(op,a),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_pins(self):
        for op,flags in FLAGS.items():
            for k in flags:
                if k.endswith("-pin") or k=="nonce":
                    a=fake(flags);a[k]="bad";self.denied(call(op,a),"INVALID_PIN_FORMAT")
    def test_no_reset_retry_release(self):
        for op in ("reset-nonce","release","retry","sign","execute"):self.denied(launch("evidence-acknowledgment",op),"UNKNOWN_OPERATION")
class RealRoutes(unittest.TestCase):
    def fixture(self):
        f=fixture.Ack("test_01_real_signed_ack");self.addCleanup(f.doCleanups);f.setUp();return f
    def prep(self,f,**change):
        a=f.t.args();a.update(receiver_key_pin=f.receiver_pin,challenge_pin=f.challenge_pin,ack=f.ack);a.update(change)
        return call("prepare-ack",{k.replace("_","-"):v for k,v in a.items()})
    def verify(self,f,**change):
        return call("verify-ack",{k.replace("_","-"):v for k,v in f.args(**change).items()})
    def good(self,p):
        self.assertEqual(p.returncode,0,(p.stdout,p.stderr));self.assertFalse(p.stderr,p.stderr);return json.loads(p.stdout)
    def block(self,p):
        self.assertEqual(p.returncode,3,(p.stdout,p.stderr));self.assertFalse(p.stderr,p.stderr);r=json.loads(p.stdout)
        self.assertEqual(r["status"],"BLOCK")
        for k in ("execution_authorized","reservation_release_authorized","nonce_reset_authorized","automatic_retry"):self.assertFalse(r[k])
    def complete(self,f):
        r=f.t.receive();p=self.good(self.prep(f));self.assertEqual(p["status"],"ACK_PREPARED_UNSIGNED")
        self.assertEqual(p["receipt_sha256"],app.transfer.sha(app.portable.serialize(r)));f.sign();return p
    def test_real_signed_roundtrip(self):
        f=self.fixture();p=self.complete(f);v=self.good(self.verify(f));self.assertEqual(v["status"],"RECIPIENT_ACK_SIGNATURE_VERIFIED");self.assertEqual(v["receipt_sha256"],p["receipt_sha256"]);self.assertEqual(v["recipient_asserted_native_jobs"],6)
        for k in ("remote_filesystem_independently_verified","current_remote_state_proven","execution_authorized","reservation_release_authorized","nonce_reset_authorized","automatic_retry"):self.assertFalse(v[k])
        self.assertEqual(v["ack_replay_prevention"],"NOT_IMPLEMENTED")
    def test_unreceived_refused(self):
        f=self.fixture();self.block(self.prep(f));self.assertFalse(f.ack.exists())
    def test_challenge_mismatch(self):
        f=self.fixture();f.t.receive();self.block(self.prep(f,challenge_pin="0"*64));self.assertFalse(f.ack.exists())
    def test_no_overwrite(self):
        f=self.fixture();self.complete(f);before=f.ack.read_bytes();self.block(self.prep(f));self.assertEqual(f.ack.read_bytes(),before)
    def test_wrong_recipient_pin(self):
        f=self.fixture();self.complete(f);self.block(self.verify(f,receiver_key_pin="0"*64))
    def test_wrong_signature_namespace(self):
        f=self.fixture();self.complete(f);f.sign(namespace="wrong-domain");self.block(self.verify(f))
    def test_tampered_receipt(self):
        f=self.fixture();self.complete(f);o=json.loads(f.ack.read_bytes());o["receipt_sha256"]="0"*64;f.ack.write_bytes(app.portable.serialize(o));self.block(self.verify(f))
    def test_remote_destination_unavailable(self):
        f=self.fixture();self.complete(f);f.t.target.rename(f.t.parent/"unavailable");v=self.good(self.verify(f));self.assertFalse(v["current_remote_state_proven"])
if __name__=="__main__":unittest.main(verbosity=2)
