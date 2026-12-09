"""APP070 R4: cross-contract evidence and isolation witnesses; no prior test methods called."""
import hashlib,json,os,shutil,subprocess,sys,tempfile,unittest
from pathlib import Path
HERE=Path(__file__).resolve().parent
APPS=HERE.parent
REPO=HERE.parents[2]
FACADE=APPS/"app068_unified_runtime/agent_runtime.py"
sys.path.insert(0,str(APPS/"app070_authority_lifecycle"))
import test_lifecycle as lifecycle
def sha(raw):return hashlib.sha256(raw).hexdigest()
def snapshot(path):
    return {p.relative_to(path).as_posix():("DIR" if p.is_dir() else sha(p.read_bytes())) for p in path.rglob("*")}
def flat(a):return [x for k,v in a.items() for x in ("--"+k,str(v))]
def launch(*args,facade=FACADE):
    return subprocess.run([sys.executable,"-I","-B","-S",str(facade),*map(str,args)],cwd=REPO,stdin=subprocess.DEVNULL,capture_output=True,timeout=190)
def rows(p):return [json.loads(x) for x in p.stdout.splitlines()]
class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):lifecycle.authority.AuthorityRotation.setUpClass()
    @classmethod
    def tearDownClass(cls):lifecycle.authority.AuthorityRotation.tearDownClass()
    def fixture(self,tier):
        cls=lifecycle.authority.AuthorityRotation if tier=="authority" else lifecycle.live.LiveWitness
        fx=cls("test_01_initial_chain_genuine_root_signature" if tier=="authority" else "test_01_live_signed_bootstrap_witness")
        try:fx.setUp()
        except BaseException:
            try:fx.tearDown()
            finally:raise
        self.addCleanup(fx.tearDown)
        return fx,fx.fx.fx.fx.fx.fx
    def call(self,fx,tier,action,**kw):
        a=lifecycle.RealRoutes.args(self,fx,tier,action,**kw)
        return launch("trust-lifecycle",tier+"-"+action,*flat(a))
    def good(self,p):
        self.assertEqual(p.returncode,0,(p.stdout,p.stderr))
        return rows(p)
    def restore(self,fx,tier):
        r=self.good(self.call(fx,tier,"restore"))
        self.assertEqual(r[0]["status"],"RESTORED")
    def suffix(self,policy,raw):
        p=policy.work/"app070-cross-suffix.jsonl";p.write_bytes(raw);return p
    def audit(self,policy,suffix,status):
        before=(snapshot(policy.dest),snapshot(policy.portable),suffix.read_bytes())
        a={"portable-dir":policy.portable,"expected-portable-sha256":policy.policy["portable_sha256"],"restore-root":policy.dest,"suffix-events":suffix,"expected-suffix-sha256":sha(suffix.read_bytes())}
        p=launch("recovery","audit-interruption",*flat(a))
        self.assertEqual(p.returncode,3 if status=="UNCERTAIN_BLOCKED" else 0,(p.stdout,p.stderr))
        r=rows(p);self.assertEqual(len(r),1);r=r[0]
        self.assertEqual(r["status"],status)
        self.assertEqual(r["actual_user_data_files_written"],0)
        self.assertEqual(r["native_rust_processes_started_by_auditor"],0)
        self.assertEqual(before,(snapshot(policy.dest),snapshot(policy.portable),suffix.read_bytes()))
        if status=="COMPLETE_VERIFIED":self.assertEqual(r["next_action"],"DO_NOT_REPLAY_COMPLETED_DAG")
        if status=="UNCERTAIN_BLOCKED":self.assertEqual(r["next_action"],"STOP_NO_AUTOMATIC_NATIVE_REPLAY")
        return r
    def denied(self,p,policy,before):
        self.assertEqual(p.returncode,2,(p.stdout,p.stderr))
        r=rows(p);self.assertEqual(len(r),1)
        self.assertEqual(r[0]["status"],"REJECTED")
        self.assertEqual(r[0]["publication"],"NOT_STARTED")
        self.assertEqual(snapshot(policy.dest),before)
    def test_signed_continue_forensics_complete(self):
        fx,policy=self.fixture("authority")
        a={"anchor-root":fx.root,"authority-id":fx.authority_id,"receiver-id":fx.receiver_id,
           "trusted-public-key":fx.fx.public,"expected-public-key-sha256":fx.fx.key_hash,
           "signed-statement":fx.fx.document,"detached-signature":fx.fx.signature,
           "minimum-sequence":1,"minimum-generation":1,"receiver-roster":fx.fx.fx.fx.fx.roster_file,
           "receiver-policy":policy.policy_file,"portable-dir":policy.portable,
           "engine":REPO/"target/debug"/("nordoi.exe" if os.name=="nt" else "nordoi"),
           "source-root":APPS/"app003_integrated_quality/src","restore-root":policy.dest,
           "expected-engine-sha256":policy.engine_sha}
        p=launch("trust","signed-continue",*flat(a))
        self.assertEqual([x["step"] for x in self.good(p)],[3,4])
        self.assertEqual(self.audit(policy,self.suffix(policy,p.stdout),"COMPLETE_VERIFIED")["verified_events_total"],4)
    def test_authority_restore_and_resume_forensics(self):
        fx,policy=self.fixture("authority");self.restore(fx,"authority")
        self.audit(policy,self.suffix(policy,b""),"ORIGINAL_CHECKPOINT_REUSABLE")
        p=self.call(fx,"authority","resume");self.good(p)
        self.audit(policy,self.suffix(policy,p.stdout),"COMPLETE_VERIFIED")
    def test_live_restore_and_resume_forensics(self):
        fx,policy=self.fixture("live");self.restore(fx,"live")
        self.audit(policy,self.suffix(policy,b""),"ORIGINAL_CHECKPOINT_REUSABLE")
        p=self.call(fx,"live","resume");self.good(p)
        self.audit(policy,self.suffix(policy,p.stdout),"COMPLETE_VERIFIED")
    def test_coherent_checkpoint_does_not_override_freeze(self):
        fx,policy=self.fixture("authority");self.restore(fx,"authority");fx.freeze()
        self.audit(policy,self.suffix(policy,b""),"ORIGINAL_CHECKPOINT_REUSABLE")
        before=snapshot(policy.dest)
        self.denied(self.call(fx,"authority","resume",epoch=2,seq=2,gen=2),policy,before)
    def test_coherent_checkpoint_does_not_override_witness_down(self):
        fx,policy=self.fixture("live");self.restore(fx,"live");fx.stop_server()
        self.audit(policy,self.suffix(policy,b""),"ORIGINAL_CHECKPOINT_REUSABLE")
        before=snapshot(policy.dest)
        self.denied(self.call(fx,"live","resume"),policy,before)
    def test_live_suffix_missing_event_blocks_forensics(self):
        fx,policy=self.fixture("live");self.restore(fx,"live")
        p=self.call(fx,"live","resume");self.good(p)
        self.audit(policy,self.suffix(policy,p.stdout.splitlines(keepends=True)[0]),"UNCERTAIN_BLOCKED")
class IsolatedWitness(unittest.TestCase):
    def exercise(self,mode):
        # A separate minimal synthetic tree; the real lab is never changed.
        with tempfile.TemporaryDirectory(prefix="app070-r4-module-probe-") as t:
            apps=Path(t)/"examples/apps"
            facade=apps/"app068_unified_runtime/agent_runtime.py"
            receiver=apps/"app022_live_freshness_witness/receiver_app022.py"
            witness=receiver.with_name("witness_app022.py")
            facade.parent.mkdir(parents=True);receiver.parent.mkdir(parents=True)
            shutil.copyfile(FACADE,facade)
            shutil.copyfile(APPS/"app022_live_freshness_witness/receiver_app022.py",receiver)
            marker=Path(t)/"unexpected-execution"
            if mode=="tamper":
                witness.write_text("from pathlib import Path\nPath("+repr(str(marker))+").write_text('unexpected')\n",encoding="utf-8")
            a={k:("a"*64 if k.endswith("-sha256") else "1" if k.startswith("minimum-") else "placeholder") for k in lifecycle.flags("live","status")}
            a["witness-url"]="http://127.0.0.1:12345/attest"
            p=launch("trust-lifecycle","live-status",*flat(a),facade=facade)
            self.assertEqual(p.returncode,3,(p.stdout,p.stderr))
            self.assertEqual(p.stdout,b"")
            self.assertFalse(marker.exists())
    def test_missing_pinned_witness(self):self.exercise("missing")
    def test_tampered_pinned_witness_never_executes(self):self.exercise("tamper")
