#!/usr/bin/env python3
"""Deterministic role-specific checks, not independent Bureau certification."""
import argparse
import ast
import json
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts import roadmap_guardian as guardian
from scripts import app_research_guardian as research
PARENT="eb9d5098eff53f9557772f762093830e18529c80"
APP=ROOT/"examples/apps/app061_exclusive_authenticated_contradiction_seal_successor"
GATE=ROOT/"governance/NORDOI_APP061_EXCLUSIVE_AUTHENTICATED_CONTRADICTION_SEAL_SUCCESSOR_V1.json"

def need(v,code):
    if not v: raise ValueError(code)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--role",required=True,choices=guardian.ROLE_IDS)
    p.add_argument("--proof-dir",required=True,type=Path)
    a=p.parse_args()
    source=(APP/"successor_app061.py").read_text("utf-8")
    tests=(APP/"test_app061.py").read_text("utf-8")
    demo=(APP/"demo_app061.py").read_text("utf-8")
    wf=(ROOT/".github/workflows/nordoi_app061_exclusive_authenticated_contradiction_seal_successor.yml").read_text("utf-8")
    g=json.loads(GATE.read_text("utf-8"))
    historical=guardian.audit(ROOT)
    current=research.audit(ROOT)
    need(historical["REVIEWS_SUBMITTED"]==0 and historical["BUREAU_CERTIFICATION"]=="PENDING"
         and historical["R6G"]=="LOCKED_BY_SEQUENCE"
         and current["APP_BUREAU_FORMAL_CERTIFICATION"]=="NOT_CERTIFIED","GUARDIAN_CONTRADICTION")
    need(g["parent_exact_sha"]==PARENT and g["total_tests_per_os"]==1358
         and g["new_tests_per_os"]==12 and g["prior_app_regressions_per_os"]==1346
         and g["total_expected_four_os_tests"]==5432 and g["demo_assertions_per_os"]==8
         and g["native_admission_gates_unmet"]==12 and g["production"]=="NOT_AUTHORIZED"
         and g["formal_bureau_certification"]=="NOT_CERTIFIED","GATE_CONTRADICTION")
    changed=set(subprocess.check_output(["git","diff","--name-only",PARENT,"HEAD"],cwd=ROOT,text=True).splitlines())
    allowed={"RoadMap_APP061.md", "governance/NORDOI_APP061_EXCLUSIVE_AUTHENTICATED_CONTRADICTION_SEAL_SUCCESSOR_V1.json", ".github/workflows/nordoi_app061_exclusive_authenticated_contradiction_seal_successor.yml", ".github/workflows/nordoi_app061_bureau_machine.yml", "scripts/app061_bureau_machine_review.py", "examples/apps/app061_exclusive_authenticated_contradiction_seal_successor/successor_app061.py", "examples/apps/app061_exclusive_authenticated_contradiction_seal_successor/test_app061.py", "examples/apps/app061_exclusive_authenticated_contradiction_seal_successor/demo_app061.py"}
    # Explicit adoption paths; no wildcard and no relaxation of frozen historical records.
    allowed.update([".agentique-ai/AI_SPEC.md",".agentique-ai/AI_CODING.md",".agentique-ai/AI_REASONING.md",".agentique-ai/AI_OPTIMIZATION.md",".agentique-ai/AI_RESEARCH.md",".agentique-ai/UPDATE.md",".agentique-ai/ADOPTION.json","AGENTS.md","PROJECT.md"])
    need(changed==allowed,"HISTORICAL_OR_UNEXPECTED_CHANGE")
    adoption=json.loads((ROOT/".agentique-ai/ADOPTION.json").read_text("utf-8"))
    need(adoption["master"]["commit_sha"]=="167b667073d825695f889a9fb51a3de57e30ac21" and adoption["master"]["repository_id"]==1475905692 and adoption["master"]["read_only"] is True,"MASTER_IDENTITY_MISMATCH")
    need(adoption["repository_instance"]["last_included_update"]=="UPDATE-0001","UPDATE_ID_MISMATCH")
    pinned={"AI_SPEC.md":"15e1fdb9b3c77091930c7899f29ca0668489c632","AI_CODING.md":"4e63d9b0a4720424872a89f19dd1cd3034e9018f","AI_REASONING.md":"7932d66e253483521eb541e91401dcdf03d5f41c","AI_OPTIMIZATION.md":"f54f9db7279fb7a2c8bd060bfbd002f7c0ba9bcb","AI_RESEARCH.md":"dace03c6a3305d942ba0244f277cadcd852d0cb7","UPDATE.md":"d309a999ce6c85024882cce1a10d2849f28543db"}
    need(set(adoption["official_files"])==set(pinned),"UPDATE_FILE_SET_MISMATCH")
    for name,pin in pinned.items():
        item=adoption["official_files"][name]
        need(item["local_path"]==".agentique-ai/"+name and item["git_blob_sha1"]==pin,"UPDATE_PROVENANCE_MISMATCH")
        observed=subprocess.check_output(["git","rev-parse","HEAD:"+item["local_path"]],cwd=ROOT,text=True).strip()
        need(observed==pin,"UPDATE_BLOB_MISMATCH:"+name)
    need("MANDATORY ENTRY CHECK" in (ROOT/"AGENTS.md").read_text("utf-8"),"ENTRY_UPDATE_PROTOCOL_MISSING")
    checks={
      "ATLAS":[(source,"seal_app060 as prior"),(source,"prior.transition("),(source,"prior.audit("),(tests,"test_01_real_admission_and_live_audit")],
      "FERRUM":[(source,"folder.mkdir(mode=0o700)"),(tests,"test_04_concurrent_distinct_branches_one_winner"),(wf,"cargo build --offline --bin nordoi")],
      "BOUNDARY":[(source,"prior.prior.separate(root,live)"),(source,"SUCCESSOR_INCOMPLETE"),(tests,"test_12_overlap_and_authority")],
      "CIPHER":[(source,"CHILD_PLAN_MISMATCH"),(source,"ADMITTED_CHILD_PIN_MISMATCH"),(tests,"test_05_invalid_pins_no_reservation")],
      "LEDGER":[(source,"SUCCESSOR_RECEIPT_MISMATCH"),(source,"SUCCESSOR_CHANGED_DURING_AUDIT"),(tests,"test_11_detached_restart_and_live_distinction")],
      "CAPSTONE":[(source,'"reservation_release_authorized":False'),(source,'"execution_authorized":False'),(source,'"nonce_reset_authorized":False')],
      "ADVERSARY":[(tests,"test_03_valid_competing_branch_blocked"),(tests,"test_08_interrupted_completion_blocks"),(tests,"test_09_stored_tamper_blocks")],
      "VERITY":[(wf,'test "$total" -eq 1358'),(wf,"macos-15-intel, macos-15, ubuntu-latest, windows-latest"),(demo,"assert len(claims)==8"),(wf,"windows-evidence-aggregate:"),(wf,"assert len(all_rows)==len(set(all_rows))==63"),(wf,"assert actual==claims")],
      "GUARDIAN":[(source,'"production":"NOT_AUTHORIZED"'),(source,'"distributed_exclusivity":"NOT_PROVEN"'),(source,'"global_antirollback":"NOT_PROVEN"')]
    }
    passed=[]
    for text,clause in checks[a.role]:
        need(clause in text,"CLAUSE_MISSING:"+clause)
        passed.append(clause)
    if a.role=="FERRUM":
        tree=ast.parse(source)
        calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)]
        need(not any(n.func.attr in ("unlink","rmdir","rmtree","remove","rename","replace","execute","reserve","consume","Popen","run","write_bytes","write_text","admit","accept","issue") for n in calls),"NO_RESET_OR_NATIVE_EXECUTION")
        audit=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="audit")
        need(not any(isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr in ("mkdir","safe_write") for n in ast.walk(audit)),"AUDIT_NO_DIRECT_MUTATION")
        admit=source[source.index("def admit("):source.index("def audit(")]
        need(admit.index("record=checked(")<admit.index("folder.mkdir(")<admit.index('portable.safe_write(folder/"START.json"'),"VERIFY_BEFORE_EXCLUSIVE_CLAIM")
        passed.append("EXCLUSIVE_OUTPUT_NO_RESET_READONLY_AUDIT")
    if a.role=="ADVERSARY":
        need(sum(isinstance(n,ast.FunctionDef) and n.name.startswith("test_") for n in ast.walk(ast.parse(tests)))==12,"TEST_COUNT")
        passed.append("TWELVE_TESTS")
    if a.role=="GUARDIAN":
        for action in ("CERTIFIED_RESEARCH","NATIVE_ADMISSION","PRODUCTION"):
            need(guardian.deny_transition(action)["TRANSITION"]=="BLOCK","PRIVILEGED_TRANSITION")
        passed.append("THREE_PRIVILEGED_TRANSITIONS_BLOCKED")
    head=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    receipt={"role":a.role,"source_sha":head,"parent_exact_sha":PARENT,
        "review_mode":"DETERMINISTIC_MACHINE_NOT_INDEPENDENT_AGENT",
        "checks":passed,"status":"PASS_WITH_CONTROLS_RESEARCH_ONLY",
        "formal_bureau_certification":"NOT_CERTIFIED","production":"NOT_AUTHORIZED"}
    a.proof_dir.mkdir(parents=True,exist_ok=True)
    (a.proof_dir/("APP061_MACHINE_"+a.role+".json")).write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(receipt,sort_keys=True))

if __name__=="__main__":
    main()
