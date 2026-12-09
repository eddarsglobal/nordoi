"""APP071 R4: new unified archive facade witnesses; no historic suite replay."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE=Path(__file__).resolve().parent
APPS=HERE.parent
REPO=HERE.parents[2]
FACADE=APPS/"app068_unified_runtime/agent_runtime.py"
sys.path.insert(0,str(APPS/"app071_reservation_forensics"))
import test_reservation as r3
CREATE=("target","old","root","suffix","new","old-pin","suffix-pin","new-pin","engine-pin","source-pin","final-suffix-pin")
VERIFY=("target","expected-pin")
def inv(root):
    return {p.relative_to(root).as_posix():("DIR" if p.is_dir() else hashlib.sha256(p.read_bytes()).hexdigest()) for p in root.rglob("*")}
def flat(a):return [v for k,x in a.items() for v in ("--"+k,str(x))]
def launch(*args):
    return subprocess.run([sys.executable,"-I","-B","-S",str(FACADE),*map(str,args)],
        cwd=REPO,stdin=subprocess.DEVNULL,capture_output=True,timeout=120)
def call(op,a):return launch("recovery-archive",op,*flat(a))
def fake(flags):return {f:("a"*64 if f.endswith("-pin") else "placeholder") for f in flags}
class Dispatcher(unittest.TestCase):
    def denied(self,p,code):
        self.assertEqual(p.returncode,2,(p.stdout,p.stderr))
        self.assertFalse(p.stderr,p.stderr)
        r=json.loads(p.stdout)
        self.assertEqual((r["error_code"],r["publication"]),(code,"NOT_STARTED"))
    def test_catalog(self):
        p=launch("recovery-archive-catalog")
        self.assertEqual(p.returncode,0,p.stderr)
        c=json.loads(p.stdout)
        self.assertEqual({x["name"]:tuple(x["required_flags"]) for x in c["operations"]},{k:tuple("--"+f for f in v) for k,v in {"archive-reservation":CREATE,"verify-archive":VERIFY}.items()})
        self.assertFalse(c["archive_is_execution_authority"])
        self.assertEqual((c["automatic_retry"],c["automatic_resume"],c["reservation_release"]),("NONE","NONE","NOT_AUTHORIZED"))
    def test_namespace(self):
        for prefix in ((),("recovery",),("trust",),("trust-lifecycle",),("recovery-custody",),("recovery-reservation",)):
            self.denied(launch(*prefix,"archive-reservation"),"UNKNOWN_OPERATION")
    def test_native(self):
        self.denied(launch("--backend","native","recovery-archive","archive-reservation"),"NATIVE_ARCHIVE_NOT_ADMITTED")
    def test_missing(self):
        self.denied(call("archive-reservation",{}),"ARGUMENT_COUNT")
        self.denied(call("verify-archive",{"target":"placeholder"}),"ARGUMENT_COUNT")
    def test_duplicate(self):
        a=flat(fake(CREATE));a[-2]=a[0]
        self.denied(launch("recovery-archive","archive-reservation",*a),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_unknown_flag(self):
        a=fake(CREATE);a["consent"]=a.pop("target")
        self.denied(call("archive-reservation",a),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_pins(self):
        for flags,op in ((CREATE,"archive-reservation"),(VERIFY,"verify-archive")):
            for k in flags:
                if k.endswith("-pin"):
                    a=fake(flags);a[k]="invalid"
                    self.denied(call(op,a),"INVALID_PIN_FORMAT")
    def test_no_execution_or_release(self):
        for op in ("resume","release","reclaim","retry","restore"):
            self.denied(call(op,{}),"UNKNOWN_OPERATION")
class RealRoutes(unittest.TestCase):
    @staticmethod
    def decoded(p):
        if p.stderr:raise AssertionError(p.stderr)
        return json.loads(p.stdout)
    @classmethod
    def setUpClass(cls):
        h=r3.RealRoutes("test_status_not_authority")
        cls.addClassCleanup(h.doCleanups)
        cls.f,cls.a,cls.claim=h.setup_fixture()
        pin=h.finish(cls.a)
        cls.dest=cls.f.base/"app071-r4-archive"
        cls.args=dict(target=cls.dest,**h.audit_args(cls.a,pin))
        cls.originals=inv(cls.f.base)
        p=call("archive-reservation",cls.args)
        cls.result=cls.decoded(p)
        if p.returncode!=0:raise AssertionError((p.returncode,cls.result))
        cls.pin=cls.result["archive_sha256"]
        cls.complete=inv(cls.f.base)
        cls.payload=inv(cls.dest)
    def good(self,p):
        self.assertEqual(p.returncode,0,(p.stdout,p.stderr))
        return self.decoded(p)
    def blocked(self,p):
        self.assertEqual(p.returncode,3,(p.stdout,p.stderr))
        r=self.decoded(p)
        self.assertEqual(r["status"],"BLOCK")
        self.assertFalse(r["execution_authorized"])
        self.assertFalse(r["reservation_release_authorized"])
        self.assertFalse(r["automatic_retry"])
        return r
    def copy_archive(self):
        t=tempfile.TemporaryDirectory(prefix="app071_r4_detached_")
        self.addCleanup(t.cleanup)
        p=Path(t.name)/"archive"
        shutil.copytree(self.dest,p)
        return p
    def verify(self,target=None,pin=None):
        return call("verify-archive",{"target":self.dest if target is None else target,"expected-pin":self.pin if pin is None else pin})
    def unchanged(self):
        self.assertEqual(inv(self.f.base),self.complete)
    def rejected_copy(self,p):
        before=inv(p)
        self.blocked(self.verify(p))
        self.assertEqual(inv(p),before);self.unchanged()
    def test_integrated_archive_and_originals(self):
        self.assertEqual(self.result["status"],"ARCHIVE_CREATED_VERIFIED")
        self.assertEqual(self.result["verified_native_jobs"],6)
        self.assertTrue(self.result["reservation_retained"])
        self.assertFalse(self.result["execution_authorized"]);self.assertFalse(self.result["reservation_release_authorized"])
        self.assertEqual({k:v for k,v in self.complete.items() if k!=self.dest.name and not k.startswith(self.dest.name+"/")},self.originals)
        m=json.loads((self.dest/"ARCHIVE.json").read_bytes())
        self.assertEqual(len(m["pins"]),6)
        self.assertEqual(m["original_audit"]["status"],"COMPLETE_EVIDENCE_VERIFIED")
        self.assertEqual((m["original_audit"]["historical_events"],m["original_audit"]["new_verified_events"]),(3,3))
        for rel in ("START.json","COMPLETE.json","native-attempt/START.json","native-attempt/COMPLETE.json","native-attempt/native-suffix.jsonl"):
            self.assertEqual((self.dest/"reservation"/rel).read_bytes(),(self.claim/rel).read_bytes())
        self.assertFalse((self.dest/"reservation/native-attempt/stderr.log").exists())
        self.assertEqual((self.dest/"ARCHIVE.sha256").read_text(),self.pin+"\n")
        self.unchanged()
    def test_detached_offline_verification(self):
        p=self.copy_archive();before=inv(p)
        r=self.good(self.verify(p))
        self.assertEqual((r["status"],r["archive_sha256"],r["verified_native_jobs"]),("ARCHIVE_VERIFIED",self.pin,6))
        self.assertFalse(r["original_workspace_identity_reverified"])
        self.assertFalse(r["execution_authorized"]);self.assertFalse(r["reservation_release_authorized"])
        self.assertEqual(inv(p),before);self.unchanged()
    def test_wrong_archive_pin(self):
        self.blocked(self.verify(pin="0"*64));self.unchanged()
    def test_missing_final_marker(self):
        p=self.copy_archive();(p/"ARCHIVE.sha256").unlink();self.rejected_copy(p)
    def test_tampered_native_bytes(self):
        p=self.copy_archive()
        target=next((p/"native/job-0006/quality-decision").iterdir())
        target.write_bytes(target.read_bytes()+b"tamper")
        self.rejected_copy(p)
    def test_unexpected_file(self):
        p=self.copy_archive();(p/"extra").write_bytes(b"extra");self.rejected_copy(p)
    def test_receipt_tampering(self):
        p=self.copy_archive();target=p/"reservation/COMPLETE.json"
        target.write_bytes(target.read_bytes()+b" ")
        self.rejected_copy(p)
        self.assertEqual(r3.RealRoutes("test_status_not_authority").status(self.f)["status"],"COMPLETION_RECEIPT_PRESENT_UNVERIFIED_BLOCKED")
    def test_existing_destination(self):
        self.blocked(call("archive-reservation",self.args));self.unchanged()
    def test_overlap_and_wrong_input_pin(self):
        a=dict(self.args,target=self.claim/"forbidden")
        self.blocked(call("archive-reservation",a))
        self.assertFalse(a["target"].exists())
        a=dict(self.args,target=self.f.base/"wrong-pin",**{"final-suffix-pin":"0"*64})
        self.blocked(call("archive-reservation",a))
        self.assertFalse(a["target"].exists());self.unchanged()
    def test_incomplete_reservation(self):
        h=r3.RealRoutes("test_status_not_authority")
        self.addCleanup(h.doCleanups)
        f,a,claim=h.setup_fixture()
        r3.exclusive.reserve(f.root,{})
        dest=f.base/"incomplete-archive"
        before=inv(f.base)
        self.blocked(call("archive-reservation",dict(target=dest,**h.audit_args(a,"0"*64))))
        self.assertFalse(dest.exists());self.assertTrue(claim.is_dir())
        self.assertEqual(inv(f.base),before)
if __name__=="__main__":unittest.main(verbosity=2)
