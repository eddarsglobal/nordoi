"""APP068 R4 targeted native continuation, facade and evidence qualification."""
import hashlib,json,os,shutil,subprocess,sys,tempfile,time,unittest
from pathlib import Path
HERE=Path(__file__).resolve().parent
APPS=HERE.parent
sys.path.insert(0,str(APPS/"app007_pinned_replay"))
import verify_app007 as pinned
ENGINE=Path(os.environ["NORDOI_R4_ENGINE"])
SOURCE=APPS/"app003_integrated_quality/src"
FACADE=APPS/"app068_unified_runtime/agent_runtime.py"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def node(k,d=(),g="always"):return {"key_code":k,"depends_on":list(d),"gate":g}
def rows(p):return [json.loads(x) for x in p.stdout.splitlines()]
def tree(p):return {str(f.relative_to(p)):f.read_bytes() for f in p.rglob("*") if f.is_file()}
def run(cmd):return subprocess.run(list(map(str,cmd)),capture_output=True,timeout=180)
class Continuation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ep=sha(ENGINE);cls.sp=pinned.source_tree_sha256(SOURCE)
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="nordoi_r4_");self.addCleanup(self.temp.cleanup)
        self.base=Path(self.temp.name);self.root=self.base/"out";self.root.mkdir()
        self.plan=self.base/"plan.json";self.prefix=self.base/"prefix.jsonl"
        self.plan.write_text(json.dumps({"schema":"NORDOI_AGENT_DAG_V1","nodes":[node(73),node(59),node(60,(1,2),"all_committed"),node(80,(3,),"all_approved")]}))
    def command(self,root=None,stop=None,prefix=False,pp=None):
        cmd=[ENGINE,"agent-dag-native",self.plan,SOURCE,"--grant-output-dir",root or self.root,"--expected-engine-sha256",self.ep,"--expected-source-sha256",self.sp,"--expected-plan-sha256",sha(self.plan)]
        if stop is not None:cmd+=["--stop-after",stop]
        if prefix:cmd+=["--prefix-events",self.prefix,"--expected-prefix-sha256",pp or sha(self.prefix)]
        return cmd
    def native(self,**kw):
        env=dict(os.environ);env["PATH"]="/nonexistent-nordoi-r4-native"
        return subprocess.run(list(map(str,self.command(**kw))),env=env,capture_output=True,timeout=180)
    def good(self,p):
        self.assertEqual(p.returncode,0,(p.stdout,p.stderr));return rows(p)
    def checkpoint(self,stop=2):
        p=self.native(stop=stop);self.good(p);self.prefix.write_bytes(p.stdout);return tree(self.root)
    def resume(self,**kw):return self.native(prefix=True,**kw)
    def deny(self,p,before):
        self.assertEqual(p.returncode,2,(p.stdout,p.stderr));self.assertEqual(rows(p)[0]["publication"],"NOT_STARTED");self.assertEqual(tree(self.root),before)
    def legacy(self,op,root=None,extra=()):
        cmd=[sys.executable,"-I","-B","-S",FACADE,op,"--engine",ENGINE,"--source-root",SOURCE,"--expected-engine-sha256",self.ep,"--expected-source-sha256",self.sp,"--plan",self.plan,"--grant-output-dir",root or self.root,*extra]
        return run(cmd)
    def facade(self,op,root=None,extra=(),ep=None):
        return run([sys.executable,"-I","-B","-S",FACADE,"--backend","native",op,"--engine",ENGINE,"--source-root",SOURCE,"--expected-engine-sha256",ep or self.ep,"--expected-source-sha256",self.sp,"--plan",self.plan,"--grant-output-dir",root or self.root,"--expected-plan-sha256",sha(self.plan),*extra])
    def audit(self,raw,root=None):
        path=self.base/"audit.jsonl";path.write_bytes(raw)
        p=run([sys.executable,"-I","-B","-S",APPS/"app010_readonly_dag_audit/audit_app010.py","--dag-root",root or self.root,"--plan",self.plan,"--events",path,"--expected-plan-sha256",sha(self.plan)])
        self.assertEqual(self.good(p)[0]["status"],"PASS")
    def mutate(self,change):
        v=[json.loads(l) for l in self.prefix.read_bytes().splitlines()];change(v)
        self.prefix.write_text("".join(json.dumps(x)+"\n" for x in v))
    def test_01_native_suffix_and_parity(self):
        old=self.checkpoint();raw=self.prefix.read_bytes()
        p=self.resume();suffix=self.good(p);self.assertEqual([x["step"] for x in suffix],[3,4])
        self.assertEqual(self.prefix.read_bytes(),raw)
        self.assertEqual({k:tree(self.root)[k] for k in old},old)
        ref=self.base/"ref";ref.mkdir();q=self.native(root=ref);self.assertEqual([json.loads(l) for l in (raw+p.stdout).splitlines()],self.good(q))
        self.assertEqual(tree(self.root),tree(ref));self.audit(raw+p.stdout)
    def test_02_crlf_suffix(self):
        self.checkpoint();self.prefix.write_bytes(self.prefix.read_bytes().replace(b"\n",b"\r\n"))
        p=self.resume();self.good(p);self.assertTrue(all(x.endswith(b"\r") for x in p.stdout.split(b"\n")[:-1]));self.audit(self.prefix.read_bytes()+p.stdout)
    def test_03_facade_dag(self):
        p=self.facade("dag");self.good(p);self.audit(p.stdout)
    def test_04_facade_checkpoint_resume(self):
        p=self.facade("checkpoint",extra=("--stop-after",2));self.good(p);self.prefix.write_bytes(p.stdout)
        q=self.facade("resume-dag",extra=("--prefix-events",self.prefix,"--expected-prefix-sha256",sha(self.prefix)))
        self.assertEqual([x["step"] for x in self.good(q)],[3,4]);self.audit(p.stdout+q.stdout)
    def test_05_legacy_checkpoint_native_resume(self):
        p=self.legacy("checkpoint",extra=("--expected-plan-sha256",sha(self.plan),"--stop-after",2));self.good(p);self.prefix.write_bytes(p.stdout)
        q=self.resume();self.good(q);self.audit(p.stdout+q.stdout)
    def test_06_bad_prefix_pin(self):
        old=self.checkpoint();self.deny(self.resume(pp="0"*64),old)
    def test_07_tampered_published_bytes(self):
        self.checkpoint();(self.root/"job-0001/quality-decision/decision.txt").write_text("different")
        self.deny(self.resume(),tree(self.root))
    def test_08_wrong_step(self):
        old=self.checkpoint();self.mutate(lambda v:v[1].update(step=1));self.deny(self.resume(),old)
    def test_09_contradictory_receipt(self):
        old=self.checkpoint();self.mutate(lambda v:v[0]["native_receipt"].update(decision=0));self.deny(self.resume(),old)
    def test_10_extra_root(self):
        self.checkpoint();(self.root/"unexpected").write_text("preserve");self.deny(self.resume(),tree(self.root))
    def test_11_duplicate_field(self):
        old=self.checkpoint();self.prefix.write_bytes(self.prefix.read_bytes().replace(b'"step":1',b'"step":1,"step":1',1));self.deny(self.resume(),old)
    def test_12_uncertain_prefix(self):
        old=self.checkpoint();self.mutate(lambda v:v[1].update(status="ERROR"));self.deny(self.resume(),old)
    def test_13_completed_prefix(self):
        p=self.native();self.good(p);self.prefix.write_bytes(p.stdout);self.deny(self.resume(),tree(self.root))
    def test_14_skipped_prefix(self):
        self.plan.write_text(json.dumps({"schema":"NORDOI_AGENT_DAG_V1","nodes":[node(59),node(73,(1,),"all_approved"),node(60,(1,),"all_rejected")]}))
        self.checkpoint();self.assertEqual([x["status"] for x in map(json.loads,self.prefix.read_text().splitlines())],["COMMITTED","SKIPPED"])
        p=self.resume();self.assertEqual([x["step"] for x in self.good(p)],[3]);self.audit(self.prefix.read_bytes()+p.stdout)
    def test_15_independent_gate_denial(self):
        old=self.checkpoint();self.mutate(lambda v:v[0].update(job="job-0002"))
        self.deny(self.facade("resume-dag",extra=("--prefix-events",self.prefix,"--expected-prefix-sha256",sha(self.prefix))),old)
    def test_16_catalog_unchanged(self):
        p=run([sys.executable,"-I","-B","-S",FACADE,"catalog"]);v=self.good(p)[0]
        self.assertEqual(len(v["operations"]),17);self.assertEqual(set(v["native_backend"]["operations"]),{"dag","checkpoint","resume-dag"})
    def test_17_no_silent_fallback(self):
        p=run([sys.executable,"-I","-B","-S",FACADE,"--backend","native","verify-portable"])
        self.assertEqual(p.returncode,2);self.assertEqual(rows(p)[0]["error_code"],"NATIVE_OPERATION_NOT_ADMITTED")
    def test_18_native_engine_pin_before_launch(self):
        self.deny(self.facade("dag",ep="0"*64),{})
if __name__=="__main__":unittest.main()
