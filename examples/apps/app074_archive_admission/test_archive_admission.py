"""APP074 R4: new facade-only witnesses for exclusive local archive admission."""
import json,re,subprocess,sys,unittest,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
APPS=HERE.parent
REPO=HERE.parents[2]
FACADE=APPS/"app068_unified_runtime/agent_runtime.py"
sys.path.insert(0,str(APPS/"app045_archive_nonce_admission"))
import test_app045 as historical
import admission_app045 as app
N="evidence-chain-archive-admission"
I=("challenges","sender","receiver","key-pin","archive-pin","source-plan-pin","anchor-pin","head-pin")
A=I+("nonce","archive","statement","signature","public-key")
FLAGS={"issue-challenge":I,"accept-archive":A,"audit-admission":A}
def flat(d):return [v for k,x in d.items() for v in ("--"+k.replace("_","-"),str(x))]
def command(*args):return [sys.executable,"-I","-B","-S",str(FACADE),*map(str,args)]
def launch(*args):
    return subprocess.run(command(*args),cwd=REPO,stdin=subprocess.DEVNULL,capture_output=True,timeout=100)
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
        for k in ("execution_authorized","reservation_release_authorized","nonce_reset_authorized"):self.assertFalse(c[k])
        self.assertEqual(c["distributed_anti_replay"],"NOT_PROVEN");self.assertEqual(c["global_antirollback"],"NOT_PROVEN")
    def test_namespace(self):
        for op in FLAGS:
            for prefix in ((),("evidence-seal-chain",),("evidence-chain-archive",),("evidence-signed-chain-archive",)):
                self.denied(launch(*prefix,op),"UNKNOWN_OPERATION")
    def test_native(self):
        for op in FLAGS:self.denied(launch("--backend","native",N,op),"NATIVE_CHAIN_ARCHIVE_ADMISSION_NOT_ADMITTED")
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
        for op in ("reset-nonce","release","retry","delete","execute","sign","force-accept"):self.denied(launch(N,op),"UNKNOWN_OPERATION")
        a=fake(I);a["nonce"]="b"*64;self.denied(call("issue-challenge",a),"ARGUMENT_COUNT")
class RealRoutes(unittest.TestCase):
    def fixture(self):
        f=historical.Admission("test_01_real_acceptance_and_audit");self.addCleanup(f.doCleanups);f.setUp();return f
    def verdict(self,p,rc,status):
        self.assertEqual(p.returncode,rc,(p.stdout,p.stderr));self.assertFalse(p.stderr,p.stderr);r=json.loads(p.stdout);self.assertEqual(r["status"],status)
        self.assertIs(r["execution_authorized"],False);self.assertEqual(r["production"],"NOT_AUTHORIZED")
        for k in ("reservation_release_authorized","nonce_reset_authorized","automatic_retry"):
            if k in r:self.assertIs(r[k],False)
        return r
    def block(self,p):return self.verdict(p,3,"UNCERTAIN_BLOCKED")
    def issue_args(self,f):return {k:v for k,v in f.args().items() if k not in ("nonce","archive","statement","signature","public_key")}
    def test_real_issue_accept_audit_replay(self):
        f=self.fixture()
        issued=self.verdict(call("issue-challenge",self.issue_args(f)),0,"ARCHIVE_CHALLENGE_ISSUED")
        nonce=issued["nonce"];self.assertRegex(nonce,r"^[0-9a-f]{64}$");self.assertNotEqual(nonce,f.nonce)
        folder=f.challenges/nonce;self.assertEqual(hashlib.sha256((folder/"CHALLENGE.json").read_bytes()).hexdigest(),issued["challenge_sha256"])
        self.block(call("accept-archive",f.args(nonce=nonce)));self.assertFalse((folder/"consumed").exists())
        r=self.verdict(call("accept-archive",f.args()),0,"SIGNED_ARCHIVE_ACCEPTED_ONCE")
        self.assertEqual(r["record"]["challenge_sha256"],f.issued["challenge_sha256"]);before=snapshot(f.challenges)
        v=self.verdict(call("audit-admission",f.args()),0,"ARCHIVE_ACCEPTANCE_VERIFIED");self.assertEqual(v["record"],r["record"])
        self.block(call("accept-archive",f.args()));self.assertEqual(snapshot(f.challenges),before)
    def test_two_competing_facade_receivers(self):
        f=self.fixture()
        cmd=command(N,"accept-archive",*flat(f.args()))
        ps=[subprocess.Popen(cmd,cwd=REPO,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE) for _ in range(2)]
        try:
            outs=[p.communicate(timeout=90) for p in ps]
            self.assertEqual(sorted(p.returncode for p in ps),[0,3],outs)
            rows=[json.loads(o[0]) for o in outs];self.assertEqual({r["status"] for r in rows},{"SIGNED_ARCHIVE_ACCEPTED_ONCE","UNCERTAIN_BLOCKED"});self.assertFalse(any(o[1] for o in outs))
            before=snapshot(f.challenges);v=self.verdict(call("audit-admission",f.args()),0,"ARCHIVE_ACCEPTANCE_VERIFIED")
            self.assertEqual(v["record"],next(r["record"] for r in rows if r["status"]=="SIGNED_ARCHIVE_ACCEPTED_ONCE"));self.assertEqual(snapshot(f.challenges),before)
        finally:
            for p in ps:
                if p.poll() is None:p.kill();p.communicate()
    def test_invalid_signature_context_before_consumption(self):
        f=self.fixture();self.block(call("accept-archive",f.args(nonce="0"*64)));self.block(call("accept-archive",f.args(receiver="other")));self.assertFalse(f.marker.exists())
        f.t.sign(namespace="wrong-domain");self.block(call("accept-archive",f.args()));self.assertFalse(f.marker.exists())
        f.t.sign();self.verdict(call("accept-archive",f.args()),0,"SIGNED_ARCHIVE_ACCEPTED_ONCE")
    def test_incomplete_marker_and_tampered_receipt(self):
        f=self.fixture();f.marker.mkdir();before=snapshot(f.challenges)
        self.block(call("accept-archive",f.args()));self.block(call("audit-admission",f.args()));self.assertEqual(snapshot(f.challenges),before)
        g=self.fixture();self.verdict(call("accept-archive",g.args()),0,"SIGNED_ARCHIVE_ACCEPTED_ONCE")
        (g.marker/"COMPLETE.json").write_bytes(b"{}");before=snapshot(g.challenges)
        self.block(call("audit-admission",g.args()));self.block(call("accept-archive",g.args()));self.assertEqual(snapshot(g.challenges),before)
if __name__=="__main__":unittest.main(verbosity=2)
