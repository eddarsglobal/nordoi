#!/usr/bin/env python3
"""APP074 exact-head C20 supplement. Run only on a separately authorized CI head."""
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
suites=[('app041_exclusive_seal_successor', 'test_app041.py', 12), ('app042_verified_seal_chain', 'test_app042.py', 12), ('app043_portable_chain_archive', 'test_app043.py', 12), ('app044_signed_chain_archive', 'test_app044.py', 12), ('app045_archive_nonce_admission', 'test_app045.py', 12), ('app074_seal_successor_chain', 'test_successor_chain.py', 12), ('app074_portable_signed_archive', 'test_portable_signed_archive.py', 12), ('app074_archive_admission', 'test_archive_admission.py', 12)]
total=0
for folder,name,n in suites:
    p=subprocess.run([sys.executable,"-B","-m","unittest","discover","-s",str(ROOT/"examples/apps"/folder),"-p",name,"-v"],cwd=ROOT,env=env,capture_output=True,timeout=1500)
    raw=(p.stdout+p.stderr).decode("utf-8","replace");print(raw,flush=True)
    successes=re.findall(r"(?m)^(test_\w+) \(([^)]+)\) \.\.\. ok\s*$",raw)
    need(p.returncode==0 and re.findall(r"Ran (\d+) tests? in [^\n]+",raw)==[str(n)] and len(successes)==n and len({x[1] for x in successes})==n and re.search(r"(?m)^OK\s*$",raw) is not None,("SUITE_FAILED_OR_SKIPPED",name,n,p.returncode))
    total+=n
need(total==96,"APP074_TEST_COUNT")
CATALOGS={'catalog': (17, '4e5e9c1af81a95db88c64122ed12fdfe1caed3a74cdf847a0864b7ad667fdfb2'), 'evidence-ack-registry-catalog': (3, 'd5090883b878cda27bb6f30e4cb65add801bd2d23406788d648f058a5e7a84e6'), 'evidence-acknowledgment-catalog': (2, '684b3719b906779a6920f8ea228c78f543dbe5b09c31107cdcf31209adb48c22'), 'evidence-bound-reception-catalog': (3, '7f5c3b3871a1ae70e84278d541709f90639a291407353c9d0984cadf2d7a7363'), 'evidence-chain-archive-admission-catalog': (3, '0597221f1fb16c5e3e2dd64f5e3af85940e521b823d2e6440472717a147812b6'), 'evidence-chain-archive-catalog': (2, 'f8f35c4686cf7d471dd74b49c0b8220425e0cd7974019d70fb4a290a18768e33'), 'evidence-conflict-journal-catalog': (2, '7b432880733dff98865982de19df273e126e21566cd84919fdbc8b7ece257191'), 'evidence-journal-seal-catalog': (2, '4ea00ce7c11f90552ac1f0a063d573d7675faaea19f75705ed7a494eff14cd8e'), 'evidence-reception-catalog': (3, 'd03afd11c248fbb0b36401c452eb1703f4d63c0964ef52d3a1db5e63f75cf325'), 'evidence-seal-chain-catalog': (1, '73a9a4b1c3f8c567e1d37bde3768ef002ea7e2dafb85c4b17bb64b56e25425fd'), 'evidence-seal-continuity-catalog': (2, 'cca3a35d74fce8ba95f2e7c23deddc84725e0788da5cc026c032d898c646e5cd'), 'evidence-seal-successor-catalog': (2, '1b44eee9a1544dccefc66422a7265e5145a5f03d0c7e5892963a413e0c839ba4'), 'evidence-signed-chain-archive-catalog': (2, 'fd51cf968a1e82214e8cc6ed5b6e66fc14a2b9ae5e798fb3f32b39cb93450bd1'), 'evidence-transfer-catalog': (4, 'fb0c10379be7098347a9cd04d18a529e4ab5f91916a7f3097daa2da5a76299ee'), 'recovery-archive-catalog': (2, 'b0dd718f4d0d48d7b5f30cd2bdd73c3f294bc098966133039bba3d43071b4628'), 'recovery-catalog': (3, 'cfbd74e98798e123f5fd7e7e16d689bc6c5b4875d145c4848d0189356db8b317'), 'recovery-custody-catalog': (2, '6274d007ef85fbc56675610c143956c0a862669dbaf35945a36b92ac87ede3fe'), 'recovery-reservation-catalog': (3, 'bdbd50ddab6ef20c0dd6a70c49a17cb93587c71983ee03c4528cffd9dddd3f18'), 'trust-catalog': (31, '4a35219f0b748ea0790db53effbc4378ca6fa09b4981ede51c4a45157c305f24'), 'trust-lifecycle-catalog': (10, 'b321ebfbaeac35cf5b876114ef2cf4aae9191fb6c64df1ceb38ae10e064b7bd7')}
for command,(n,pin) in CATALOGS.items():
    p=subprocess.run([sys.executable,"-I","-B","-S",str(FACADE),command],cwd=ROOT,env=env,capture_output=True,timeout=30)
    # Windows stdout text streams translate LF to CRLF. Normalize only the
    # final transport line ending for catalog identity, not source/test bytes.
    raw=p.stdout[:-2]+b"\n" if p.stdout.endswith(b"\r\n") else p.stdout
    need(p.returncode==0 and not p.stderr and hashlib.sha256(raw).hexdigest()==pin and len(json.loads(raw)["operations"])==n,"CATALOG_IDENTITY:"+command)
need(sha(ENGINE)==engine_sha and git("rev-parse","HEAD")==EXPECTED and git("rev-parse","HEAD^{tree}")==tree and not git("status","--porcelain"),"SOURCE_OR_BINARY_CHANGED")
print("APP074_C20_CHECKS=96/96_PASS")
print("APP074_C20_CATALOGS=20_CATALOGS_99_CONTRACTS")
print("APP074_C20_DEBUG_SHA256="+engine_sha)
print("APP074_C20_EXACT_HEAD="+EXPECTED)
print("APP074_C20_EXACT_TREE="+tree)
print("APP074_C20_NATIVE=PASS")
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
print("LOCAL_NONCE_CONSUMPTION=PERMANENT_LOCAL_MARKER")
print("ARCHIVE_UNIQUENESS_ACROSS_DISTINCT_CHALLENGES=NOT_CLAIMED")
print("CRASH_DURABILITY=UNCLAIMED")
print("PRODUCTION=NOT_AUTHORIZED")
