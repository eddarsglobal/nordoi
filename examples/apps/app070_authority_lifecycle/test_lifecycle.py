"""APP070 R2: new facade-only witnesses, real historical fixtures, no historical tests replayed."""
import json,os,subprocess,sys,unittest
from pathlib import Path
HERE=Path(__file__).resolve().parent
APPS=HERE.parent
REPO=HERE.parents[2]
FACADE=APPS/"app068_unified_runtime/agent_runtime.py"
sys.path.insert(0,str(APPS/"app021_authority_rotation"))
import test_app021 as authority
sys.path.insert(0,str(APPS/"app022_live_freshness_witness"))
import test_app022 as live
ACTIONS=("status","inspect","verify","restore","resume")
BASE=("anchor-root","authority-chain-file","expected-chain-sha256","expected-root-key-sha256","authority-id","receiver-id","minimum-epoch","minimum-sequence","minimum-generation","signed-statement","detached-signature")
WITNESS=("witness-url","witness-public-key","expected-witness-key-sha256","minimum-witness-counter")
def launch(*args):
    return subprocess.run([sys.executable,"-I","-B","-S",str(FACADE),*map(str,args)],cwd=REPO,stdin=subprocess.DEVNULL,capture_output=True,timeout=190)
def rows(p):return [json.loads(x) for x in p.stdout.splitlines()]
def flat(a):return [x for k,v in a.items() for x in ("--"+k,str(v))]
def flags(tier,action):
    return BASE+(WITNESS if tier=="live" else ())+(("receiver-roster","receiver-policy","portable-dir") if action!="status" else ())+(("engine","source-root") if action in ("verify","restore","resume") else ())+(("restore-root",) if action in ("restore","resume") else ())
class Dispatcher(unittest.TestCase):
    def denied(self,p,code):
        self.assertEqual(p.returncode,2,(p.stdout,p.stderr))
        self.assertEqual(rows(p)[0]["error_code"],code)
        self.assertEqual(rows(p)[0]["publication"],"NOT_STARTED")
    def fake(self,tier="authority"):
        a={x:"placeholder" for x in flags(tier,"status")}
        for x in a:
            if x.endswith("-sha256"):a[x]="a"*64
            if x.startswith("minimum-"):a[x]="1"
        if tier=="live":a["witness-url"]="http://127.0.0.1:12345/attest"
        return a
    def test_catalog_contracts(self):
        p=launch("trust-lifecycle-catalog")
        self.assertEqual(p.returncode,0,p.stderr)
        c=rows(p)[0]
        self.assertEqual(c["fallback"],"NONE")
        self.assertEqual(c["production"],"NOT_AUTHORIZED")
        self.assertEqual({x["name"]:tuple(x["required_flags"]) for x in c["operations"]},{t+"-"+a:tuple("--"+f for f in flags(t,a)) for t in ("authority","live") for a in ACTIONS})
    def test_legacy_namespace_rejects_lifecycle(self):self.denied(launch("trust","authority-status"),"UNKNOWN_OPERATION")
    def test_native_lifecycle_denied(self):self.denied(launch("--backend","native","trust-lifecycle","authority-status"),"NATIVE_TRUST_NOT_ADMITTED")
    def test_missing(self):self.denied(launch("trust-lifecycle","authority-status"),"ARGUMENT_COUNT")
    def test_unknown(self):
        a=self.fake();a["unknown"]=a.pop("anchor-root")
        self.denied(launch("trust-lifecycle","authority-status",*flat(a)),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_duplicate(self):
        a=flat(self.fake());a[-2]=a[0]
        self.denied(launch("trust-lifecycle","authority-status",*a),"UNKNOWN_OR_DUPLICATE_FLAG")
    def test_invalid_pin(self):
        a=self.fake();a["expected-chain-sha256"]="wrong"
        self.denied(launch("trust-lifecycle","authority-status",*flat(a)),"INVALID_PIN_FORMAT")
    def test_epoch_bounds(self):
        a=self.fake();a["minimum-epoch"]="17"
        self.denied(launch("trust-lifecycle","authority-status",*flat(a)),"INVALID_LIFECYCLE_FLOOR")
    def test_counter_bounds(self):
        a=self.fake("live");a["minimum-witness-counter"]="2147483648"
        self.denied(launch("trust-lifecycle","live-status",*flat(a)),"INVALID_LIFECYCLE_FLOOR")
    def test_nonloopback(self):
        a=self.fake("live");a["witness-url"]="http://192.0.2.1:80/attest"
        self.denied(launch("trust-lifecycle","live-status",*flat(a)),"WITNESS_URL_LOCAL_LOOPBACK_REQUIRED")
class RealRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):authority.AuthorityRotation.setUpClass()
    @classmethod
    def tearDownClass(cls):authority.AuthorityRotation.tearDownClass()
    def fixture(self,tier):
        cls=authority.AuthorityRotation if tier=="authority" else live.LiveWitness
        fx=cls("test_01_initial_chain_genuine_root_signature" if tier=="authority" else "test_01_live_signed_bootstrap_witness")
        try:fx.setUp()
        except BaseException:
            try:fx.tearDown()
            finally:raise
        self.addCleanup(fx.tearDown)
        return fx
    def args(self,fx,tier,action,epoch=1,seq=1,gen=1):
        a=dict(zip(BASE,(fx.root,fx.chain_file,fx.chain_sha,fx.root_sha,fx.authority_id,fx.receiver_id,epoch,seq,gen,fx.fx.document,fx.fx.signature)))
        if tier=="live":a.update(dict(zip(WITNESS,(fx.witness_url,fx.witness_pub,fx.witness_sha,1))))
        if action!="status":
            a.update({"receiver-roster":fx.fx.fx.fx.fx.roster_file,"receiver-policy":fx.fx.fx.fx.fx.fx.policy_file,"portable-dir":fx.fx.fx.fx.fx.fx.portable})
        if action in ("verify","restore","resume"):
            a.update({"engine":REPO/"target/debug"/("nordoi.exe" if os.name=="nt" else "nordoi"),"source-root":APPS/"app003_integrated_quality/src"})
        if action in ("restore","resume"):a["restore-root"]=fx.fx.fx.fx.fx.fx.dest
        return a
    def call(self,fx,tier,action,changes=None,epoch=1,seq=1,gen=1):
        a=self.args(fx,tier,action,epoch,seq,gen)
        a.update(changes or {})
        return launch("trust-lifecycle",tier+"-"+action,*flat(a))
    def good(self,p):
        self.assertEqual(p.returncode,0,(p.stdout,p.stderr))
        return rows(p)
    def denied(self,p,fx):
        self.assertEqual(p.returncode,2,(p.stdout,p.stderr))
        r=rows(p)
        self.assertEqual(len(r),1)
        self.assertEqual(r[0]["status"],"REJECTED")
        self.assertEqual(r[0]["publication"],"NOT_STARTED")
        self.assertEqual(list(fx.fx.fx.fx.fx.fx.dest.iterdir()),[])
    def exercise(self,tier,action):
        fx=self.fixture(tier)
        policy=fx.fx.fx.fx.fx.fx
        if action=="resume":self.assertEqual(self.good(self.call(fx,tier,"restore"))[0]["status"],"RESTORED")
        p=self.call(fx,tier,action)
        rs=self.good(p)
        if action=="resume":
            self.assertEqual([r["step"] for r in rs],[3,4])
            self.assertEqual([r["status"] for r in rs],["COMMITTED","COMMITTED"])
            complete=policy.work/"app070-complete.jsonl"
            complete.write_bytes((policy.portable/"handoff/native-prefix.jsonl").read_bytes()+p.stdout)
            a=subprocess.run([sys.executable,"-I","-B","-S",str(APPS/"app010_readonly_dag_audit/audit_app010.py"),"--dag-root",str(policy.dest),"--events",str(complete),"--plan",str(policy.portable/"handoff/plan.json"),"--expected-plan-sha256",policy.policy["plan_sha256"]],cwd=REPO,capture_output=True,timeout=60)
            self.assertEqual(self.good(a)[0]["status"],"PASS")
            return
        self.assertEqual(len(rs),1)
        r=rs[0]
        if action=="status":
            self.assertEqual(r["status"],"ACTIVE")
            self.assertEqual(r["native_engine"],"NOT_EXECUTED")
            if tier=="live":self.assertEqual(r["live_witness"],"NEW_NONCE_SSHSIG_ED25519_VERIFIED")
        if action=="inspect":self.assertEqual(r["native_engine"],"NOT_EXECUTED")
        if action=="verify":self.assertEqual(r["native_jobs_recomputed"],2)
        if action=="restore":
            self.assertEqual(r["status"],"RESTORED")
            self.assertEqual(policy.native_hashes(policy.dest),policy.native_hashes(policy.datasets["original"]["native"]))
            if tier=="live":self.assertEqual(r["fresh_witness_sshsig"],"VERIFIED_TWICE_BEFORE_NATIVE_EFFECT")
        else:self.assertEqual(list(policy.dest.iterdir()),[])
    def test_rotation_revokes_previous_signer(self):
        fx=self.fixture("authority");fx.rotate()
        r=self.good(self.call(fx,"authority","status",epoch=2,seq=2,gen=2))[0]
        self.assertEqual(r["authority_epoch"],2)
        self.assertEqual(r["retired_authorities"],1)
        fx.fx.document.write_bytes(fx.old_signed_document);fx.fx.signature.write_bytes(fx.old_signed_signature)
        self.denied(self.call(fx,"authority","restore",epoch=2,seq=2,gen=2),fx)
    def test_freeze_denies_effect(self):
        fx=self.fixture("authority");fx.freeze()
        self.assertEqual(self.good(self.call(fx,"authority","status",epoch=2,seq=2,gen=2))[0]["status"],"FROZEN")
        self.denied(self.call(fx,"authority","restore",epoch=2,seq=2,gen=2),fx)
    def test_wrong_chain_pin(self):
        fx=self.fixture("authority");self.denied(self.call(fx,"authority","restore",{"expected-chain-sha256":"0"*64}),fx)
    def test_wrong_witness_pin(self):
        fx=self.fixture("live");self.denied(self.call(fx,"live","restore",{"expected-witness-key-sha256":"0"*64}),fx)
    def test_witness_unavailable(self):
        fx=self.fixture("live");fx.stop_server();self.denied(self.call(fx,"live","restore"),fx)
def make(tier,action):
    def witness(self):self.exercise(tier,action)
    return witness
for tier in ("authority","live"):
    for action in ACTIONS:setattr(RealRoutes,"test_route_"+tier+"_"+action,make(tier,action))
