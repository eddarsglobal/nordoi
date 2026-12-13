"""APP074 R3: new facade-only witnesses for portable and signed archives."""
import base64,json,subprocess,sys,unittest,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
APPS=HERE.parent
REPO=HERE.parents[2]
FACADE=APPS/"app068_unified_runtime/agent_runtime.py"
sys.path.insert(0,str(APPS/"app044_signed_chain_archive"))
import test_app044 as signed
import signed_app044 as app
A="evidence-chain-archive";S="evidence-signed-chain-archive"
AF=("successors","evidence-root","plan-file","output","plan-pin","anchor-pin")
VF=("output","archive-pin","source-plan-pin","anchor-pin")
SF=("archive","statement","sender","receiver","nonce","key-pin","archive-pin","source-plan-pin","anchor-pin","head-pin")
FLAGS={A:{"create-archive":AF,"verify-archive":VF},S:{"prepare-statement":SF,"verify-signed-archive":SF+("signature","public-key")}}
def launch(*args):
    return subprocess.run([sys.executable,"-I","-B","-S",str(FACADE),*map(str,args)],cwd=REPO,stdin=subprocess.DEVNULL,capture_output=True,timeout=100)
def flat(d):return [v for k,x in d.items() for v in ("--"+k.replace("_","-"),str(x))]
def call(ns,op,d):return launch(ns,op,*flat(d))
def fake(flags):return {f:"a"*64 if f.endswith("-pin") or f=="nonce" else "placeholder" for f in flags}
class Dispatcher(unittest.TestCase):
    def denied(self,p,code):
        self.assertEqual(p.returncode,2,(p.stdout,p.stderr));self.assertFalse(p.stderr)
        r=json.loads(p.stdout);self.assertEqual((r["error_code"],r["publication"]),(code,"NOT_STARTED"))
    def test_catalogs(self):
        for ns,flags in FLAGS.items():
            p=launch(ns+"-catalog");self.assertEqual(p.returncode,0,p.stderr);self.assertFalse(p.stderr);c=json.loads(p.stdout)
            self.assertEqual({x["name"]:tuple(x["required_flags"]) for x in c["operations"]},{k:tuple("--"+f for f in v) for k,v in flags.items()})
            for k in ("execution_authorized","reservation_release_authorized","nonce_reset_authorized"):self.assertFalse(c[k])
            self.assertEqual(c["global_antirollback"],"NOT_PROVEN")
            self.assertEqual(c["nonce_consumption"],"NOT_IMPLEMENTED")
    def test_namespace(self):
        for ns,flags in FLAGS.items():
            for op in flags:
                for prefix in ((),("evidence-seal-chain",),(S if ns==A else A,)):self.denied(launch(*prefix,op),"UNKNOWN_OPERATION")
    def test_native(self):
        for ns,code in ((A,"NATIVE_CHAIN_ARCHIVE_NOT_ADMITTED"),(S,"NATIVE_SIGNED_CHAIN_ARCHIVE_NOT_ADMITTED")):
            self.denied(launch("--backend","native",ns,next(iter(FLAGS[ns]))),code)
    def test_missing(self):
        for ns,flags in FLAGS.items():
            for op in flags:self.denied(call(ns,op,{}),"ARGUMENT_COUNT")
    def test_duplicate(self):
        for ns,flags in FLAGS.items():
            for op,keys in flags.items():
                a=flat(fake(keys));a[-2]=a[0];self.denied(launch(ns,op,*a),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_unknown_flag(self):
        for ns,flags in FLAGS.items():
            for op,keys in flags.items():
                a=fake(keys);a["private-key"]=a.pop(keys[0]);self.denied(call(ns,op,a),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_pins(self):
        for ns,flags in FLAGS.items():
            for op,keys in flags.items():
                for k in keys:
                    if k.endswith("-pin") or k=="nonce":
                        a=fake(keys);a[k]="bad";self.denied(call(ns,op,a),"INVALID_PIN_FORMAT")
    def test_no_authority_extension(self):
        for ns in FLAGS:
            for op in ("reset-nonce","release","retry","delete","execute","sign","admit"):self.denied(launch(ns,op),"UNKNOWN_OPERATION")
class RealRoutes(unittest.TestCase):
    def archive(self):
        f=signed.legacy.Archive("test_01_real_portable_replay");self.addCleanup(f.doCleanups);f.setUp();return f
    def signed(self):
        f=signed.Signed("test_01_real_signed_archive");self.addCleanup(f.doCleanups);f.setUp();return f
    def verdict(self,p,rc,status):
        self.assertEqual(p.returncode,rc,(p.stdout,p.stderr));self.assertFalse(p.stderr,p.stderr);r=json.loads(p.stdout);self.assertEqual(r["status"],status)
        self.assertIs(r["execution_authorized"],False);self.assertEqual(r["production"],"NOT_AUTHORIZED")
        for k in ("reservation_release_authorized","nonce_reset_authorized","automatic_retry"):
            if k in r:self.assertIs(r[k],False)
        return r
    def block(self,p):return self.verdict(p,3,"UNCERTAIN_BLOCKED")
    def create(self,f,**change):
        a=dict(f.t.args(),output=f.output);a.update(change);return call(A,"create-archive",a)
    def verify(self,f,pin,**change):
        a=dict(output=f.output,archive_pin=pin,source_plan_pin=f.t.pin,anchor_pin=f.t.anchor);a.update(change);return call(A,"verify-archive",a)
    def prepare(self,f,**change):return call(S,"prepare-statement",f.args(**change))
    def verify_signed(self,f,**change):return call(S,"verify-signed-archive",f.args(signature=f.sig,public_key=f.public,**change))
    def test_portable_relocation_no_overwrite(self):
        f=self.archive();(f.base/"private-secret").write_bytes(b"not-evidence")
        r=self.verdict(self.create(f),0,"CHAIN_ARCHIVE_CREATED");raw=f.output.read_bytes();self.assertEqual(hashlib.sha256(raw).hexdigest(),r["archive_sha256"])
        self.assertFalse(any("private" in k or base64.b64decode(v)==b"not-evidence" for k,v in json.loads(raw)["files"].items()))
        self.block(self.create(f));self.assertEqual(f.output.read_bytes(),raw)
        f.t.t.successors.rename(f.base/"detached-successors");f.t.first_journal.rename(f.base/"detached-history");f.t.plan.rename(f.base/"detached-plan")
        v=self.verdict(self.verify(f,r["archive_sha256"]),0,"CHAIN_ARCHIVE_VERIFIED");self.assertEqual((v["transition_count"],v["head_sha256"]),(2,f.t.head));self.assertFalse(v["original_locations_required"]);self.assertEqual(f.output.read_bytes(),raw)
    def test_archive_bad_pins_and_member_rejected(self):
        f=self.archive();r=self.verdict(self.create(f),0,"CHAIN_ARCHIVE_CREATED");pin=r["archive_sha256"]
        self.block(self.verify(f,pin,anchor_pin="0"*64));self.block(self.verify(f,pin,source_plan_pin="0"*64));self.block(self.verify(f,"0"*64))
        obj=json.loads(f.output.read_bytes());obj["files"]["../escape"]="eA==";raw=app.portable.serialize(obj);f.output.write_bytes(raw)
        self.block(self.verify(f,hashlib.sha256(raw).hexdigest()));self.assertEqual(f.output.read_bytes(),raw)
    def test_real_signed_archive_and_wrong_domain(self):
        f=self.signed();r=self.verdict(self.prepare(f),0,"STATEMENT_PREPARED_UNSIGNED");self.assertEqual(hashlib.sha256(f.message.read_bytes()).hexdigest(),r["statement_sha256"])
        f.sign();paths=(f.t.output,f.message,f.sig,f.public);before={p:p.read_bytes() for p in paths}
        v=self.verdict(self.verify_signed(f),0,"SIGNED_CHAIN_ARCHIVE_VERIFIED");self.assertEqual(v["crypto_signature"],"SSHSIG_ED25519_VERIFIED");self.assertEqual(v["nonce_consumption"],"NOT_IMPLEMENTED")
        for change in (dict(key_pin="0"*64),dict(nonce="b"*64),dict(receiver="other")):self.block(self.verify_signed(f,**change))
        self.assertEqual({p:p.read_bytes() for p in paths},before)
        f.sign(namespace="nordoi-transfer@eddarsglobal");self.block(self.verify_signed(f))
    def test_statement_bad_head_no_overwrite_and_tamper(self):
        f=self.signed();self.block(self.prepare(f,head_pin="0"*64));self.assertFalse(f.message.exists())
        self.verdict(self.prepare(f),0,"STATEMENT_PREPARED_UNSIGNED");raw=f.message.read_bytes();self.block(self.prepare(f));self.assertEqual(f.message.read_bytes(),raw)
        f.sign();doc=json.loads(raw);doc["head_sha256"]="0"*64;f.message.write_bytes(app.portable.serialize(doc));self.block(self.verify_signed(f))
if __name__=="__main__":unittest.main(verbosity=2)
