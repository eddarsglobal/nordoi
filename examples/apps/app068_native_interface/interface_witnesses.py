"""APP-068 C20: thirteen retained native interface witnesses."""
import hashlib,json,os,statistics,subprocess,sys,tempfile,time
from pathlib import Path
D=Path(os.environ["NORDOI_C20_EVIDENCE"]);LAB=Path(__file__).resolve().parents[3];APPS=LAB/"examples/apps"
sys.path.insert(0,str(APPS/"app007_pinned_replay"))
import verify_app007 as pinned
ENGINE=Path(os.environ["NORDOI_FIX2_ENGINE"])
FACADE=APPS/"app068_unified_runtime/agent_runtime.py";AUDIT=APPS/"app010_readonly_dag_audit/audit_app010.py"
SOURCE=APPS/"app003_integrated_quality/src"
PY=[sys.executable,"-I","-B","-S"];NATIVE_ENV=dict(os.environ,PATH="/nonexistent-nordoi-native-path")
def need(v,r):
    if not v:raise RuntimeError(r)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def tree(p):return {str(x.relative_to(p)):sha(x) for x in p.rglob("*") if x.is_file()}
def run(cmd,env=None):
    return subprocess.run(list(map(str,cmd)),stdin=subprocess.DEVNULL,capture_output=True,timeout=180,env=env)
def good(p,code=0):
    need(p.returncode==code,("EXIT",p.returncode,p.stdout[-1500:],p.stderr[-1500:]))
    return [json.loads(x) for x in p.stdout.splitlines()]
def deny(p,root,expected):
    need(good(p,2)[0]["publication"]=="NOT_STARTED" and tree(root)==expected,"REJECTED_NO_EFFECT")
ep=sha(ENGINE);sp=pinned.source_tree_sha256(SOURCE)
checks=[]
def mark(x):checks.append(x);print(x+"=PASS",flush=True)
with tempfile.TemporaryDirectory(prefix="nordoi_fix2_") as tmp:
    base=Path(tmp);plan=base/"plan.json"
    plan.write_text(json.dumps({"schema":"NORDOI_AGENT_DAG_V1","nodes":[{"key_code":k,"depends_on":[],"gate":"always"} for k in (73,59,60,80)]}))
    pp=sha(plan)
    def common(root):return ["--plan",plan,"--engine",ENGINE,"--source-root",SOURCE,"--grant-output-dir",root,"--expected-engine-sha256",ep,"--expected-source-sha256",sp]
    def native(op,root,extra=(),args=None):
        return run([ENGINE,"agent-runtime",op,*(args if args is not None else common(root)+["--expected-plan-sha256",pp]),*extra],NATIVE_ENV)
    def legacy(root):return run(PY+[FACADE,"dag",*common(root)])
    def report(root,journal,code):
        p=run(PY+[AUDIT,"--dag-root",root,"--plan",plan,"--events",journal,"--expected-plan-sha256",pp])
        rec=good(p,code)[0];return p.stdout,rec
    def full(p,root):
        rows=good(p);files=tree(root)
        need(len(rows)==4 and all(e["status"]=="COMMITTED" for e in rows) and len(files)==8,"FULL_RESULT")
        return rows,files
    catalog=good(run([ENGINE,"agent-runtime","catalog"],NATIVE_ENV))[0]
    old=good(run(PY+[FACADE,"catalog"]))[0]
    need(len(catalog["operations"])==17 and {o["name"]:o["legacy_required_flags"] for o in catalog["operations"]}=={o["name"]:o["required_flags"] for o in old["operations"]},"CATALOG_PARITY")
    need({o["name"] for o in catalog["operations"] if o["backend"]=="NATIVE_IN_PROCESS"}=={"dag","checkpoint","resume-dag"},"NATIVE_SCOPE")
    mark("CATALOG_EXACT_LEGACY_CONTRACTS")
    (D/"catalog.json").write_text(json.dumps(catalog,indent=2,sort_keys=True)+"\n")
    root=base/"legacy";root.mkdir();expected=full(legacy(root),root)
    root=base/"native";root.mkdir();p=native("dag",root);need(full(p,root)==expected,"DAG_PARITY")
    mark("NATIVE_DAG_EXACT_RESULT_PARITY")
    root=base/"continuation";root.mkdir();p=native("checkpoint",root,["--stop-after",2]);need([x["step"] for x in good(p)]==[1,2],"CHECKPOINT")
    mark("NATIVE_CHECKPOINT")
    prefix=base/"prefix.jsonl";prefix.write_bytes(p.stdout);pin=sha(prefix);before=tree(root)
    raw,rec=report(root,prefix,3);need(rec["status"]=="INCONCLUSIVE" and "terminal_error" not in rec,"INDEPENDENT_AUDIT")
    audit=base/"audit.json";audit.write_bytes(raw);ap=sha(audit)
    args=["--prefix-events",prefix,"--expected-prefix-sha256",pin,"--audit-report",audit,"--expected-audit-sha256",ap]
    deny(native("resume-dag",root,args[:-2]),root,before);mark("MISSING_AUDIT_DENIED")
    deny(native("resume-dag",root,args[:-1]+["0"*64]),root,before);mark("AUDIT_PIN_DENIED")
    bad=base/"bad-audit.json";rec2=dict(rec,original_events_sha256="0"*64);bad.write_text(json.dumps(rec2))
    deny(native("resume-dag",root,args[:-4]+["--audit-report",bad,"--expected-audit-sha256",sha(bad)]),root,before);mark("AUDIT_PREFIX_BINDING_DENIED")
    rec2=json.loads(raw);rec2["verified_jobs"][0]["files"][0]["observed_sha256"]="0"*64;bad.write_text(json.dumps(rec2))
    deny(native("resume-dag",root,args[:-4]+["--audit-report",bad,"--expected-audit-sha256",sha(bad)]),root,before);mark("AUDIT_FILE_CONTRADICTION_DENIED")
    q=native("resume-dag",root,args);need([x["step"] for x in good(q)]==[3,4],"SUFFIX")
    need(sha(prefix)==pin and sha(audit)==ap and all(tree(root).get(k)==v for k,v in before.items()),"HISTORY_PRESERVATION")
    need(tree(root)==expected[1] and [json.loads(l) for l in (p.stdout+q.stdout).splitlines()]==expected[0],"RESUME_PARITY")
    journal=base/"full.jsonl";journal.write_bytes(p.stdout+q.stdout);need(report(root,journal,0)[1]["status"]=="PASS","FINAL_AUDIT")
    mark("AUDITED_NATIVE_CONTINUATION")
    denied=base/"denied";denied.mkdir()
    deny(native("verify-portable",denied),denied,{});mark("LEGACY_ROUTE_NO_FALLBACK")
    deny(native("dag",denied,["--expected-plan-sha256",pp]),denied,{});mark("DUPLICATE_FLAG_DENIED")
    deny(native("dag",denied,["--script","/tmp/none"]),denied,{});mark("UNKNOWN_FLAG_DENIED")
    argv=common(denied)+["--expected-plan-sha256",pp];argv[3]=FACADE
    deny(native("dag",denied,args=argv),denied,{});mark("EXECUTABLE_IDENTITY_DENIED")
    argv=common(denied)+["--expected-plan-sha256",pp];argv[9]="0"*64
    deny(native("dag",denied,args=argv),denied,{});mark("ENGINE_PIN_DENIED")
    need(len(checks)==13,"CHECK_COUNT")
    (D/"witnesses.json").write_text(json.dumps({"passed":checks,"count":13},indent=2)+"\n")
    print("FIX2_NEW_WITNESSES=13/13_PASS",flush=True)
