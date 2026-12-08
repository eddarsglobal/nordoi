"""APP-069 R4: explicit signed restore + audited native continuation.
Receiver inputs only. One APP018 lock, both permissions before restoration.
No lower-tier fallback, implicit destination, auto retry, or claimed transaction.
"""
from pathlib import Path
from types import SimpleNamespace
import hashlib,json,re,subprocess,sys,tempfile
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
APPS=HERE.parent
sys.path.insert(0,str(APPS/"app020_signed_head_provenance"))
import receiver_app020 as signed
anchor=signed.anchor
portable=signed.portable
pinned=signed.pinned
require=signed.require
SCHEMA="NORDOI_AGENT_SIGNED_CONTINUATION_V1"
FLAGS=("anchor-root","authority-id","receiver-id","trusted-public-key",
       "expected-public-key-sha256","signed-statement","detached-signature",
       "minimum-sequence","minimum-generation","receiver-roster","receiver-policy",
       "portable-dir","engine","source-root","restore-root","expected-engine-sha256")
def parse(argv):
    require(len(argv)==1+2*len(FLAGS) and argv[0]=="continue","CONTINUATION_ARGUMENT_COUNT")
    d={}
    for k,v in zip(argv[1::2],argv[2::2]):
        require(k.startswith("--") and k[2:] in FLAGS and k[2:] not in d,
                "CONTINUATION_UNKNOWN_OR_DUPLICATE_FLAG")
        require(bool(v) and not v.startswith("-") and "\0" not in v,"CONTINUATION_VALUE")
        name=k[2:]
        if name.endswith("-sha256"):
            require(re.fullmatch(r"[0-9a-f]{64}",v) is not None,"CONTINUATION_PIN")
        if name in ("minimum-sequence","minimum-generation"):
            require(re.fullmatch(r"[1-9][0-9]{0,6}",v) is not None,"CONTINUATION_FLOOR")
            v=int(v)
            require(v<=(128 if name=="minimum-sequence" else 1000000),"CONTINUATION_FLOOR")
        d[name]=v
    require(set(d)==set(FLAGS),"CONTINUATION_MISSING_FLAG")
    return SimpleNamespace(**{k.replace("-","_"):v for k,v in d.items()})
def disjoint(a,b):
    a,b=a.resolve(strict=True),b.resolve(strict=True)
    return a!=b and a not in b.parents and b not in a.parents
def hash_bytes(raw):return hashlib.sha256(raw).hexdigest()
def preflight(args,head,policy,action,engine,source):
    require(policy["engine_sha256"]==args.expected_engine_sha256,"CONTINUATION_ENGINE_POLICY_PIN")
    require(pinned.engine_sha256(engine)==args.expected_engine_sha256,"CONTINUATION_ENGINE_PIN")
    require(pinned.source_tree_sha256(source)==policy["source_tree_sha256"],"CONTINUATION_SOURCE_PIN")
    p=subprocess.run([str(engine.resolve(strict=True)),"agent-trust","roster-policy-check",
        "--receiver-roster",args.receiver_roster,"--expected-roster-sha256",head["roster_sha256"],
        "--receiver-minimum-generation",str(head["roster_generation"]),
        "--receiver-policy",args.receiver_policy,"--action",action],
        stdin=subprocess.DEVNULL,capture_output=True,timeout=30,shell=False)
    require(p.returncode==0 and 0<len(p.stdout)<=8192,"CONTINUATION_NATIVE_PREFLIGHT_DENIED")
    r=json.loads(p.stdout)
    expected={"schema":"NORDOI_AGENT_NATIVE_TRUST_VALIDATION_V1","status":"POLICY_SELECTED",
              "policy_id":policy["policy_id"],"policy_sha256":head["active_policy_sha256"],
              "roster_sha256":head["roster_sha256"],"generation":head["roster_generation"],
              "action":action,"package_admission":"NOT_PERFORMED","native_effects":"NONE",
              "production":"NOT_AUTHORIZED"}
    require(all(r.get(k)==v for k,v in expected.items()),"CONTINUATION_NATIVE_PREFLIGHT_CONTRADICTION")
def current(args,root,pkg,dest):
    head,payload=signed.verified_signed_head(args,root)
    records=[]
    for action in ("restore","resume"):
        checked,roster,policy,manifest=anchor.active_locked(root,Path(args.receiver_roster),
            action,Path(args.receiver_policy),pkg,dest)
        require(checked==head,"CONTINUATION_HEAD_CHANGED")
        records.append((roster,policy,manifest))
    require(records[0]==records[1],"CONTINUATION_PERMISSIONS_CONTRADICTION")
    return (head,payload,*records[0])
def run(args,state):
    root,pkg,dest,engine,source=map(Path,(args.anchor_root,args.portable_dir,args.restore_root,args.engine,args.source_root))
    require(dest.is_dir() and not dest.is_symlink() and not any(dest.iterdir()),"CONTINUATION_FRESH_DESTINATION_REQUIRED")
    for p in (root,pkg,engine,source,Path(args.receiver_roster),Path(args.receiver_policy),
              Path(args.trusted_public_key),Path(args.signed_statement),Path(args.detached_signature)):
        require(disjoint(dest,p),"CONTINUATION_DESTINATION_OVERLAP")
    for p in (root,pkg):
        require(disjoint(engine,p) and disjoint(source,p),"CONTINUATION_ENGINE_SOURCE_OVERLAP")
    with anchor.locked(root):
        initial=current(args,root,pkg,dest)
        head,payload,roster,policy,manifest=initial
        for action in ("restore","resume"):preflight(args,head,policy,action,engine,source)
        # Reuse actual APP015 replay. Do not execute anything in destination yet.
        proof=signed.roster.previous.admitted_replay(policy,pkg,engine,source)
        require(proof["status"]=="PASS" and proof["native_receipts_exactly_equal"] is True,
                "CONTINUATION_REPLAY_DENIED")
        require(current(args,root,pkg,dest)==initial,"CONTINUATION_TRUST_CHANGED_BEFORE_RESTORE")
        for action in ("restore","resume"):preflight(args,head,policy,action,engine,source)
        require(not any(dest.iterdir()),"CONTINUATION_DESTINATION_CHANGED")
        # No rollback claim: even a failed restore can leave partial effects.
        state["effect_started"]=True
        receipt=portable.restore(pkg,policy["portable_sha256"],dest)
        require(receipt["status"]=="RESTORED","CONTINUATION_RESTORE_UNCERTAIN")
        state["restored"]=True
        require(current(args,root,pkg,dest)==initial,"CONTINUATION_TRUST_CHANGED_AFTER_RESTORE")
        preflight(args,head,policy,"resume",engine,source)
        plan=pkg/"handoff/plan.json";prefix=pkg/"handoff/native-prefix.jsonl"
        report,code=portable.independent.audit(dest,plan,prefix,manifest["plan_sha256"])
        require(code==3 and report["status"]=="INCONCLUSIVE"
                and report.get("terminal_error") is None
                and report["original_events_sha256"]==manifest["prefix_sha256"]
                and 0<report["events_checked"]<report["nodes_in_plan"],
                "CONTINUATION_PREFIX_AUDIT_DENIED")
        # APP010's separate audit is pinned as exact bytes for APP068 native Rust.
        raw=(json.dumps(report,ensure_ascii=True,sort_keys=True,separators=(",",":"))+"\n").encode()
        with tempfile.TemporaryDirectory(prefix="nordoi-069-signed-audit-") as tmp:
            audit_file=Path(tmp)/"prefix-audit.json";audit_file.write_bytes(raw)
            require(pinned.engine_sha256(engine)==args.expected_engine_sha256,"CONTINUATION_ENGINE_CHANGED")
            p=subprocess.run([str(engine.resolve(strict=True)),"agent-runtime","resume-dag",
                "--plan",str(plan),"--source-root",str(source),"--grant-output-dir",str(dest),
                "--expected-engine-sha256",args.expected_engine_sha256,
                "--expected-source-sha256",policy["source_tree_sha256"],
                "--expected-plan-sha256",manifest["plan_sha256"],"--engine",str(engine),
                "--prefix-events",str(prefix),"--expected-prefix-sha256",manifest["prefix_sha256"],
                "--audit-report",str(audit_file),"--expected-audit-sha256",hash_bytes(raw)],
                stdin=subprocess.DEVNULL,capture_output=True,timeout=180,shell=False)
            require(p.returncode==0 and 0<len(p.stdout)<=524288,"CONTINUATION_NATIVE_SUFFIX_UNCERTAIN")
            # Validate the original prefix + genuine suffix against real output files.
            prefix_raw=prefix.read_bytes()
            require(hash_bytes(prefix_raw)==manifest["prefix_sha256"],"CONTINUATION_PREFIX_CHANGED")
            suffix=[json.loads(line) for line in p.stdout.splitlines()]
            require([e["step"] for e in suffix]==list(range(report["events_checked"]+1,report["nodes_in_plan"]+1)),
                    "CONTINUATION_SUFFIX_SEQUENCE")
            full=Path(tmp)/"full-dag.jsonl";full.write_bytes(prefix_raw+p.stdout)
            final,code=portable.independent.audit(dest,plan,full,manifest["plan_sha256"])
            require(code==0 and final["status"]=="PASS","CONTINUATION_FINAL_AUDIT_UNCERTAIN")
            require(current(args,root,pkg,dest)==initial,"CONTINUATION_FINAL_TRUST_CHANGED")
            require(pinned.engine_sha256(engine)==args.expected_engine_sha256
                    and pinned.source_tree_sha256(source)==policy["source_tree_sha256"],
                    "CONTINUATION_FINAL_ENGINE_SOURCE_CHANGED")
        # Successful stdout is only the actual native suffix; no extra receipt.
        sys.stdout.buffer.write(p.stdout);sys.stdout.buffer.flush()
        return 0
def main(argv=None):
    state={"effect_started":False,"restored":False}
    try:return run(parse(sys.argv[1:] if argv is None else argv),state)
    except (signed.Denied,signed.roster.Denied,signed.roster.previous.Denied,
            signed.roster.previous.replay.Reject,portable.Refused,
            portable.inner.Refused,pinned.Denied,signed.audit.AuditRejected,
            OSError,ValueError) as e:
        unknown=state["effect_started"]
        anchor.emit({"schema":SCHEMA,"status":"INCONCLUSIVE" if unknown else "REJECTED",
            "publication":"UNKNOWN" if unknown else "NOT_STARTED",
            "error_code":getattr(e,"code","CONTINUATION_INPUT_REJECTED"),
            "restore_completed":state["restored"],"automatic_retry":"NONE","production":"NOT_AUTHORIZED"})
        return 3 if unknown else 2
    except (Exception,KeyboardInterrupt):
        # Unexpected failure or uncertain replay/child outcome is never success.
        anchor.emit({"schema":SCHEMA,"status":"INCONCLUSIVE",
            "publication":"UNKNOWN" if state["effect_started"] else "NOT_STARTED",
            "error_code":"CONTINUATION_OUTCOME_UNCERTAIN","restore_completed":state["restored"],
            "automatic_retry":"NONE","production":"NOT_AUTHORIZED"})
        return 3
if __name__=="__main__":raise SystemExit(main())
