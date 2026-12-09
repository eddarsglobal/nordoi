"""APP-069 R2: new facade witnesses using the qualified U03 real fixtures.
No historical TestCase is discovered or called as a test. Test keys are ephemeral.
"""
from pathlib import Path
import hashlib,json,os,subprocess,sys,unittest
HERE=Path(__file__).resolve().parent
APPS=HERE.parent
REPO=HERE.parents[2]
FACADE=APPS/"app068_unified_runtime/agent_runtime.py"
sys.path.insert(0,str(APPS/"app020_signed_head_provenance"))
import test_app020 as fixture
ACTIONS={"policy":("inspect","verify","restore","resume"),
         "roster":("status","inspect","verify","restore","resume"),
         "freshness":("bootstrap","advance","status","inspect","verify","restore","resume"),
         "head":("bootstrap","capture","advance","status","inspect","verify","restore","resume"),
         "signed":("propose","status","inspect","verify","restore","resume")}
SCRIPTS={"policy":"app016_receiver_trust_policy/receiver_app016.py",
         "roster":"app017_receiver_revocation/roster_app017.py",
         "freshness":"app018_local_freshness/freshness_app018.py",
         "head":"app019_external_head_pin/receiver_app019.py",
         "signed":"app020_signed_head_provenance/receiver_app020.py"}
def run(script,*args):
    return subprocess.run([sys.executable,"-I","-B","-S",str(script),*map(str,args)],
                          cwd=REPO,stdin=subprocess.DEVNULL,capture_output=True,timeout=190)
def rows(p):
    return [json.loads(x) for x in p.stdout.splitlines()]
def flat(d):
    return [x for k,v in d.items() for x in ("--"+k,str(v))]
def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
class UnifiedTrust(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture.SignedProvenance.setUpClass()
    @classmethod
    def tearDownClass(cls):
        fixture.SignedProvenance.tearDownClass()
    def setUp(self):
        self.fx=fixture.SignedProvenance("test_01_propose_is_exact_canonical_unsigned_candidate")
        self.fx.setUp()
        self.head=self.fx.fx
        self.fresh=self.head.fx
        self.roster=self.fresh.fx
        self.policy=self.roster.fx
        self.engine=REPO/"target/debug"/("nordoi.exe" if os.name=="nt" else "nordoi")
        self.source=APPS/"app003_integrated_quality/src"
    def tearDown(self):
        self.fx.tearDown()
    def args(self,tier,action):
        a={}
        if tier=="policy":
            a={"receiver-policy":self.policy.policy_file,"expected-policy-sha256":self.policy.anchor,"portable-dir":self.policy.portable}
        if tier=="roster":
            a={"receiver-roster":self.roster.roster_file,"expected-roster-sha256":self.roster.anchor,"receiver-minimum-generation":1}
        if tier in ("freshness","head","signed"):
            a={"anchor-root":self.head.root}
        if tier=="head" and action not in ("capture","bootstrap"):
            a["expected-head-sha256"]=self.head.pin
        if tier in ("freshness","head") and action in ("bootstrap","advance"):
            a.update({"receiver-roster":self.roster.roster_file,"expected-roster-sha256":self.roster.anchor,"receiver-minimum-generation":1})
        if tier=="signed":
            a.update({"authority-id":self.fx.AUTHORITY,"receiver-id":self.fx.RECEIVER})
            if action!="propose":
                a.update({"trusted-public-key":self.fx.public,"expected-public-key-sha256":self.fx.key_hash,
                          "signed-statement":self.fx.document,"detached-signature":self.fx.signature,
                          "minimum-sequence":1,"minimum-generation":1})
        if tier!="policy" and action in ("inspect","verify","restore","resume"):
            a.update({"receiver-roster":self.roster.roster_file,"receiver-policy":self.policy.policy_file,
                      "portable-dir":self.policy.portable})
        if action in ("verify","restore","resume"):
            a.update({"engine":self.engine,"source-root":self.source})
        if action in ("restore","resume"):
            a["restore-root"]=self.policy.dest
        return a
    def call(self,tier,action,a=None):
        return run(FACADE,"trust",tier+"-"+action,*flat(self.args(tier,action) if a is None else a))
    def good(self,p):
        self.assertEqual(p.returncode,0,(p.stdout,p.stderr))
        return rows(p)
    def denied(self,p):
        self.assertEqual(p.returncode,2,(p.stdout,p.stderr))
        r=rows(p)
        self.assertEqual(len(r),1)
        self.assertEqual(r[0]["status"],"REJECTED")
        self.assertEqual(r[0]["publication"],"NOT_STARTED")
        return r[0]
    def empty(self):
        self.assertEqual(list(self.policy.dest.iterdir()),[])
    def exercise(self,tier,action):
        if action=="advance":
            self.roster.rotated()
        a=self.args(tier,action)
        if action=="bootstrap":
            a["anchor-root"]=self.policy.work/(tier+"-new-anchor")
        if action=="resume":
            self.assertEqual(self.good(self.call(tier,"restore"))[0]["status"],"RESTORED")
        p=self.call(tier,action,a)
        result=self.good(p)
        if action=="resume":
            self.assertEqual([x["step"] for x in result],[3,4])
            self.assertEqual([x["status"] for x in result],["COMMITTED","COMMITTED"])
            complete=self.policy.work/"facade-complete.jsonl"
            complete.write_bytes((self.policy.portable/"handoff/native-prefix.jsonl").read_bytes()+p.stdout)
            audit=self.policy.__class__.__module__
            # Independent APP010 audit, not a facade-generated receipt.
            report=run(APPS/"app010_readonly_dag_audit/audit_app010.py",
                       "--dag-root",self.policy.dest,"--events",complete,
                       "--plan",self.policy.portable/"handoff/plan.json",
                       "--expected-plan-sha256",self.policy.policy["plan_sha256"])
            self.assertEqual(self.good(report)[0]["status"],"PASS")
            return
        self.assertEqual(len(result),1)
        r=result[0]
        if action=="propose":
            self.assertEqual(r,self.fx.statement)
            self.assertNotIn("crypto_signature",r)
        else:
            expected={"status":"ACTIVE","inspect":"POLICY_MATCH","verify":"PASS",
                      "restore":"RESTORED","capture":"UNAUTHENTICATED_CANDIDATE",
                      "bootstrap":"BOOTSTRAPPED" if tier=="freshness" else "BOOTSTRAPPED_PIN_CANDIDATE",
                      "advance":"ADVANCED" if tier=="freshness" else "ADVANCED_PIN_CANDIDATE"}
            self.assertEqual(r["status"],expected[action])
        if action in ("status","inspect","capture","propose"):
            direct=run(APPS/SCRIPTS[tier],action,*flat(a))
            self.good(direct)
            self.assertEqual(p.stdout,direct.stdout)
        if action in ("inspect","status","verify","capture","propose"):
            self.empty()
        if action=="restore":
            self.assertEqual(self.policy.native_hashes(self.policy.dest),
                             self.policy.native_hashes(self.policy.datasets["original"]["native"]))
        if action=="bootstrap":
            self.assertTrue((a["anchor-root"]/"HEAD.json").is_file())
        if action=="advance":
            self.assertEqual(json.loads((self.head.root/"HEAD.json").read_bytes())["roster_generation"],2)
    def test_catalog_exact(self):
        r=self.good(run(FACADE,"trust-catalog"))[0]
        historical={t+"-"+a for t,v in ACTIONS.items() for a in v}
        self.assertEqual(len(historical),30)
        self.assertEqual({x["name"] for x in r["operations"]},historical|{"signed-continue"})
        self.assertEqual(len(r["operations"]),31)
        continuation_flags={
            "--anchor-root","--authority-id","--receiver-id",
            "--trusted-public-key","--expected-public-key-sha256",
            "--signed-statement","--detached-signature",
            "--minimum-sequence","--minimum-generation",
            "--receiver-roster","--receiver-policy","--portable-dir",
            "--engine","--source-root","--restore-root","--expected-engine-sha256",
        }
        self.assertEqual(len(continuation_flags),16)
        for route in r["operations"]:
            if route["name"]=="signed-continue":
                expected=continuation_flags
                self.assertEqual(route["effects"],
                    "explicit fresh destination; signed restore and audited native suffix; no retry")
            else:
                t,a=route["name"].split("-",1)
                expected={"--"+k for k in self.args(t,a)}
            self.assertEqual(set(route["required_flags"]),expected)
            self.assertEqual(len(route["required_flags"]),len(expected))
        self.assertEqual(r["fallback"],"NONE")
        self.assertEqual(r["authority"],"EXPLICIT_TRUSTED_RECEIVER_ARGUMENTS_ONLY")
        self.assertEqual(r["external_key_custody"],"NOT_PROVEN")
        self.assertEqual(r["production"],"NOT_AUTHORIZED")
    def test_legacy_catalog_count(self):
        self.assertEqual(len(self.good(run(FACADE,"catalog"))[0]["operations"]),17)
    def test_native_trust_denial(self):
        self.denied(run(FACADE,"--backend","native","trust","signed-status",*flat(self.args("signed","status"))))
    def test_no_namespace_inference(self):
        self.denied(run(FACADE,"signed-status",*flat(self.args("signed","status"))))
    def test_unknown_trust_route(self):
        self.denied(run(FACADE,"trust","signed-sign"))
    def test_missing_signed_pin(self):
        a=self.args("signed","restore");del a["expected-public-key-sha256"]
        self.denied(self.call("signed","restore",a));self.empty()
    def test_duplicate_flag(self):
        a=flat(self.args("policy","inspect"));a[-2]=a[0]
        self.denied(run(FACADE,"trust","policy-inspect",*a));self.empty()
    def test_bad_pin_format(self):
        a=self.args("head","status");a["expected-head-sha256"]="not-a-hash"
        self.denied(self.call("head","status",a))
    def test_floor_invalid(self):
        a=self.args("signed","status");a["minimum-sequence"]=0
        self.denied(self.call("signed","status",a))
    def test_no_extra_restore_grant(self):
        a=self.args("signed","inspect");a["restore-root"]=self.policy.dest
        self.denied(self.call("signed","inspect",a));self.empty()
    def test_wrong_head_refuses_effect(self):
        a=self.args("head","restore");a["expected-head-sha256"]="0"*64
        self.denied(self.call("head","restore",a));self.empty()
    def test_tampered_signature_no_fallback(self):
        self.fx.signature.write_bytes(b"invalid signature\n")
        self.denied(self.call("signed","restore"));self.empty()
    def test_signed_frozen_denies_effect(self):
        self.fx.frozen_signed()
        a=self.args("signed","restore");a["minimum-sequence"]=2
        self.denied(self.call("signed","restore",a));self.empty()
    def test_no_implicit_destination(self):
        a=self.args("signed","restore");del a["restore-root"]
        self.denied(self.call("signed","restore",a));self.empty()
def make(tier,action):
    def witness(self):
        self.exercise(tier,action)
    return witness
for tier,actions in ACTIONS.items():
    for action in actions:
        setattr(UnifiedTrust,"test_route_"+tier+"_"+action,make(tier,action))
