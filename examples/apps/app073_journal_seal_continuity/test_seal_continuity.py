"""APP073 R4 new facade integration witnesses; historical fixtures only."""
import json,subprocess,sys,unittest,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
APPS=HERE.parent
REPO=HERE.parents[2]
FACADE=APPS/"app068_unified_runtime/agent_runtime.py"
sys.path.insert(0,str(APPS/"app040_journal_seal_continuity"))
import test_app040 as fixture
import continuity_app040 as app
SEAL="evidence-journal-seal";CONT="evidence-seal-continuity"
S=("registry-path","journal","contexts-file","output","contexts-pin")
C=("registry-path","journal","old-seal","new-seal","old-contexts","new-contexts","output","old-pin","new-pin","old-contexts-pin","new-contexts-pin")
FLAGS={SEAL:{"seal-journal":S,"verify-seal":S+("seal-pin",)},CONT:{"publish-transition":C,"verify-transition":C+("transition-pin",)}}
def launch(*args):return subprocess.run([sys.executable,"-I","-B","-S",str(FACADE),*map(str,args)],cwd=REPO,stdin=subprocess.DEVNULL,capture_output=True,timeout=60)
def flat(d):return [v for k,x in d.items() for v in ("--"+k,str(x))]
def call(ns,op,d):return launch(ns,op,*flat(d))
def fake(flags):return {f:("a"*64 if f.endswith("-pin") else "placeholder") for f in flags}
def snapshot(*roots):
    return {str(p):("DIR" if p.is_dir() else hashlib.sha256(p.read_bytes()).hexdigest()) for root in roots for p in root.rglob("*")}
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
            other=CONT if ns==SEAL else SEAL
            for op in flags:
                for prefix in ((),("evidence-conflict-journal",),("evidence-ack-registry",),(other,)):self.denied(launch(*prefix,op),"UNKNOWN_OPERATION")
    def test_native(self):
        for ns,code in ((SEAL,"NATIVE_JOURNAL_SEAL_NOT_ADMITTED"),(CONT,"NATIVE_SEAL_CONTINUITY_NOT_ADMITTED")):
            self.denied(launch("--backend","native",ns,next(iter(FLAGS[ns]))),code)
    def test_missing(self):
        for ns,flags in FLAGS.items():
            for op in flags:self.denied(call(ns,op,{}),"ARGUMENT_COUNT")
    def test_duplicate_flags(self):
        for ns,flags in FLAGS.items():
            for op,keys in flags.items():
                a=flat(fake(keys));a[-2]=a[0];self.denied(launch(ns,op,*a),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_unknown_flag(self):
        for ns,flags in FLAGS.items():
            for op,keys in flags.items():
                a=fake(keys);a["private-key"]=a.pop("output");self.denied(call(ns,op,a),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_pin_validation(self):
        for ns,flags in FLAGS.items():
            for op,keys in flags.items():
                for k in keys:
                    if k.endswith("-pin"):
                        a=fake(keys);a[k]="bad";self.denied(call(ns,op,a),"INVALID_PIN_FORMAT")
    def test_no_reset_retry_release(self):
        for ns in FLAGS:
            for op in ("reset-nonce","release","retry","delete","execute"):self.denied(launch(ns,op),"UNKNOWN_OPERATION")
class RealRoutes(unittest.TestCase):
    def fresh_seal(self):
        f=fixture.legacy.Seal("test_01_real_signed_journal_seal");self.addCleanup(f.doCleanups);f.setUp();return f
    def fresh_cont(self):
        f=fixture.Continuity("test_01_real_append_only_transition");self.addCleanup(f.doCleanups);f.setUp();return f
    def route(self,ns,op,args):return call(ns,op,{k.replace("_","-"):v for k,v in args.items()})
    def seal(self,f,**change):return self.route(SEAL,"seal-journal",f.args(**change))
    def verify_seal(self,f,pin,**change):return self.route(SEAL,"verify-seal",dict(f.args(**change),seal_pin=pin))
    def publish(self,f,**change):return self.route(CONT,"publish-transition",f.args(**change))
    def verify_transition(self,f,pin,**change):return self.route(CONT,"verify-transition",dict(f.args(**change),transition_pin=pin))
    def verdict(self,p,rc,status):
        self.assertEqual(p.returncode,rc,(p.stdout,p.stderr));self.assertFalse(p.stderr,p.stderr);r=json.loads(p.stdout)
        self.assertEqual(r["status"],status)
        for k in ("execution_authorized","reservation_release_authorized","nonce_reset_authorized","automatic_retry"):self.assertFalse(r[k])
        return r
    def good(self,p,status):return self.verdict(p,0,status)
    def block(self,p):return self.verdict(p,3,"UNCERTAIN_BLOCKED")
    def test_real_seal_readonly_no_overwrite(self):
        f=self.fresh_seal();before=snapshot(f.t.journal,f.t.t.registry)
        r=self.good(self.seal(f),"JOURNAL_SEAL_CREATED");self.assertEqual(r["entry_count"],1)
        raw=f.output.read_bytes();self.assertEqual(hashlib.sha256(raw).hexdigest(),r["seal_sha256"])
        v=self.good(self.verify_seal(f,r["seal_sha256"]),"JOURNAL_SEAL_VERIFIED");self.assertEqual(v["inventory_sha256"],r["inventory_sha256"])
        self.block(self.seal(f));self.assertEqual(f.output.read_bytes(),raw);self.assertEqual(snapshot(f.t.journal,f.t.t.registry),before)
    def test_deleted_entry_refused(self):
        f=self.fresh_seal();r=self.good(self.seal(f),"JOURNAL_SEAL_CREATED");f.t.directory.rename(f.base/"removed")
        self.block(self.verify_seal(f,r["seal_sha256"]))
    def test_growth_invalidates_old_seal(self):
        f=self.fresh_seal();r=self.good(self.seal(f),"JOURNAL_SEAL_CREATED");f.t.make_conflict("1"*64);f.t.preserve()
        self.block(self.verify_seal(f,r["seal_sha256"]))
    def test_context_and_forged_seal(self):
        f=self.fresh_seal();self.block(self.seal(f,contexts_pin="0"*64));self.assertFalse(f.output.exists())
        r=self.good(self.seal(f),"JOURNAL_SEAL_CREATED");doc=json.loads(f.output.read_bytes());doc["entry_count"]=0;raw=app.portable.serialize(doc);f.output.write_bytes(raw)
        self.block(self.verify_seal(f,r["seal_sha256"]));self.block(self.verify_seal(f,app.transfer.sha(raw)))
    def test_real_transition_readonly_no_overwrite(self):
        f=self.fresh_cont();f.extend();before=snapshot(f.t.t.journal,f.t.t.t.registry)
        r=self.good(self.publish(f),"SEAL_TRANSITION_CREATED");self.assertEqual((r["preserved_entry_count"],r["new_entry_count"]),(1,1))
        raw=f.output.read_bytes();v=self.good(self.verify_transition(f,r["transition_sha256"]),"SEAL_TRANSITION_VERIFIED");self.assertEqual(v["transition_sha256"],r["transition_sha256"])
        self.assertEqual(v["fork_prevention"],"NOT_PROVEN");self.block(self.publish(f));self.assertEqual(f.output.read_bytes(),raw);self.assertEqual(snapshot(f.t.t.journal,f.t.t.t.registry),before)
    def test_no_growth_refused(self):
        f=self.fresh_cont();f.new=f.t.seal(output=f.new_seal);self.block(self.publish(f));self.assertFalse(f.output.exists())
    def test_replacement_refused(self):
        f=self.fresh_cont();f.old_entry.rename(f.t.base/"removed-old");f.extend();self.block(self.publish(f));self.assertFalse(f.output.exists())
    def test_transition_pin_and_tamper(self):
        f=self.fresh_cont();f.extend();self.block(self.publish(f,old_pin="0"*64));self.block(self.publish(f,new_pin="0"*64));self.assertFalse(f.output.exists())
        r=self.good(self.publish(f),"SEAL_TRANSITION_CREATED");doc=json.loads(f.output.read_bytes());doc["preserved_entry_count"]=0;raw=app.portable.serialize(doc);f.output.write_bytes(raw)
        self.block(self.verify_transition(f,r["transition_sha256"]));self.block(self.verify_transition(f,app.transfer.sha(raw)))
if __name__=="__main__":unittest.main(verbosity=2)
