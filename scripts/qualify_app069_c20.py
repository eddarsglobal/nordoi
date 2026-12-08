#!/usr/bin/env python3
"""C20 supplement: strict U03 and APP069 R2–R4 witnesses on exact head.
Existing APP067 and APP068 workflows separately qualify the same commit.
No skipped tests, no private keys or credentials archived.
"""
from pathlib import Path
import hashlib,json,os,re,shutil,subprocess,sys
ROOT=Path(__file__).resolve().parents[1]
ENGINE=ROOT/"target/debug"/("nordoi.exe" if os.name=="nt" else "nordoi")
FACADE=ROOT/"examples/apps/app068_unified_runtime/agent_runtime.py"
EXPECTED=os.environ["EXPECTED_HEAD"]
def need(ok,reason):
    if not ok:raise RuntimeError(reason)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def git(*a):return subprocess.check_output(["git","-C",str(ROOT),*a],text=True).strip()
need(git("rev-parse","HEAD")==EXPECTED and not git("status","--porcelain"),"EXACT_HEAD_REQUIRED")
need(sha(ROOT/"Cargo.lock")=="819473a5a58d3e131ff7184ed5e3294c856e7b3e7d78f93548abddc9eb0447ae","OFFLINE_LOCKFILE")
need(shutil.which("ssh-keygen") is not None,"EXISTING_OPENSSH_REQUIRED")
engine_sha=sha(ENGINE)
env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1")
suites=[
("app016_receiver_trust_policy","test_app016.py",40),
("app017_receiver_revocation","test_app017.py",40),
("app018_local_freshness","test_app018.py",40),
("app019_external_head_pin","test_app019.py",40),
("app020_signed_head_provenance","test_app020.py",40),
("app069_unified_trust","test_trust_runtime.py",44),
("app069_native_trust","test_native_trust.py",30),
("app069_signed_continuation","test_signed_continue.py",18),
]
total=0
for folder,name,n in suites:
    p=subprocess.run([sys.executable,"-B","-m","unittest","discover","-s",
        str(ROOT/"examples/apps"/folder),"-p",name,"-v"],
        cwd=ROOT,env=env,capture_output=True,timeout=1500)
    raw=(p.stdout+p.stderr).decode("utf-8","replace")
    print(raw,flush=True)
    need(p.returncode==0 and re.findall(r"Ran (\d+) tests? in [^\n]+",raw)==[str(n)]
         and re.search(r"(?m)^OK\s*$",raw) is not None,("SUITE_FAILED_OR_SKIPPED",name,n,p.returncode))
    total+=n
need(total==292,"APP069_TEST_COUNT")
def catalog(*args):
    p=subprocess.run(args,cwd=ROOT,env=env,capture_output=True,timeout=30)
    need(p.returncode==0,"CATALOG_FAILED")
    return json.loads(p.stdout)
legacy=catalog(sys.executable,"-I","-B","-S",str(FACADE),"catalog")
trust=catalog(sys.executable,"-I","-B","-S",str(FACADE),"trust-catalog")
native=catalog(str(ENGINE),"agent-trust","catalog")
need(len(legacy["operations"])==17 and len(trust["operations"])==31 and
     sum(x["name"]=="signed-continue" for x in trust["operations"])==1 and
     set(native["operations"])=={"policy-check","roster-status","roster-policy-check"},
     "CATALOG_CONVERGENCE")
need(sha(ENGINE)==engine_sha and git("rev-parse","HEAD")==EXPECTED and not git("status","--porcelain"),
     "SOURCE_OR_BINARY_CHANGED")
print("APP069_C20_CHECKS=292/292_PASS")
print("APP069_C20_CATALOGS=17_LEGACY_31_TRUST_3_NATIVE_PREFLIGHT")
print("APP069_C20_DEBUG_SHA256="+engine_sha)
print("APP069_C20_EXACT_HEAD="+EXPECTED)
print("APP069_C20_EXACT_TREE="+git("rev-parse","HEAD^{tree}"))
print("APP069_C20_NATIVE=PASS")
print("EXTERNAL_KEY_CUSTODY=NOT_PROVEN")
print("BUREAU_SEPARATE_EXECUTION=NOT_EXECUTED")
print("PRODUCTION=NOT_AUTHORIZED")
