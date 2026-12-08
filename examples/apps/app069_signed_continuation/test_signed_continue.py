"""R4 convergence witnesses: real pinned Ed25519, APP015 replay and Rust suffix.
No historical test cases are invoked; the qualified fixture is reused.
"""
import hashlib,json,os,shutil,subprocess,sys,unittest
from pathlib import Path
HERE=Path(__file__).resolve().parent
APPS=HERE.parent
REPO=HERE.parents[2]
FACADE=APPS/"app068_unified_runtime/agent_runtime.py"
sys.path.insert(0,str(APPS/"app020_signed_head_provenance"))
import test_app020 as fixture
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def flat(d):return [x for k,v in d.items() for x in ("--"+k,str(v))]
def launch(*args):
    return subprocess.run([sys.executable,"-I","-B","-S",str(FACADE),*map(str,args)],
        cwd=REPO,stdin=subprocess.DEVNULL,capture_output=True,timeout=240)
class Convergence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):fixture.SignedProvenance.setUpClass()
    @classmethod
    def tearDownClass(cls):fixture.SignedProvenance.tearDownClass()
    def setUp(self):
        self.fx=fixture.SignedProvenance("test_01_propose_is_exact_canonical_unsigned_candidate")
        self.fx.setUp()
        self.head=self.fx.fx;self.fresh=self.head.fx;self.roster=self.fresh.fx;self.policy=self.roster.fx
        self.engine=REPO/"target/debug"/("nordoi.exe" if os.name=="nt" else "nordoi")
        self.source=APPS/"app003_integrated_quality/src"
    def tearDown(self):self.fx.tearDown()
    def args(self):
        return {"anchor-root":self.head.root,"authority-id":self.fx.AUTHORITY,"receiver-id":self.fx.RECEIVER,
            "trusted-public-key":self.fx.public,"expected-public-key-sha256":self.fx.key_hash,
            "signed-statement":self.fx.document,"detached-signature":self.fx.signature,
            "minimum-sequence":1,"minimum-generation":1,"receiver-roster":self.roster.roster_file,
            "receiver-policy":self.policy.policy_file,"portable-dir":self.policy.portable,
            "engine":self.engine,"source-root":self.source,"restore-root":self.policy.dest,
            "expected-engine-sha256":sha(self.engine)}
    def snap(self,p):
        return {f.relative_to(p).as_posix():sha(f) for f in p.rglob("*") if f.is_file()}
    def call(self,a=None):return launch("trust","signed-continue",*flat(self.args() if a is None else a))
    def denied(self,a=None):
        before=self.snap(self.policy.dest)
        p=self.call(a)
        self.assertEqual(p.returncode,2,(p.stdout,p.stderr))
        row=json.loads(p.stdout)
        self.assertEqual(row["status"],"REJECTED")
        self.assertEqual(row["publication"],"NOT_STARTED")
        self.assertEqual(self.snap(self.policy.dest),before)
        self.assertFalse((self.head.root/".lock").exists())
        return row
    def positive(self):
        package=self.snap(self.policy.portable);journal=self.snap(self.head.root)
        p=self.call()
        self.assertEqual(p.returncode,0,(p.stdout,p.stderr))
        rows=[json.loads(x) for x in p.stdout.splitlines()]
        self.assertEqual([x["step"] for x in rows],[3,4])
        self.assertEqual([x["status"] for x in rows],["COMMITTED","COMMITTED"])
        self.assertEqual(package,self.snap(self.policy.portable))
        self.assertEqual(journal,self.snap(self.head.root))
        self.assertEqual(set(x.name for x in self.policy.dest.iterdir()),{"job-0001","job-0002","job-0003","job-0004"})
        return rows
    def restrict(self,allowed):
        old=self.policy.anchor
        self.policy.policy["allowed_actions"]=allowed
        self.policy.save_policy()
        self.roster.roster.update(generation=2,active_policy_sha256=self.policy.anchor,revoked_policy_sha256=[old])
        self.roster.write_roster()
        row=self.head.good("advance")[1][0]
        self.head.pin=row["head_sha256"]
        self.fx.statement=self.fx.build_statement();self.fx.sign()
    def test_01_native_signed_suffix(self):self.positive()
    def test_02_legacy_semantic_and_file_parity(self):
        rows=self.positive()
        alt=self.policy.work/"legacy-destination";alt.mkdir()
        self.fx.good("restore",dest=alt)
        _,expected=self.fx.good("resume",dest=alt)
        self.assertEqual(rows,expected)
        self.assertEqual(self.snap(self.policy.dest),self.snap(alt))
    def test_03_no_restore_permission(self):
        self.restrict(["inspect","resume","verify"]);self.denied()
    def test_04_no_resume_permission(self):
        self.restrict(["inspect","restore","verify"]);self.denied()
    def test_05_wrong_engine_pin(self):
        a=self.args();a["expected-engine-sha256"]="0"*64;self.denied(a)
    def test_06_wrong_executable_bytes(self):
        fake=self.policy.work/"wrong-engine";fake.write_bytes(b"not an executable")
        a=self.args();a["engine"]=fake;self.denied(a)
    def test_07_wrong_source(self):
        a=self.args();a["source-root"]=self.policy.alt_source;self.denied(a)
    def test_08_wrong_key_pin(self):
        a=self.args();a["expected-public-key-sha256"]="0"*64;self.denied(a)
    def test_09_signature_tamper(self):
        self.fx.signature.write_bytes(b"not a signature");self.denied()
    def test_10_wrong_receiver(self):
        a=self.args();a["receiver-id"]="other";self.denied(a)
    def test_11_receiver_floor(self):
        a=self.args();a["minimum-sequence"]=2;self.denied(a)
    def test_12_frozen_signed(self):
        self.fx.frozen_signed();self.denied()
    def test_13_stale_signed_head(self):
        self.head.rotate();self.denied()
    def test_14_nonempty_destination(self):
        (self.policy.dest/"existing").write_bytes(b"preserve");self.denied()
    def test_15_destination_overlap(self):
        a=self.args();a["restore-root"]=self.policy.portable;self.denied(a)
    def test_16_missing_explicit_pin(self):
        a=self.args();del a["expected-engine-sha256"];self.denied(a)
    def test_17_duplicate_and_no_fallback(self):
        a=flat(self.args());a[-2]=a[0]
        p=launch("trust","signed-continue",*a)
        self.assertEqual(p.returncode,2);self.assertEqual(list(self.policy.dest.iterdir()),[])
    def test_18_duplicate_continuation_denied(self):
        self.positive();self.denied()
