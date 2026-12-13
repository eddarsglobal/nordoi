"""APP074 R2: new facade-only witnesses, real historical fixtures."""
import json,subprocess,sys,unittest,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
APPS=HERE.parent
REPO=HERE.parents[2]
FACADE=APPS/"app068_unified_runtime/agent_runtime.py"
sys.path.insert(0,str(APPS/"app042_verified_seal_chain"))
import test_app042 as chain
import chain_app042 as app
S="evidence-seal-successor";C="evidence-seal-chain"
SF=("successors","registry-path","journal","old-seal","new-seal","old-contexts","new-contexts","old-pin","new-pin","old-contexts-pin","new-contexts-pin","transition-pin")
CF=("successors","evidence-root","plan-file","plan-pin","anchor-pin")
FLAGS={S:{"accept-successor":SF,"audit-successor":SF},C:{"audit-chain":CF}}
def launch(*args):
    return subprocess.run([sys.executable,"-I","-B","-S",str(FACADE),*map(str,args)],cwd=REPO,stdin=subprocess.DEVNULL,capture_output=True,timeout=100)
def flat(d):return [v for k,x in d.items() for v in ("--"+k.replace("_","-"),str(x))]
def call(ns,op,d):return launch(ns,op,*flat(d))
def fake(flags):return {f:"a"*64 if f.endswith("-pin") else "placeholder" for f in flags}
def snapshot(root):
    return {p.relative_to(root).as_posix():"DIR" if p.is_dir() else hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob("*")}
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
    def test_namespace(self):
        for ns,flags in FLAGS.items():
            for op in flags:
                for prefix in ((),("evidence-seal-continuity",),(C if ns==S else S,)):self.denied(launch(*prefix,op),"UNKNOWN_OPERATION")
    def test_native(self):
        for ns,code in ((S,"NATIVE_SEAL_SUCCESSOR_NOT_ADMITTED"),(C,"NATIVE_SEAL_CHAIN_NOT_ADMITTED")):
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
                    if k.endswith("-pin"):
                        a=fake(keys);a[k]="bad";self.denied(call(ns,op,a),"INVALID_PIN_FORMAT")
    def test_no_authority_extension(self):
        for ns in FLAGS:
            for op in ("reset-nonce","release","retry","delete","execute","sign"):self.denied(launch(ns,op),"UNKNOWN_OPERATION")
class RealRoutes(unittest.TestCase):
    def successor(self):
        f=chain.legacy.Successor("test_01_real_successor_decision");self.addCleanup(f.doCleanups);f.setUp();return f
    def chain(self):
        f=chain.Chain("test_01_real_two_transition_chain");self.addCleanup(f.doCleanups);f.setUp();return f
    def verdict(self,p,rc,status):
        self.assertEqual(p.returncode,rc,(p.stdout,p.stderr));self.assertFalse(p.stderr,p.stderr);r=json.loads(p.stdout);self.assertEqual(r["status"],status)
        for k in ("execution_authorized","reservation_release_authorized","nonce_reset_authorized","automatic_retry"):self.assertFalse(r[k])
        return r
    def test_real_accept_audit_duplicate(self):
        f=self.successor();r=self.verdict(call(S,"accept-successor",f.args()),0,"SUCCESSOR_ACCEPTED_ONCE");before=snapshot(f.successors)
        v=self.verdict(call(S,"audit-successor",f.args()),0,"SUCCESSOR_DECISION_VERIFIED");self.assertEqual(v["record"],r["record"])
        self.verdict(call(S,"accept-successor",f.args()),3,"DUPLICATE_SUCCESSOR_BLOCKED");self.assertEqual(snapshot(f.successors),before)
    def test_real_alternative_refused(self):
        f=self.successor();a,b=f.alternatives();r=self.verdict(call(S,"accept-successor",f.args(**a)),0,"SUCCESSOR_ACCEPTED_ONCE");before=snapshot(f.successors)
        v=self.verdict(call(S,"accept-successor",f.args(**b)),3,"ALTERNATIVE_SUCCESSOR_BLOCKED");self.assertEqual(v["record"],r["record"])
        self.verdict(call(S,"audit-successor",f.args(**b)),3,"UNCERTAIN_BLOCKED");self.assertEqual(snapshot(f.successors),before)
    def test_bad_pin_and_incomplete_marker(self):
        f=self.successor();self.verdict(call(S,"accept-successor",f.args(transition_pin="0"*64)),3,"UNCERTAIN_BLOCKED");self.assertFalse(f.marker.exists())
        f.marker.mkdir();self.verdict(call(S,"accept-successor",f.args()),3,"UNCERTAIN_BLOCKED");self.verdict(call(S,"audit-successor",f.args()),3,"UNCERTAIN_BLOCKED");self.assertEqual(list(f.marker.iterdir()),[])
    def test_real_chain_readonly_and_tamper(self):
        f=self.chain();before=snapshot(f.t.successors)
        r=self.verdict(call(C,"audit-chain",f.args()),0,"LOCAL_CHAIN_VERIFIED");self.assertEqual((r["transition_count"],r["head_sha256"]),(2,f.head));self.assertEqual(snapshot(f.t.successors),before)
        self.verdict(call(C,"audit-chain",f.args(anchor_pin="0"*64)),3,"UNCERTAIN_BLOCKED")
        self.verdict(call(C,"audit-chain",f.args(plan_pin="0"*64)),3,"UNCERTAIN_BLOCKED")
        p=next(f.first_journal.rglob("conflict-ACK.sig"));p.write_bytes(b"invalid")
        self.verdict(call(C,"audit-chain",f.args()),3,"UNCERTAIN_BLOCKED");self.assertEqual(snapshot(f.t.successors),before)
if __name__=="__main__":unittest.main(verbosity=2)
