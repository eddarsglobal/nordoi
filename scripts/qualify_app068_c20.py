#!/usr/bin/env python3
"""C20 APP-068 scoped regression and witnesses on exact checked-out head.
Existing APP-067 workflow covers the base Rust gate and APP001-005 on this
same candidate. This supplement runs U02 and the APP068 increments.
"""
from pathlib import Path
import hashlib,json,os,re,subprocess,sys,tempfile
ROOT=Path(__file__).resolve().parents[1]
APP=ROOT/"examples/apps/app068_native_interface"
ENGINE_NAME="nordoi.exe" if os.name=="nt" else "nordoi"
DEBUG=(ROOT/"target/debug"/ENGINE_NAME).resolve(strict=True)
RELEASE=(ROOT/"target/release"/ENGINE_NAME).resolve(strict=True)
def require(ok,code):
    if not ok:raise RuntimeError(code)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
expected=os.environ["EXPECTED_HEAD"]
def git(*a):return subprocess.check_output(["git","-C",str(ROOT),*a],text=True).strip()
require(git("rev-parse","HEAD")==expected and git("status","--porcelain")=="","EXACT_HEAD_REQUIRED")
require(sha(ROOT/"Cargo.lock")=="819473a5a58d3e131ff7184ed5e3294c856e7b3e7d78f93548abddc9eb0447ae","OFFLINE_LOCKFILE")
env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1",NORDOI_R3_ENGINE=str(RELEASE),NORDOI_R3_REFERENCE=str(DEBUG),NORDOI_R4_ENGINE=str(RELEASE),NORDOI_FIX1_DEBUG=str(DEBUG),NORDOI_FIX1_RELEASE=str(RELEASE),NORDOI_FIX2_ENGINE=str(RELEASE))
suites=[["examples/apps/app006_readonly_audit/test_app006.py",40],["examples/apps/app007_pinned_replay/test_app007.py",24],["examples/apps/app008_conditional_workflow/test_app008.py",33],["examples/apps/app009_agent_dag/test_app009.py",40],["examples/apps/app010_readonly_dag_audit/test_app010.py",40],["examples/apps/app011_verified_resume/test_app011.py",40],["examples/apps/app012_clean_checkpoint/test_app012.py",40],["examples/apps/app013_verified_handoff/test_app013.py",40],["examples/apps/app014_portable_checkpoint/test_app014.py",40],["examples/apps/app015_independent_native_replay/test_app015.py",40],["examples/apps/cert015_bureau_replay/test_cert015_r1.py",20],["examples/apps/app068_unified_runtime/test_runtime.py",30],["examples/apps/app068_native_dag/test_native_dag.py",20],["examples/apps/app068_r4_convergence/test_continuation.py",18]]
count=0
for rel,n in suites:
    pth=ROOT/rel
    p=subprocess.run([sys.executable,"-B","-m","unittest","discover","-s",str(pth.parent),"-p",pth.name,"-v"],cwd=ROOT,env=env,capture_output=True,timeout=900)
    raw=(p.stdout+p.stderr).decode("utf-8","replace")
    print(raw,flush=True)
    require(p.returncode==0 and re.findall(r"Ran (\d+) tests? in [^\n]+",raw)==[str(n)] and re.search(r"(?m)^OK\s*$",raw) is not None,("SUITE_FAILED_OR_SKIPPED",rel,n,p.returncode))
    count+=n
require(count==465,"SUITE_COUNT")
with tempfile.TemporaryDirectory(prefix="nordoi_c20_app068_") as name:
    for label,script,n,marker in (("fix1","profile_witnesses.py",6,"FIX1_NEW_PROFILE_WITNESSES=6/6_PASS"),("fix2","interface_witnesses.py",13,"FIX2_NEW_WITNESSES=13/13_PASS")):
        d=Path(name)/label;d.mkdir()
        child_env=dict(env,NORDOI_C20_EVIDENCE=str(d))
        p=subprocess.run([sys.executable,"-I","-B","-S",str(APP/script)],cwd=ROOT,env=child_env,capture_output=True,timeout=900)
        raw=(p.stdout+p.stderr).decode("utf-8","replace");print(raw,flush=True)
        require(p.returncode==0 and marker in raw,("WITNESS_FAILED",label,p.returncode))
        q=json.loads((d/"witnesses.json").read_text())
        require(q["count"]==n and len(set(q["passed"]))==n,"WITNESS_COUNT")
        count+=n
require(count==484,"APP068_COUNT")
require(git("rev-parse","HEAD")==expected and git("status","--porcelain")=="","SOURCE_CHANGED")
print("APP068_C20_CHECKS=484/484_PASS")
print("C20_DEBUG_SHA256="+sha(DEBUG))
print("C20_RELEASE_SHA256="+sha(RELEASE))
print("APP068_C20_EXACT_HEAD="+expected)
print("APP068_C20_NATIVE=PASS")
print("BUREAU_SEPARATE_EXECUTION=NOT_EXECUTED")
print("PRODUCTION=NOT_AUTHORIZED")
