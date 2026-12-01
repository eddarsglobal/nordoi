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
PARENT="60a67f7f42193526b940209ed34211ec90e4062a"
APP=ROOT/"examples/apps/app059_authenticated_admission_contradiction_journal"
GATE=ROOT/"governance/NORDOI_APP059_AUTHENTICATED_ADMISSION_CONTRADICTION_JOURNAL_V1.json"

def need(v,code):
    if not v: raise ValueError(code)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--role",required=True,choices=guardian.ROLE_IDS)
    p.add_argument("--proof-dir",required=True,type=Path)
    a=p.parse_args()
    source=(APP/"conflict_app059.py").read_text("utf-8")
    tests=(APP/"test_app059.py").read_text("utf-8")
    demo=(APP/"demo_app059.py").read_text("utf-8")
    wf=(ROOT/".github/workflows/nordoi_app059_authenticated_admission_contradiction_journal.yml").read_text("utf-8")
    g=json.loads(GATE.read_text("utf-8"))
    historical=guardian.audit(ROOT)
    current=research.audit(ROOT)
    need(historical["REVIEWS_SUBMITTED"]==0 and historical["BUREAU_CERTIFICATION"]=="PENDING"
         and historical["R6G"]=="LOCKED_BY_SEQUENCE"
         and current["APP_BUREAU_FORMAL_CERTIFICATION"]=="NOT_CERTIFIED","GUARDIAN_CONTRADICTION")
    need(g["parent_exact_sha"]==PARENT and g["total_tests_per_os"]==1334
         and g["new_tests_per_os"]==12 and g["prior_app_regressions_per_os"]==1322
         and g["total_expected_four_os_tests"]==5336 and g["demo_assertions_per_os"]==8
         and g["native_admission_gates_unmet"]==12 and g["production"]=="NOT_AUTHORIZED"
         and g["formal_bureau_certification"]=="NOT_CERTIFIED","GATE_CONTRADICTION")
    changed=set(subprocess.check_output(["git","diff","--name-only",PARENT,"HEAD"],cwd=ROOT,text=True).splitlines())
    allowed={"RoadMap_APP059.md", "governance/NORDOI_APP059_AUTHENTICATED_ADMISSION_CONTRADICTION_JOURNAL_V1.json", ".github/workflows/nordoi_app059_authenticated_admission_contradiction_journal.yml", ".github/workflows/nordoi_app059_bureau_machine.yml", "scripts/app059_bureau_machine_review.py", "examples/apps/app059_authenticated_admission_contradiction_journal/conflict_app059.py", "examples/apps/app059_authenticated_admission_contradiction_journal/test_app059.py", "examples/apps/app059_authenticated_admission_contradiction_journal/demo_app059.py"}
    need(changed==allowed,"HISTORICAL_OR_UNEXPECTED_CHANGE")
    checks={
      "ATLAS":[(source,"sender_app058 as prior"),(source,"prior.verify_bytes(first"),(source,"prior.verify_bytes(other"),(tests,"test_01_real_conflict_preserved")],
      "FERRUM":[(source,"folder.mkdir(mode=0o700)"),(tests,"test_09_competing_processes_one_winner"),(wf,"cargo build --offline --bin nordoi")],
      "BOUNDARY":[(source,"JOURNAL_ROOT_OVERLAP"),(source,"CONFLICT_MEMBER_SET_MISMATCH"),(tests,"test_12_scope_and_overlap")],
      "CIPHER":[(source,"ORIGINAL_RECORD_PIN_MISMATCH"),(source,"CONFLICT_ACK_PIN_MISMATCH"),(tests,"test_04_invalid_signature_no_entry")],
      "LEDGER":[(source,"CONFLICT_COMPLETION_MISMATCH"),(source,"CONFLICT_CHANGED_DURING_AUDIT"),(tests,"test_11_detached_readonly_restart")],
      "CAPSTONE":[(source,'"reservation_release_authorized":False'),(source,'"execution_authorized":False'),(source,'"nonce_reset_authorized":False')],
      "ADVERSARY":[(tests,"test_08_interrupted_complete_blocks"),(tests,"test_10_tampering_either_proof_blocks"),(tests,"test_03_same_declaration_not_conflict")],
      "VERITY":[(wf,'test "$total" -eq 1334'),(wf,"macos-15-intel, macos-15, ubuntu-latest, windows-latest"),(demo,"assert len(claims)==8")],
      "GUARDIAN":[(source,'"production":"NOT_AUTHORIZED"'),(source,'"journal_completeness":"NOT_PROVEN"'),(source,'"global_antirollback":"NOT_PROVEN"')]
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
        preserve=source[source.index("def preserve("):source.index("def audit(")]
        need(preserve.index("expected=prove(")<preserve.index("folder.mkdir(")<preserve.index('portable.safe_write(folder/"START.json"'),"AUTHENTICATE_BEFORE_EXCLUSIVE_CLAIM")
        passed.append("EXCLUSIVE_CLAIM_NO_RESET_READONLY_AUDIT")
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
    (a.proof_dir/("APP059_MACHINE_"+a.role+".json")).write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(receipt,sort_keys=True))

if __name__=="__main__":
    main()
