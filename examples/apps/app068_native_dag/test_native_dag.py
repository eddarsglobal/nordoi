"""R3: native execution only; Python used as independent test harness/reference."""
import hashlib,json,os,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
HERE=Path(__file__).resolve().parent
APPS=HERE.parent
sys.path.insert(0,str(APPS/"app007_pinned_replay"))
import verify_app007 as pinned
ENGINE=Path(os.environ["NORDOI_R3_ENGINE"])
OLD=Path(os.environ["NORDOI_R3_REFERENCE"])
SOURCE=APPS/"app003_integrated_quality/src"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def node(key,deps=(),gate="always"):return {"key_code":key,"depends_on":list(deps),"gate":gate}
def records(p):return [json.loads(x) for x in p.stdout.splitlines()]
def tree(p):return {str(f.relative_to(p)):f.read_bytes() for f in p.rglob("*") if f.is_file()}
class NativeDAG(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine_pin=sha(ENGINE);cls.old_pin=sha(OLD);cls.source_pin=pinned.source_tree_sha256(SOURCE)
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix="nordoi_r3_")
        self.addCleanup(self.tmp.cleanup)
        self.base=Path(self.tmp.name)
        self.root=self.base/"out";self.root.mkdir()
        self.plan=self.base/"plan.json"
        self.write([node(73),node(59),node(60,(1,2),"all_committed"),node(80,(3,),"all_approved")])
    def write(self,nodes):self.plan.write_text(json.dumps({"schema":"NORDOI_AGENT_DAG_V1","nodes":nodes}),encoding="utf-8")
    def command(self,root=None,source=SOURCE,stop=None,ep=None,sp=None,pp=None):
        cmd=[str(ENGINE),"agent-dag-native",str(self.plan),str(source),"--grant-output-dir",str(root or self.root),"--expected-engine-sha256",ep or self.engine_pin,"--expected-source-sha256",sp or self.source_pin,"--expected-plan-sha256",pp or sha(self.plan)]
        if stop is not None:cmd+=["--stop-after",str(stop)]
        return cmd
    def run_native(self,**kw):
        # No Python executable or shell on the native process PATH.
        env=dict(os.environ);env["PATH"]="/nonexistent-nordoi-native-path"
        return subprocess.run(self.command(**kw),env=env,capture_output=True,timeout=180)
    def call(self,path,*args):
        return subprocess.run([sys.executable,"-I","-B","-S",str(APPS/path),*map(str,args)],capture_output=True,timeout=180)
    def ok(self,p):
        self.assertEqual(p.returncode,0,(p.stdout,p.stderr));return records(p)
    def reject(self,p):
        self.assertEqual(p.returncode,2,(p.stdout,p.stderr))
        self.assertEqual(records(p)[0]["publication"],"NOT_STARTED")
        self.assertEqual(list(self.root.iterdir()),[])
    def legacy(self,root,stop=None):
        path="app009_agent_dag/run_app009.py" if stop is None else "app012_clean_checkpoint/run_app012.py"
        args=["--plan",self.plan,"--engine",OLD,"--source-root",SOURCE,"--grant-output-dir",root,"--expected-engine-sha256",self.old_pin,"--expected-source-sha256",self.source_pin]
        if stop is not None:args+=["--expected-plan-sha256",sha(self.plan),"--stop-after",stop]
        return self.call(path,*args)
    def audit(self,root,events,code=0):
        journal=self.base/"events.jsonl";journal.write_bytes(events)
        p=self.call("app010_readonly_dag_audit/audit_app010.py","--dag-root",root,"--plan",self.plan,"--events",journal,"--expected-plan-sha256",sha(self.plan))
        self.assertEqual(p.returncode,code,(p.stdout,p.stderr));return records(p)[0]
    def test_01_full_parity(self):
        ref=self.base/"reference";ref.mkdir()
        p=self.run_native();q=self.legacy(ref)
        self.assertEqual(self.ok(p),self.ok(q))
        self.assertEqual(tree(self.root),tree(ref))
        self.assertEqual(self.audit(self.root,p.stdout)["status"],"PASS")
    def test_02_all_gates_and_skips(self):
        self.write([node(73),node(59),node(73,(1,),"all_approved"),node(73,(2,),"all_rejected"),node(73,(1,2),"any_approved"),node(73,(1,2),"any_rejected"),node(73,(1,2),"all_approved"),node(73,(7,),"all_committed")])
        ref=self.base/"reference";ref.mkdir()
        p=self.run_native()
        r=self.ok(p)
        self.assertEqual([x["status"] for x in r],["COMMITTED"]*6+["SKIPPED"]*2)
        self.assertEqual(r,self.ok(self.legacy(ref)))
        self.assertEqual(tree(self.root),tree(ref))
    def test_03_checkpoint_parity(self):
        ref=self.base/"reference";ref.mkdir()
        p=self.run_native(stop=2)
        self.assertEqual(self.ok(p),self.ok(self.legacy(ref,2)))
        self.assertEqual(tree(self.root),tree(ref))
        self.assertEqual(self.audit(self.root,p.stdout,3)["status"],"INCONCLUSIVE")
    def test_04_native_checkpoint_existing_resume(self):
        p=self.run_native(stop=2);self.ok(p)
        before=tree(self.root)
        prefix=self.base/"prefix";prefix.write_bytes(p.stdout)
        q=self.call("app011_verified_resume/run_app011.py","--plan",self.plan,"--prefix-events",prefix,"--grant-output-dir",self.root,"--engine",ENGINE,"--source-root",SOURCE,"--expected-plan-sha256",sha(self.plan),"--expected-prefix-sha256",sha(prefix),"--expected-engine-sha256",self.engine_pin,"--expected-source-sha256",self.source_pin)
        self.assertEqual([x["step"] for x in self.ok(q)],[3,4])
        self.assertEqual({k:tree(self.root)[k] for k in before},before)
        self.assertEqual(self.audit(self.root,p.stdout+q.stdout)["status"],"PASS")
    def test_05_plan_pin(self):self.reject(self.run_native(pp="0"*64))
    def test_06_engine_pin(self):self.reject(self.run_native(ep="0"*64))
    def test_07_source_pin(self):self.reject(self.run_native(sp="0"*64))
    def test_08_future_dependency(self):
        self.write([node(73),node(60,(2,),"all_committed")]);self.reject(self.run_native())
    def test_09_duplicate_dependency(self):
        self.write([node(73),node(60,(1,1),"all_committed")]);self.reject(self.run_native())
    def test_10_unknown_gate(self):
        self.write([node(73),node(60,(1,),"shell")]);self.reject(self.run_native())
    def test_11_late_invalid_no_effect(self):
        n=node(59);n["grant-output-dir"]=str(self.base)
        self.write([node(73),n]);self.reject(self.run_native())
    def test_12_duplicate_json_key(self):
        self.plan.write_text('{"schema":"NORDOI_AGENT_DAG_V1","nodes":[{"key_code":73,"key_code":59,"depends_on":[],"gate":"always"}]}');self.reject(self.run_native())
    def test_13_bool_key(self):self.write([node(True)]);self.reject(self.run_native())
    def test_14_empty_dag(self):self.write([]);self.reject(self.run_native())
    def test_15_nine_nodes(self):self.write([node(73)]*9);self.reject(self.run_native())
    def test_16_checkpoint_zero(self):self.reject(self.run_native(stop=0))
    def test_17_checkpoint_full(self):self.reject(self.run_native(stop=4))
    def test_18_nonempty_grant(self):
        target=self.root/"preserved";target.write_text("unchanged")
        p=self.run_native();self.assertEqual(p.returncode,2);self.assertEqual(target.read_text(),"unchanged")
    def test_19_source_symlink(self):
        src=self.base/"copy";shutil.copytree(SOURCE,src)
        (src/"alias").symlink_to(next(p for p in src.rglob("*.noi")))
        self.reject(self.run_native(source=src))
    def test_20_grant_inside_source(self):
        src=self.base/"copy";shutil.copytree(SOURCE,src)
        grant=src/"out";grant.mkdir()
        p=self.run_native(source=src,root=grant,sp=pinned.source_tree_sha256(src))
        self.assertEqual(p.returncode,2);self.assertEqual(list(grant.iterdir()),[])
if __name__=="__main__":unittest.main()
