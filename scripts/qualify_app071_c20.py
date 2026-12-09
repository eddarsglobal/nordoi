#!/usr/bin/env python3
"""APP071 exact-head C20 supplement. Run only on a separately authorized CI head."""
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
need(re.fullmatch(r"[a-f0-9]{40}",EXPECTED) is not None and git("rev-parse","HEAD")==EXPECTED and not git("status","--porcelain"),"EXACT_HEAD_REQUIRED")
need(sha(ROOT/"Cargo.lock")=="819473a5a58d3e131ff7184ed5e3294c856e7b3e7d78f93548abddc9eb0447ae","OFFLINE_LOCKFILE")
engine_sha=sha(ENGINE);tree=git("rev-parse","HEAD^{tree}")
env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1")
suites=[('app026_verified_checkpoint_reconstruction', 'test_app026.py', 12), ('app027_verified_reconstructed_resume', 'test_app027.py', 12), ('app028_local_exclusive_resume', 'test_app028.py', 12), ('app029_reservation_forensics', 'test_app029.py', 12), ('app030_verified_reservation_archive', 'test_app030.py', 12), ('app071_checkpoint_custody', 'test_custody.py', 16), ('app071_reservation_forensics', 'test_reservation.py', 18), ('app071_evidence_archive', 'test_archive.py', 18)]
total=0
for folder,name,n in suites:
    p=subprocess.run([sys.executable,"-B","-m","unittest","discover","-s",str(ROOT/"examples/apps"/folder),"-p",name,"-v"],cwd=ROOT,env=env,capture_output=True,timeout=1500)
    raw=(p.stdout+p.stderr).decode("utf-8","replace");print(raw,flush=True)
    successes=re.findall(r"(?m)^(test_\w+) \(([^)]+)\) \.\.\. ok\s*$",raw)
    need(p.returncode==0 and re.findall(r"Ran (\d+) tests? in [^\n]+",raw)==[str(n)] and len(successes)==n and len({x[1] for x in successes})==n and re.search(r"(?m)^OK\s*$",raw) is not None,("SUITE_FAILED_OR_SKIPPED",name,n,p.returncode))
    total+=n
need(total==112,"APP071_TEST_COUNT")
CATALOGS={'catalog': (17, '4e5e9c1af81a95db88c64122ed12fdfe1caed3a74cdf847a0864b7ad667fdfb2'), 'trust-catalog': (31, '4a35219f0b748ea0790db53effbc4378ca6fa09b4981ede51c4a45157c305f24'), 'trust-lifecycle-catalog': (10, 'b321ebfbaeac35cf5b876114ef2cf4aae9191fb6c64df1ceb38ae10e064b7bd7'), 'recovery-catalog': (3, 'cfbd74e98798e123f5fd7e7e16d689bc6c5b4875d145c4848d0189356db8b317'), 'recovery-custody-catalog': (2, '6274d007ef85fbc56675610c143956c0a862669dbaf35945a36b92ac87ede3fe'), 'recovery-reservation-catalog': (3, 'bdbd50ddab6ef20c0dd6a70c49a17cb93587c71983ee03c4528cffd9dddd3f18'), 'recovery-archive-catalog': (2, 'b0dd718f4d0d48d7b5f30cd2bdd73c3f294bc098966133039bba3d43071b4628')}
for command,(n,pin) in CATALOGS.items():
    p=subprocess.run([sys.executable,"-I","-B","-S",str(FACADE),command],cwd=ROOT,env=env,capture_output=True,timeout=30)
    # Windows stdout text streams translate LF to CRLF. Normalize only the
    # final transport line ending for catalog identity, not source/test bytes.
    raw=p.stdout[:-2]+b"\n" if p.stdout.endswith(b"\r\n") else p.stdout
    need(p.returncode==0 and not p.stderr and hashlib.sha256(raw).hexdigest()==pin and len(json.loads(raw)["operations"])==n,"CATALOG_IDENTITY:"+command)
need(sha(ENGINE)==engine_sha and git("rev-parse","HEAD")==EXPECTED and git("rev-parse","HEAD^{tree}")==tree and not git("status","--porcelain"),"SOURCE_OR_BINARY_CHANGED")
print("APP071_C20_CHECKS=112/112_PASS")
print("APP071_C20_CATALOGS=17_LEGACY_31_TRUST_10_LIFECYCLE_3_RECOVERY_2_CUSTODY_3_RESERVATION_2_ARCHIVE")
print("APP071_C20_DEBUG_SHA256="+engine_sha)
print("APP071_C20_EXACT_HEAD="+EXPECTED)
print("APP071_C20_EXACT_TREE="+tree)
print("APP071_C20_NATIVE=PASS")
print("EXTERNAL_PIN_AUTHENTICATION=NOT_PROVEN")
print("GLOBAL_ANTIROLLBACK=NOT_PROVEN")
print("ARCHIVE_EXECUTION_AUTHORITY=NONE")
print("BUREAU_SEPARATE_EXECUTION=NOT_EXECUTED")
print("PRODUCTION=NOT_AUTHORIZED")
