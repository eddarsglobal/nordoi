"""Targeted APP068 R2 tests with a real pinned Rust executable.
Historical test suites are not rerun. Fixtures are created by existing modules.
"""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
APPS = HERE.parent
REPO = HERE.parents[2]
RUNTIME = HERE / "agent_runtime.py"
ENGINE = REPO / "target/debug" / ("nordoi.exe" if sys.platform == "win32" else "nordoi")
SOURCE = APPS / "app003_integrated_quality/src"
sys.path.insert(0, str(APPS / "app007_pinned_replay"))
import verify_app007 as pinned

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def dump(p, obj):
    p.write_text(json.dumps(obj, separators=(",", ":")), encoding="utf-8")
    return p

def args(**kwargs):
    return [s for k,v in kwargs.items() for s in ("--"+k.replace("_","-"), str(v))]

def invoke(script, *argv, input=None):
    return subprocess.run([sys.executable, "-I", "-B", "-S", str(script), *argv],
                          input=input, capture_output=True, timeout=120)

def rows(p):
    return [json.loads(x) for x in p.stdout.splitlines()]

def checked(p, expected=0):
    if p.returncode != expected:
        raise AssertionError((p.returncode, p.stdout, p.stderr))
    return rows(p)

def tree_bytes(path):
    return {str(p.relative_to(path)): digest(p) for p in path.rglob("*") if p.is_file()}

class Runtime(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix="nordoi_r2_fixture_")
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.base = Path(cls.tmp.name)
        cls.native = args(engine=ENGINE, source_root=SOURCE,
                          expected_engine_sha256=pinned.engine_sha256(ENGINE),
                          expected_source_sha256=pinned.source_tree_sha256(SOURCE))
        cls.plan = dump(cls.base/"dag.json", {"schema":"NORDOI_AGENT_DAG_V1","nodes":[
            {"key_code":73,"depends_on":[],"gate":"always"},
            {"key_code":59,"depends_on":[],"gate":"always"},
            {"key_code":60,"depends_on":[1,2],"gate":"all_committed"},
            {"key_code":80,"depends_on":[3],"gate":"all_approved"}]})
        cls.flow = dump(cls.base/"workflow.json", {"schema":"NORDOI_AGENT_WORKFLOW_V1","steps":[
            {"key_code":73,"when":"always"},{"key_code":59,"when":"if_previous_approved"},
            {"key_code":60,"when":"if_previous_rejected"}]})
        cls.planargs = args(plan=cls.plan,expected_plan_sha256=digest(cls.plan))
        cls.batch = cls.base/"batch"; cls.batch.mkdir()
        cls.requests = cls.base/"requests.jsonl"
        cls.requests.write_bytes(b"".join(json.dumps({"schema":"NORDOI_AGENT_REQUEST_V1","key_code":x}).encode()+b"\n" for x in (73,59)))
        native = subprocess.run([str(ENGINE),"agent-batch-jsonl",str(SOURCE),"app.main",
                                 "--grant-output-dir",str(cls.batch)], input=cls.requests.read_bytes(),
                                capture_output=True,timeout=120)
        assert [x["status"] for x in checked(native)] == ["COMMITTED"]*2
        cls.receipts=cls.base/"receipts.jsonl";cls.receipts.write_bytes(native.stdout)
        cls.batchargs=args(batch_root=cls.batch,receipts=cls.receipts)
        cls.original=cls.base/"prefix-root";cls.original.mkdir()
        cp=invoke(APPS/"app012_clean_checkpoint/run_app012.py",
                  *cls.native,*cls.planargs,*args(grant_output_dir=cls.original,stop_after=2))
        assert [x["status"] for x in checked(cp)]==["COMMITTED"]*2
        cls.prefix=cls.base/"prefix.jsonl";cls.prefix.write_bytes(cp.stdout)
        cls.prefixargs=args(prefix_events=cls.prefix,expected_prefix_sha256=digest(cls.prefix))
        cls.handoff=cls.base/"handoff"
        sealed=checked(invoke(APPS/"app013_verified_handoff/handoff_app013.py","seal",
                              *args(bundle_dir=cls.handoff,native_root=cls.original,
                                    prefix_events=cls.prefix),*cls.planargs))[0]
        assert sealed["status"]=="SEALED"
        cls.seal=sealed["manifest_sha256"]
        cls.portable=cls.base/"portable"
        packed=checked(invoke(APPS/"app014_portable_checkpoint/portable_app014.py","pack",
                              *args(portable_dir=cls.portable,handoff_dir=cls.handoff,
                                    native_root=cls.original,expected_handoff_sha256=cls.seal)))[0]
        assert packed["status"]=="PACKED"
        cls.portargs=args(portable_dir=cls.portable,expected_portable_sha256=packed["portable_sha256"])
        cls.full=cls.base/"full";shutil.copytree(cls.original,cls.full)
        suffix=invoke(APPS/"app011_verified_resume/run_app011.py",
                      *cls.native,*cls.planargs,*cls.prefixargs,*args(grant_output_dir=cls.full))
        assert [x["step"] for x in checked(suffix)]==[3,4]
        cls.full_events=cls.base/"full.jsonl"
        cls.full_events.write_bytes(cp.stdout+suffix.stdout)
        cls.original_bytes=tree_bytes(cls.base)

    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="nordoi_r2_test_")
        self.addCleanup(self.temp.cleanup)
        self.out=Path(self.temp.name)
        self.addCleanup(self.assertEqualFixture)

    def assertEqualFixture(self):
        self.assertEqual(tree_bytes(self.base),self.original_bytes)

    def runop(self,op,*argv,code=0):
        return checked(invoke(RUNTIME,op,*argv),code)

    def status(self,op,status,*argv,code=0):
        records=self.runop(op,*argv,code=code)
        self.assertEqual(len(records),1)
        self.assertEqual(records[0]["status"],status)
        return records[0]

    def native_root(self,restored=False):
        root=self.out/"native"
        if restored:shutil.copytree(self.original,root)
        else:root.mkdir()
        return root

    def suffix(self,op,root,*argv):
        old=tree_bytes(root)
        result=invoke(RUNTIME,op,*argv)
        records=checked(result)
        self.assertEqual([x["step"] for x in records],[3,4])
        self.assertEqual([x["status"] for x in records],["COMMITTED"]*2)
        now=tree_bytes(root)
        self.assertEqual({p:now[p] for p in old},old)
        self.assertEqual(len(now),8)
        events=self.out/"combined.jsonl";events.write_bytes(self.prefix.read_bytes()+result.stdout)
        self.status("audit-dag","PASS",*self.planargs,*args(dag_root=root,events=events))

    def test_01_audit_batch(self):
        self.status("audit-batch","PASS",*self.batchargs)
    def test_02_replay_batch(self):
        self.status("replay-batch","PASS",*self.batchargs,*self.native,
                    *args(requests=self.requests,expected_requests_sha256=digest(self.requests)))
    def test_03_workflow(self):
        root=self.native_root()
        r=self.runop("workflow",*self.native,*args(plan=self.flow,grant_output_dir=root))
        self.assertEqual([x["status"] for x in r],["COMMITTED"]*3)
        self.assertEqual(len(tree_bytes(root)),6)
    def test_04_dag(self):
        root=self.native_root()
        p=invoke(RUNTIME,"dag",*self.native,*args(plan=self.plan,grant_output_dir=root))
        self.assertEqual([x["status"] for x in checked(p)],["COMMITTED"]*4)
        self.assertEqual(tree_bytes(root),tree_bytes(self.full))
    def test_05_audit_dag(self):
        self.status("audit-dag","PASS",*self.planargs,*args(dag_root=self.full,events=self.full_events))
    def test_06_resume_dag(self):
        root=self.native_root(True)
        self.suffix("resume-dag",root,*self.native,*self.planargs,*self.prefixargs,*args(grant_output_dir=root))
    def test_07_checkpoint(self):
        root=self.native_root()
        p=invoke(RUNTIME,"checkpoint",*self.native,*self.planargs,*args(grant_output_dir=root,stop_after=2))
        checked(p)
        self.assertEqual(p.stdout,self.prefix.read_bytes())
        self.assertEqual(tree_bytes(root),tree_bytes(self.original))
    def test_08_seal_handoff(self):
        target=self.out/"handoff"
        r=self.status("seal-handoff","SEALED",*self.planargs,*args(bundle_dir=target,native_root=self.original,prefix_events=self.prefix))
        self.assertEqual(r["manifest_sha256"],self.seal)
        self.assertEqual(tree_bytes(target),tree_bytes(self.handoff))
    def test_09_verify_handoff(self):
        self.status("verify-handoff","VERIFIED",*args(bundle_dir=self.handoff,native_root=self.original,expected_seal_sha256=self.seal))
    def test_10_resume_handoff(self):
        root=self.native_root(True)
        self.suffix("resume-handoff",root,*self.native,*args(bundle_dir=self.handoff,native_root=root,expected_seal_sha256=self.seal))
    def test_11_pack_portable(self):
        target=self.out/"portable"
        self.status("pack-portable","PACKED",*args(portable_dir=target,handoff_dir=self.handoff,native_root=self.original,expected_handoff_sha256=self.seal))
        self.assertEqual(tree_bytes(target),tree_bytes(self.portable))
    def test_12_verify_portable(self):
        self.status("verify-portable","VERIFIED",*self.portargs)
    def test_13_restore_portable(self):
        root=self.native_root()
        self.status("restore-portable","RESTORED",*self.portargs,*args(restore_root=root))
        self.assertEqual(tree_bytes(root),tree_bytes(self.original))
    def test_14_resume_portable(self):
        root=self.native_root(True)
        self.suffix("resume-portable",root,*self.portargs,*self.native,*args(restore_root=root))
    def test_15_verify_replay(self):
        self.status("verify-replay","PASS",*self.portargs,*self.native)
    def test_16_restore_replay(self):
        root=self.native_root()
        self.status("restore-replay","RESTORED",*self.portargs,*self.native,*args(restore_root=root))
        self.assertEqual(tree_bytes(root),tree_bytes(self.original))
    def test_17_resume_replay(self):
        root=self.native_root(True)
        self.suffix("resume-replay",root,*self.portargs,*self.native,*args(restore_root=root))
    def test_18_catalog(self):
        r=self.status("catalog","CATALOG")
        self.assertEqual(len(r["operations"]),17)
        self.assertEqual(len({x["name"] for x in r["operations"]}),17)
    def test_19_unknown_operation(self):
        self.status("shell","REJECTED",code=2)
    def test_20_missing_argument(self):
        self.status("audit-batch","REJECTED","--batch-root",str(self.batch),code=2)
    def test_21_duplicate_flag(self):
        self.status("audit-batch","REJECTED","--batch-root",str(self.batch),"--batch-root",str(self.batch),code=2)
    def test_22_flag_injection(self):
        self.status("audit-batch","REJECTED","--batch-root",str(self.batch),"--script",str(self.receipts),code=2)
    def test_23_no_abbreviation(self):
        self.status("audit-batch","REJECTED","--batch-roo",str(self.batch),"--receipts",str(self.receipts),code=2)
    def test_24_bad_pin(self):
        self.status("verify-portable","REJECTED",*args(portable_dir=self.portable,expected_portable_sha256="bad"),code=2)
    def test_25_wrong_valid_pin(self):
        self.status("verify-portable","REJECTED",*args(portable_dir=self.portable,expected_portable_sha256="0"*64),code=2)
    def test_26_no_implicit_grant(self):
        self.status("dag","REJECTED",*self.native,*args(plan=self.plan),code=2)
    def test_27_invalid_checkpoint(self):
        root=self.native_root()
        self.status("checkpoint","REJECTED",*self.native,*self.planargs,*args(grant_output_dir=root,stop_after=0),code=2)
        self.assertEqual(list(root.iterdir()),[])
    def test_28_refuse_overwrite(self):
        root=self.native_root(True);before=tree_bytes(root)
        self.status("restore-portable","REJECTED",*self.portargs,*args(restore_root=root),code=2)
        self.assertEqual(tree_bytes(root),before)
    def test_29_incomplete_audit_not_promoted(self):
        r=self.status("audit-dag","INCONCLUSIVE",*self.planargs,*args(dag_root=self.original,events=self.prefix),code=3)
    def test_30_plan_permission_injection(self):
        plan=dump(self.out/"injected.json",{"schema":"NORDOI_AGENT_DAG_V1","nodes":[{"key_code":73,"depends_on":[],"gate":"always","grant-output-dir":str(self.out)}]})
        root=self.native_root()
        self.status("dag","REJECTED",*self.native,*args(plan=plan,grant_output_dir=root),code=2)
        self.assertEqual(list(root.iterdir()),[])
if __name__=="__main__":
    unittest.main()
