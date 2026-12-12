#!/usr/bin/env python3
"""APP073 exact-head C20 supplement. Run only on a separately authorized CI head."""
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
need(shutil.which("ssh-keygen") is not None,"EXISTING_OPENSSH_REQUIRED")
engine_sha=sha(ENGINE);tree=git("rev-parse","HEAD^{tree}")
env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1")
suites=[('app036_signed_reception_ack', 'test_app036.py', 12), ('app037_sender_ack_registry', 'test_app037.py', 12), ('app038_signed_conflict_journal', 'test_app038.py', 12), ('app039_conflict_journal_seal', 'test_app039.py', 12), ('app040_journal_seal_continuity', 'test_app040.py', 12), ('app073_signed_acknowledgment', 'test_acknowledgment.py', 16), ('app073_ack_conflict_registry', 'test_registry.py', 20), ('app073_journal_seal_continuity', 'test_seal_continuity.py', 16)]
total=0
for folder,name,n in suites:
    p=subprocess.run([sys.executable,"-B","-m","unittest","discover","-s",str(ROOT/"examples/apps"/folder),"-p",name,"-v"],cwd=ROOT,env=env,capture_output=True,timeout=1500)
    raw=(p.stdout+p.stderr).decode("utf-8","replace");print(raw,flush=True)
    successes=re.findall(r"(?m)^(test_\w+) \(([^)]+)\) \.\.\. ok\s*$",raw)
    need(p.returncode==0 and re.findall(r"Ran (\d+) tests? in [^\n]+",raw)==[str(n)] and len(successes)==n and len({x[1] for x in successes})==n and re.search(r"(?m)^OK\s*$",raw) is not None,("SUITE_FAILED_OR_SKIPPED",name,n,p.returncode))
    total+=n
need(total==112,"APP073_TEST_COUNT")
CATALOGS={'catalog': (17, '4e5e9c1af81a95db88c64122ed12fdfe1caed3a74cdf847a0864b7ad667fdfb2'), 'trust-catalog': (31, '4a35219f0b748ea0790db53effbc4378ca6fa09b4981ede51c4a45157c305f24'), 'trust-lifecycle-catalog': (10, 'b321ebfbaeac35cf5b876114ef2cf4aae9191fb6c64df1ceb38ae10e064b7bd7'), 'recovery-catalog': (3, 'cfbd74e98798e123f5fd7e7e16d689bc6c5b4875d145c4848d0189356db8b317'), 'recovery-custody-catalog': (2, '6274d007ef85fbc56675610c143956c0a862669dbaf35945a36b92ac87ede3fe'), 'recovery-reservation-catalog': (3, 'bdbd50ddab6ef20c0dd6a70c49a17cb93587c71983ee03c4528cffd9dddd3f18'), 'recovery-archive-catalog': (2, 'b0dd718f4d0d48d7b5f30cd2bdd73c3f294bc098966133039bba3d43071b4628'), 'evidence-transfer-catalog': (4, 'fb0c10379be7098347a9cd04d18a529e4ab5f91916a7f3097daa2da5a76299ee'), 'evidence-reception-catalog': (3, 'd03afd11c248fbb0b36401c452eb1703f4d63c0964ef52d3a1db5e63f75cf325'), 'evidence-bound-reception-catalog': (3, '7f5c3b3871a1ae70e84278d541709f90639a291407353c9d0984cadf2d7a7363'), 'evidence-acknowledgment-catalog': (2, '684b3719b906779a6920f8ea228c78f543dbe5b09c31107cdcf31209adb48c22'), 'evidence-ack-registry-catalog': (3, 'd5090883b878cda27bb6f30e4cb65add801bd2d23406788d648f058a5e7a84e6'), 'evidence-conflict-journal-catalog': (2, '7b432880733dff98865982de19df273e126e21566cd84919fdbc8b7ece257191'), 'evidence-journal-seal-catalog': (2, '4ea00ce7c11f90552ac1f0a063d573d7675faaea19f75705ed7a494eff14cd8e'), 'evidence-seal-continuity-catalog': (2, 'cca3a35d74fce8ba95f2e7c23deddc84725e0788da5cc026c032d898c646e5cd')}
for command,(n,pin) in CATALOGS.items():
    p=subprocess.run([sys.executable,"-I","-B","-S",str(FACADE),command],cwd=ROOT,env=env,capture_output=True,timeout=30)
    # Windows stdout text streams translate LF to CRLF. Normalize only the
    # final transport line ending for catalog identity, not source/test bytes.
    raw=p.stdout[:-2]+b"\n" if p.stdout.endswith(b"\r\n") else p.stdout
    need(p.returncode==0 and not p.stderr and hashlib.sha256(raw).hexdigest()==pin and len(json.loads(raw)["operations"])==n,"CATALOG_IDENTITY:"+command)
need(sha(ENGINE)==engine_sha and git("rev-parse","HEAD")==EXPECTED and git("rev-parse","HEAD^{tree}")==tree and not git("status","--porcelain"),"SOURCE_OR_BINARY_CHANGED")
print("APP073_C20_CHECKS=112/112_PASS")
print("APP073_C20_CATALOGS=15_CATALOGS_89_CONTRACTS")
print("APP073_C20_DEBUG_SHA256="+engine_sha)
print("APP073_C20_EXACT_HEAD="+EXPECTED)
print("APP073_C20_EXACT_TREE="+tree)
print("APP073_C20_NATIVE=PASS")
print("EXTERNAL_PIN_AUTHENTICATION=NOT_PROVEN")
print("GLOBAL_ANTIROLLBACK=NOT_PROVEN")
print("ARCHIVE_EXECUTION_AUTHORITY=NONE")
print("INDEPENDENT_KEY_CUSTODY=NOT_PROVEN")
print("DISTRIBUTED_ANTI_REPLAY=NOT_PROVEN")
print("DESTINATION_SIGNED_BY_SENDER=FALSE")
print("TRANSPORT_NETWORK=NOT_IMPLEMENTED")
print("BUREAU_SEPARATE_EXECUTION=NOT_EXECUTED")
print("JOURNAL_COMPLETENESS=NOT_PROVEN")
print("FORK_PREVENTION=NOT_PROVEN")
print("HISTORICAL_SEAL_TRUST=EXTERNAL_PIN_REQUIRED")
print("PRODUCTION=NOT_AUTHORIZED")
