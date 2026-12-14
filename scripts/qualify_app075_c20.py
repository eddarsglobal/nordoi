#!/usr/bin/env python3
"""APP075 exact-head C20 supplement: historical U09 and integrated facade witnesses."""
from pathlib import Path
import ast,hashlib,json,os,re,shutil,subprocess,sys,tempfile,time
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
HISTORICAL=[("app046_portable_admission_evidence","test_app046.py"),("app047_signed_admission_evidence","test_app047.py"),("app048_sender_admission_ack_registry","test_app048.py"),("app049_admission_conflict_journal","test_app049.py"),("app050_conflict_journal_seal","test_app050.py")]
INTEGRATION=[("app075_admission_evidence","test_admission_evidence.py"),("app075_admission_ack_registry","test_admission_ack_registry.py"),("app075_admission_conflict_seal","test_admission_conflict_seal.py")]
def qualify(args,n,limit,label):
    print("APP075_C20_START="+label,flush=True)
    start=time.monotonic()
    with tempfile.TemporaryFile() as logs:
        try:
            p=subprocess.run(args,cwd=ROOT,env=env,stdin=subprocess.DEVNULL,stdout=logs,stderr=subprocess.STDOUT,timeout=limit)
        except subprocess.TimeoutExpired:
            logs.seek(0);print(logs.read().decode("utf-8","replace"),flush=True)
            print("APP075_C20_TIMEOUT="+label,flush=True);raise
        logs.seek(0);raw=logs.read().decode("utf-8","replace");print(raw,flush=True)
    successes=re.findall(r"(?m)^(test_\w+) \(([^)]+)\) \.\.\. ok\s*$",raw)
    need(p.returncode==0 and re.findall(r"Ran (\d+) tests? in [^\n]+",raw)==[str(n)] and len(successes)==n and len({x[1] for x in successes})==n and re.search(r"(?m)^OK\s*$",raw) is not None,("SUITE_FAILED_OR_SKIPPED",label,n,p.returncode))
    print("APP075_C20_PASS="+label+";"+str(n)+";"+str(round(time.monotonic()-start,3)),flush=True)
    return n
total=0
for folder,name in HISTORICAL:
    total+=qualify([sys.executable,"-B","-m","unittest","discover","-s",str(ROOT/"examples/apps"/folder),"-p",name,"-v"],12,1500,folder)
need(total==60,"HISTORICAL_COUNT")
for folder,name in INTEGRATION:
    path=ROOT/"examples/apps"/folder/name
    names=[c.name+"."+x.name for c in ast.parse(path.read_bytes()).body if isinstance(c,ast.ClassDef) for x in c.body if isinstance(x,ast.FunctionDef) and x.name.startswith("test_")]
    need(len(names)==12 and len(set(names))==12 and sum(x.startswith("Dispatcher.") for x in names)==8 and sum(x.startswith("RealRoutes.") for x in names)==4,"INTEGRATION_TEST_IDENTITY")
    for test in names:
        total+=qualify([sys.executable,"-B",str(path),test,"-v"],1,90 if test.startswith("Dispatcher.") else 600,folder+"/"+test)
need(total==96,"APP075_TEST_COUNT")
CATALOGS={'catalog': [17, '4e5e9c1af81a95db88c64122ed12fdfe1caed3a74cdf847a0864b7ad667fdfb2'], 'evidence-ack-registry-catalog': [3, 'd5090883b878cda27bb6f30e4cb65add801bd2d23406788d648f058a5e7a84e6'], 'evidence-acknowledgment-catalog': [2, '684b3719b906779a6920f8ea228c78f543dbe5b09c31107cdcf31209adb48c22'], 'evidence-admission-ack-registry-catalog': [3, 'bb2dcb08b19d3f94dde6547cda8e93baaaee3e8786257ddedc7713efc7d95615'], 'evidence-admission-conflict-journal-catalog': [2, '0d1a74585e684e4f404aa44d42e859dc25fb053575e6e61bacad1b8abbaa9472'], 'evidence-admission-journal-seal-catalog': [4, '0a8aa1c0d994955e135bbb2b368489343eea600628766b694be5b4f0b0285098'], 'evidence-admission-package-catalog': [2, '431ecb6676fa425c6b14b5683ed479d5aaa23015878bbdf0b7c30eb835a8a4c1'], 'evidence-bound-reception-catalog': [3, '7f5c3b3871a1ae70e84278d541709f90639a291407353c9d0984cadf2d7a7363'], 'evidence-chain-archive-admission-catalog': [3, '0597221f1fb16c5e3e2dd64f5e3af85940e521b823d2e6440472717a147812b6'], 'evidence-chain-archive-catalog': [2, 'f8f35c4686cf7d471dd74b49c0b8220425e0cd7974019d70fb4a290a18768e33'], 'evidence-conflict-journal-catalog': [2, '7b432880733dff98865982de19df273e126e21566cd84919fdbc8b7ece257191'], 'evidence-journal-seal-catalog': [2, '4ea00ce7c11f90552ac1f0a063d573d7675faaea19f75705ed7a494eff14cd8e'], 'evidence-reception-catalog': [3, 'd03afd11c248fbb0b36401c452eb1703f4d63c0964ef52d3a1db5e63f75cf325'], 'evidence-seal-chain-catalog': [1, '73a9a4b1c3f8c567e1d37bde3768ef002ea7e2dafb85c4b17bb64b56e25425fd'], 'evidence-seal-continuity-catalog': [2, 'cca3a35d74fce8ba95f2e7c23deddc84725e0788da5cc026c032d898c646e5cd'], 'evidence-seal-successor-catalog': [2, '1b44eee9a1544dccefc66422a7265e5145a5f03d0c7e5892963a413e0c839ba4'], 'evidence-signed-admission-catalog': [2, '152df447127aa6c565615818c8a0277c14b5c1035924876f22a29cd25e8c3d41'], 'evidence-signed-chain-archive-catalog': [2, 'fd51cf968a1e82214e8cc6ed5b6e66fc14a2b9ae5e798fb3f32b39cb93450bd1'], 'evidence-transfer-catalog': [4, 'fb0c10379be7098347a9cd04d18a529e4ab5f91916a7f3097daa2da5a76299ee'], 'recovery-archive-catalog': [2, 'b0dd718f4d0d48d7b5f30cd2bdd73c3f294bc098966133039bba3d43071b4628'], 'recovery-catalog': [3, 'cfbd74e98798e123f5fd7e7e16d689bc6c5b4875d145c4848d0189356db8b317'], 'recovery-custody-catalog': [2, '6274d007ef85fbc56675610c143956c0a862669dbaf35945a36b92ac87ede3fe'], 'recovery-reservation-catalog': [3, 'bdbd50ddab6ef20c0dd6a70c49a17cb93587c71983ee03c4528cffd9dddd3f18'], 'trust-catalog': [31, '4a35219f0b748ea0790db53effbc4378ca6fa09b4981ede51c4a45157c305f24'], 'trust-lifecycle-catalog': [10, 'b321ebfbaeac35cf5b876114ef2cf4aae9191fb6c64df1ceb38ae10e064b7bd7']}
for command,(n,pin) in CATALOGS.items():
    p=subprocess.run([sys.executable,"-I","-B","-S",str(FACADE),command],cwd=ROOT,env=env,capture_output=True,timeout=30)
    raw=p.stdout[:-2]+b"\n" if p.stdout.endswith(b"\r\n") else p.stdout
    need(p.returncode==0 and not p.stderr and hashlib.sha256(raw).hexdigest()==pin and len(json.loads(raw)["operations"])==n,"CATALOG_IDENTITY:"+command)
need(len(CATALOGS)==25 and sum(v[0] for v in CATALOGS.values())==112,"CATALOG_TOTAL")
need(sha(ENGINE)==engine_sha and git("rev-parse","HEAD")==EXPECTED and git("rev-parse","HEAD^{tree}")==tree and not git("status","--porcelain"),"SOURCE_OR_BINARY_CHANGED")
print("APP075_C20_CHECKS=96/96_PASS")
print("APP075_C20_CATALOGS=25_CATALOGS_112_CONTRACTS")
print("APP075_C20_DEBUG_SHA256="+engine_sha)
print("APP075_C20_EXACT_HEAD="+EXPECTED)
print("APP075_C20_EXACT_TREE="+tree)
print("APP075_C20_NATIVE=PASS")
print("LOCAL_ACK_EXCLUSIVITY=COOPERATING_SENDERS_SAME_STABLE_REGISTRY")
print("CONFLICT_PERSISTENCE=LOCAL_AUTHENTICATED_JOURNAL")
print("SEAL_SCOPE=EXTERNALLY_PINNED_BOUNDED_INVENTORY")
print("EXCLUSIVE_SUCCESSOR=NOT_IMPLEMENTED")
print("FRAUD_PROVEN=FALSE")
print("JOURNAL_COMPLETENESS=NOT_PROVEN")
print("GLOBAL_ANTIROLLBACK=NOT_PROVEN")
print("DISTRIBUTED_ANTI_REPLAY=NOT_PROVEN")
print("INDEPENDENT_KEY_CUSTODY=NOT_PROVEN")
print("EXTERNAL_PIN_AUTHENTICATION=NOT_PROVEN")
print("CRASH_DURABILITY=UNCLAIMED")
print("NATIVE_ADMISSION_GATES=12_UNMET")
print("BUREAU_SEPARATE_EXECUTION=NOT_EXECUTED")
print("PRODUCTION=NOT_AUTHORIZED")
