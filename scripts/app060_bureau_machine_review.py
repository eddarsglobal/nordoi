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
PARENT="a509fa91f7558370460bc40c0b30db7f88000804"
APP=ROOT/"examples/apps/app060_authenticated_contradiction_journal_seal"
GATE=ROOT/"governance/NORDOI_APP060_AUTHENTICATED_CONTRADICTION_JOURNAL_SEAL_V1.json"

def need(v,code):
    if not v: raise ValueError(code)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--role",required=True,choices=guardian.ROLE_IDS)
    p.add_argument("--proof-dir",required=True,type=Path)
    a=p.parse_args()
    source=(APP/"seal_app060.py").read_text("utf-8")
    tests=(APP/"test_app060.py").read_text("utf-8")
    demo=(APP/"demo_app060.py").read_text("utf-8")
    wf=(ROOT/".github/workflows/nordoi_app060_authenticated_contradiction_journal_seal.yml").read_text("utf-8")
    g=json.loads(GATE.read_text("utf-8"))
    historical=guardian.audit(ROOT)
    current=research.audit(ROOT)
    need(historical["REVIEWS_SUBMITTED"]==0 and historical["BUREAU_CERTIFICATION"]=="PENDING"
         and historical["R6G"]=="LOCKED_BY_SEQUENCE"
         and current["APP_BUREAU_FORMAL_CERTIFICATION"]=="NOT_CERTIFIED","GUARDIAN_CONTRADICTION")
    need(g["parent_exact_sha"]==PARENT and g["total_tests_per_os"]==1346
         and g["new_tests_per_os"]==12 and g["prior_app_regressions_per_os"]==1334
         and g["total_expected_four_os_tests"]==5384 and g["demo_assertions_per_os"]==8
         and g["native_admission_gates_unmet"]==12 and g["production"]=="NOT_AUTHORIZED"
         and g["formal_bureau_certification"]=="NOT_CERTIFIED","GATE_CONTRADICTION")
    changed=set(subprocess.check_output(["git","diff","--name-only",PARENT,"HEAD"],cwd=ROOT,text=True).splitlines())
    allowed={"RoadMap_APP060.md", "governance/NORDOI_APP060_AUTHENTICATED_CONTRADICTION_JOURNAL_SEAL_V1.json", ".github/workflows/nordoi_app060_authenticated_contradiction_journal_seal.yml", ".github/workflows/nordoi_app060_bureau_machine.yml", "scripts/app060_bureau_machine_review.py", "examples/apps/app060_authenticated_contradiction_journal_seal/seal_app060.py", "examples/apps/app060_authenticated_contradiction_journal_seal/test_app060.py", "examples/apps/app060_authenticated_contradiction_journal_seal/demo_app060.py"}
    need(changed==allowed,"HISTORICAL_OR_UNEXPECTED_CHANGE")
    checks={
      "ATLAS":[(source,"conflict_app059 as prior"),(source,"prior.stored(root/ident"),(tests,"test_01_real_seal_and_audit")],
      "FERRUM":[(source,"portable.safe_write(dest,raw)"),(tests,"test_08_exclusive_output_and_overlap"),(wf,"cargo build --offline --bin nordoi")],
      "BOUNDARY":[(source,"ENTRY_JOURNAL_SCOPE_MISMATCH"),(source,"JOURNAL_INVENTORY_MISMATCH"),(tests,"test_07_invalid_expectation_no_publication")],
      "CIPHER":[(source,"EXTERNAL_PIN_MISMATCH"),(source,"NONCANONICAL_DOCUMENT"),(tests,"test_05_tampered_proof_blocked")],
      "LEDGER":[(source,"NOT_STRICT_APPEND_ONLY"),(source,"SEAL_LINK_MISMATCH"),(tests,"test_10_wrong_link_or_mutated_member")],
      "CAPSTONE":[(source,'"reservation_release_authorized":False'),(source,'"execution_authorized":False'),(source,'"nonce_reset_authorized":False')],
      "ADVERSARY":[(tests,"test_03_deleted_conflict_blocked"),(tests,"test_04_unexpected_addition_blocked"),(tests,"test_09_removal_or_no_growth_cannot_extend")],
      "VERITY":[(wf,'test "$total" -eq 1346'),(wf,"macos-15-intel, macos-15, ubuntu-latest, windows-latest"),(demo,"assert len(claims)==8"),(wf,"windows-evidence-aggregate:"),(wf,"assert len(all_rows)==len(set(all_rows))==62"),(wf,"assert actual==claims")],
      "GUARDIAN":[(source,'"production":"NOT_AUTHORIZED"'),(source,'"independent_completeness":"NOT_PROVEN"'),(source,'"global_antirollback":"NOT_PROVEN"')]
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
        seal=source[source.index("def seal("):source.index("def audit(")]
        need(seal.index("members=inventory(")<seal.index("portable.safe_write(dest,raw)"),"VERIFY_BEFORE_PUBLICATION")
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
    (a.proof_dir/("APP060_MACHINE_"+a.role+".json")).write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(receipt,sort_keys=True))

if __name__=="__main__":
    main()
