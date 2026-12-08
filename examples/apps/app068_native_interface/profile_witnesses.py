"""APP-068 C20: six retained cross-build witnesses; no timing threshold."""
import hashlib,json,os,statistics,subprocess,sys,tempfile,time
from pathlib import Path
D=Path(os.environ["NORDOI_C20_EVIDENCE"])
LAB=Path(__file__).resolve().parents[3]
APPS=LAB/"examples/apps"
sys.path.insert(0,str(APPS/"app007_pinned_replay"))
import verify_app007 as pinned
OLD=Path(os.environ["NORDOI_FIX1_DEBUG"])
ENGINE=Path(os.environ["NORDOI_FIX1_RELEASE"])
FACADE=APPS/"app068_unified_runtime/agent_runtime.py"
SOURCE=APPS/"app003_integrated_quality/src"
PY=[sys.executable,"-I","-B","-S"]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def tree(p):return {str(f.relative_to(p)):sha(f) for f in p.rglob("*") if f.is_file()}
def run(cmd,env=None):
    t=time.perf_counter_ns()
    p=subprocess.run(list(map(str,cmd)),stdin=subprocess.DEVNULL,capture_output=True,timeout=180,env=env)
    return p,(time.perf_counter_ns()-t)/1e9
def require(v,msg):
    if not v:raise RuntimeError(msg)
def good(p):
    require(p.returncode==0,("COMMAND",p.returncode,p.stdout[-1500:],p.stderr[-1500:]))
    return [json.loads(x) for x in p.stdout.splitlines()]
def rejected(p,root,expected):
    require(p.returncode==2 and json.loads(p.stdout)["publication"]=="NOT_STARTED" and tree(root)==expected,"REJECTION_OR_EFFECT")
def med(x):return statistics.median(x)
ep={str(e):sha(e) for e in (OLD,ENGINE)}
sp=pinned.source_tree_sha256(SOURCE)
with tempfile.TemporaryDirectory(prefix="nordoi_r4fix1_") as tmp:
    base=Path(tmp);plan=base/"plan.json"
    plan.write_text(json.dumps({"schema":"NORDOI_AGENT_DAG_V1","nodes":[{"key_code":k,"depends_on":[],"gate":"always"} for k in (73,59,60,80)]}))
    pp=sha(plan)
    native_env=dict(os.environ);native_env["PATH"]="/nonexistent-nordoi-native-path"
    def facade(engine,mode,root,op="dag",extra=(),override=None):
        cmd=PY+[FACADE]
        if mode=="native":cmd+=["--backend","native"]
        cmd += [op,"--engine",engine,"--source-root",SOURCE,"--expected-engine-sha256",override or ep[str(engine)],"--expected-source-sha256",sp,"--plan",plan,"--grant-output-dir",root]
        if mode=="native" or op!="dag":cmd+=["--expected-plan-sha256",pp]
        return run(cmd+list(extra))
    def direct(root,extra=(),override=None):
        return run([ENGINE,"agent-dag-native",plan,SOURCE,"--grant-output-dir",root,"--expected-engine-sha256",override or ep[str(ENGINE)],"--expected-source-sha256",sp,"--expected-plan-sha256",pp,*extra],native_env)
    def full(p,root):
        events=good(p);files=tree(root)
        require(len(events)==4 and all(e["status"]=="COMMITTED" for e in events) and len(files)==8,"FULL_WORK_NOT_EQUIVALENT")
        return events,files
    def audit(root,events):
        journal=base/"audit.jsonl";journal.write_bytes(events)
        p,_=run(PY+[APPS/"app010_readonly_dag_audit/audit_app010.py","--dag-root",root,"--plan",plan,"--events",journal,"--expected-plan-sha256",pp])
        require(good(p)[0]["status"]=="PASS","INDEPENDENT_AUDIT")
    release_reference=base/"release-reference";release_reference.mkdir()
    p,_=direct(release_reference)
    canonical=full(p,release_reference)
    # Six new build-profile interoperability and integrity witnesses, not a
    # rerun of historical test modules.
    checks=[]
    def mark(name):checks.append(name);print(name+"=PASS",flush=True)
    oldroot=base/"debug-reference";oldroot.mkdir()
    p,_=facade(OLD,"legacy",oldroot)
    require(full(p,oldroot)==canonical,"DEBUG_RELEASE_RECEIPT_PARITY")
    mark("DEBUG_RELEASE_EXACT_RESULT_PARITY")
    root=base/"cross-build-resume";root.mkdir()
    p,_=facade(OLD,"legacy",root,"checkpoint",("--stop-after",2))
    require([x["step"] for x in good(p)]==[1,2],"DEBUG_PREFIX")
    prefix=base/"debug-prefix.jsonl";prefix.write_bytes(p.stdout);prefix_pin=sha(prefix);before=tree(root)
    q,_=facade(ENGINE,"native",root,"resume-dag",("--prefix-events",prefix,"--expected-prefix-sha256",prefix_pin))
    require([x["step"] for x in good(q)]==[3,4] and sha(prefix)==prefix_pin and all(tree(root).get(k)==v for k,v in before.items()),"CROSS_BUILD_SUFFIX")
    require(tree(root)==canonical[1] and [json.loads(x) for x in (p.stdout+q.stdout).splitlines()]==canonical[0],"CROSS_BUILD_OUTPUT")
    audit(root,p.stdout+q.stdout);mark("DEBUG_CHECKPOINT_RELEASE_NATIVE_RESUME")
    root=base/"release-direct-checkpoint";root.mkdir()
    p,_=direct(root,("--stop-after",2));require([x["step"] for x in good(p)]==[1,2],"RELEASE_PREFIX")
    prefix=base/"release-prefix.jsonl";prefix.write_bytes(p.stdout);pin=sha(prefix);before=tree(root)
    q,_=direct(root,("--prefix-events",prefix,"--expected-prefix-sha256",pin))
    require([x["step"] for x in good(q)]==[3,4] and sha(prefix)==pin and all(tree(root).get(k)==v for k,v in before.items()),"NATIVE_SUFFIX")
    audit(root,p.stdout+q.stdout);require(tree(root)==canonical[1],"DIRECT_PARITY")
    mark("RELEASE_DIRECT_CHECKPOINT_AND_RESUME")
    denied=base/"denied";denied.mkdir()
    p,_=direct(denied,override="0"*64);rejected(p,denied,{})
    mark("RELEASE_ENGINE_PIN_DENIAL")
    denied=base/"bad-prefix";denied.mkdir()
    p,_=direct(denied,("--stop-after",2));good(p)
    prefix=base/"bad-prefix.jsonl";prefix.write_bytes(p.stdout)
    before=tree(denied)
    q,_=direct(denied,("--prefix-events",prefix,"--expected-prefix-sha256","0"*64));rejected(q,denied,before)
    mark("RELEASE_PREFIX_PIN_DENIAL")
    q,_=facade(ENGINE,"native",base/"denied","dag",override="0"*64);rejected(q,base/"denied",{})
    mark("RELEASE_FACADE_PRELAUNCH_PIN_DENIAL")
    require(len(checks)==6,"WITNESS_COUNT")
    (D/"witnesses.json").write_text(json.dumps({"passed":checks,"count":6},indent=2)+"\n")
    print("FIX1_NEW_PROFILE_WITNESSES=6/6_PASS",flush=True)
