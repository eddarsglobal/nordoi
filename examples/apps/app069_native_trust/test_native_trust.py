"""New native read-only policy and roster validation witnesses.
Compare acceptance against the unchanged U03 loaders, not their old test cases.
"""
import copy,hashlib,json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
HERE=Path(__file__).resolve().parent
APPS=HERE.parent
REPO=HERE.parents[2]
ENGINE=REPO/"target/debug"/("nordoi.exe" if os.name=="nt" else "nordoi")
sys.path.insert(0,str(APPS/"app017_receiver_revocation"))
import roster_app017 as reference
policy_ref=reference.previous
def canonical(x):return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True).encode()+b"\n"
def sha(b):return hashlib.sha256(b).hexdigest()
class NativeTrust(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.p=self.root/"policy.json";self.r=self.root/"roster.json"
        self.policy={"schema":policy_ref.SCHEMA,"policy_id":"receiver-lab","engine_sha256":"a"*64,"source_tree_sha256":"b"*64,"portable_sha256":"c"*64,"plan_sha256":"d"*64,"allowed_actions":["inspect","restore","resume","verify"],"release":"RESEARCH_ONLY","pin_origin":"RECEIVER_SUPPLIED_NOT_EXTERNALLY_ATTESTED","signature":"NOT_PRESENT","production":"NOT_AUTHORIZED"}
        self.roster={"schema":reference.SCHEMA,"generation":2,"state":"ACTIVE","active_policy_sha256":sha(canonical(self.policy)),"revoked_policy_sha256":["0"*64],"pin_origin":"RECEIVER_SUPPLIED_NOT_EXTERNALLY_ATTESTED","signature":"NOT_PRESENT","release":"RESEARCH_ONLY","production":"NOT_AUTHORIZED","durable_anti_rollback":"NOT_PROVIDED"}
        self.p.write_bytes(canonical(self.policy));self.r.write_bytes(canonical(self.roster))
    def call(self,*args,ok=True):
        before={p.name:p.read_bytes() for p in self.root.iterdir() if p.is_file()}
        p=subprocess.run([str(ENGINE),"agent-trust",*map(str,args)],capture_output=True,timeout=20)
        self.assertEqual(p.returncode,0 if ok else 2,(p.stdout,p.stderr))
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.root.iterdir() if p.is_file()})
        r=json.loads(p.stdout)
        self.assertEqual(r["package_admission"],"NOT_PERFORMED")
        if not ok:self.assertEqual(r["publication"],"NOT_STARTED")
        return r
    def policy_case(self,raw=None,pin=None,action="inspect",ok=True):
        raw=canonical(self.policy) if raw is None else raw
        self.p.write_bytes(raw);pin=sha(raw) if pin is None else pin
        try:
            obj=policy_ref.load_policy(self.p,pin)
            admitted=action in obj["allowed_actions"]
        except Exception:admitted=False
        self.assertEqual(admitted,ok)
        return self.call("policy-check","--receiver-policy",self.p,"--expected-policy-sha256",pin,"--action",action,ok=ok)
    def roster_case(self,raw=None,pin=None,floor=1,ok=True):
        raw=canonical(self.roster) if raw is None else raw
        self.r.write_bytes(raw);pin=sha(raw) if pin is None else pin
        try:reference.load_roster(self.r,pin,floor);admitted=True
        except Exception:admitted=False
        self.assertEqual(admitted,ok)
        return self.call("roster-status","--receiver-roster",self.r,"--expected-roster-sha256",pin,"--receiver-minimum-generation",floor,ok=ok)
    def combined(self,ok=True):
        return self.call("roster-policy-check","--receiver-roster",self.r,"--expected-roster-sha256",sha(self.r.read_bytes()),"--receiver-minimum-generation",1,"--receiver-policy",self.p,"--action","restore",ok=ok)
    def test_01_policy_valid(self):self.assertEqual(self.policy_case()["status"],"POLICY_VALID")
    def test_02_policy_pin_mismatch(self):self.policy_case(pin="0"*64,ok=False)
    def test_03_policy_bad_pin(self):self.policy_case(pin="bad",ok=False)
    def test_04_policy_duplicate(self):self.policy_case(raw=canonical(self.policy).replace(b'{"allowed_actions"',b'{"policy_id":"duplicate","allowed_actions"',1),ok=False)
    def test_05_policy_noncanonical(self):self.policy_case(raw=canonical(self.policy).replace(b":",b": ",1),ok=False)
    def test_06_policy_extra(self):self.policy["extra"]="x";self.policy_case(ok=False)
    def test_07_policy_claim(self):self.policy["production"]="AUTHORIZED";self.policy_case(ok=False)
    def test_08_policy_action_denied(self):self.policy["allowed_actions"]=["inspect"];self.policy_case(action="restore",ok=False)
    def test_09_policy_unsorted(self):self.policy["allowed_actions"]=["verify","inspect"];self.policy_case(ok=False)
    def test_10_policy_duplicate_action(self):self.policy["allowed_actions"]=["inspect","inspect"];self.policy_case(ok=False)
    def test_11_policy_wrong_type(self):self.policy["engine_sha256"]=1;self.policy_case(ok=False)
    def test_12_policy_id(self):self.policy["policy_id"]="../bad";self.policy_case(ok=False)
    def test_13_policy_oversize(self):self.policy_case(raw=b" "*4097,ok=False)
    def test_14_roster_active(self):self.assertEqual(self.roster_case()["roster_state"],"ACTIVE")
    def test_15_roster_frozen(self):
        self.roster.update(state="FROZEN",active_policy_sha256=None)
        self.assertEqual(self.roster_case()["roster_state"],"FROZEN")
    def test_16_roster_pin(self):self.roster_case(pin="0"*64,ok=False)
    def test_17_roster_floor(self):self.roster_case(floor=3,ok=False)
    def test_18_roster_generation_type(self):self.roster["generation"]=True;self.roster_case(ok=False)
    def test_19_roster_revoked_active(self):self.roster["revoked_policy_sha256"]=[self.roster["active_policy_sha256"]];self.roster_case(ok=False)
    def test_20_roster_frozen_claim(self):self.roster["state"]="FROZEN";self.roster_case(ok=False)
    def test_21_roster_duplicate_revocation(self):self.roster["revoked_policy_sha256"]=["0"*64]*2;self.roster_case(ok=False)
    def test_22_roster_rollback_claim(self):self.roster["durable_anti_rollback"]="PROVIDED";self.roster_case(ok=False)
    def test_23_roster_oversize(self):self.roster_case(raw=b" "*8193,ok=False)
    def test_24_combined_selected(self):self.assertEqual(self.combined()["status"],"POLICY_SELECTED")
    def test_25_combined_wrong_policy(self):self.policy["policy_id"]="other";self.p.write_bytes(canonical(self.policy));self.combined(ok=False)
    def test_26_combined_frozen(self):self.roster.update(state="FROZEN",active_policy_sha256=None);self.r.write_bytes(canonical(self.roster));self.combined(ok=False)
    def test_27_combined_action_denied(self):
        self.policy["allowed_actions"]=["inspect"];self.p.write_bytes(canonical(self.policy))
        self.roster["active_policy_sha256"]=sha(self.p.read_bytes());self.r.write_bytes(canonical(self.roster));self.combined(ok=False)
    def test_28_unknown_cli(self):self.call("restore",ok=False)
    def test_29_duplicate_cli(self):self.call("policy-check","--receiver-policy",self.p,"--receiver-policy",self.p,"--action","inspect",ok=False)
    def test_30_catalog(self):self.assertEqual(len(self.call("catalog")["operations"]),3)
