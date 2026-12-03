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
PARENT="d9385577d4e5c7ee4fc967881a01b0e2045d8596"
APP=ROOT/"examples/apps/app062_verified_authenticated_contradiction_seal_chain"
GATE=ROOT/"governance/NORDOI_APP062_VERIFIED_AUTHENTICATED_CONTRADICTION_SEAL_CHAIN_V1.json"

def need(v,code):
    if not v: raise ValueError(code)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--role",required=True,choices=guardian.ROLE_IDS)
    p.add_argument("--proof-dir",required=True,type=Path)
    a=p.parse_args()
    source=(APP/"chain_app062.py").read_text("utf-8")
    tests=(APP/"test_app062.py").read_text("utf-8")
    demo=(APP/"demo_app062.py").read_text("utf-8")
    wf=(ROOT/".github/workflows/nordoi_app062_verified_authenticated_contradiction_seal_chain.yml").read_text("utf-8")
    g=json.loads(GATE.read_text("utf-8"))
    historical=guardian.audit(ROOT)
    current=research.audit(ROOT)
    need(historical["REVIEWS_SUBMITTED"]==0 and historical["BUREAU_CERTIFICATION"]=="PENDING"
         and historical["R6G"]=="LOCKED_BY_SEQUENCE"
         and current["APP_BUREAU_FORMAL_CERTIFICATION"]=="NOT_CERTIFIED","GUARDIAN_CONTRADICTION")
    need(g["parent_exact_sha"]==PARENT and g["total_tests_per_os"]==1370
         and g["new_tests_per_os"]==12 and g["prior_app_regressions_per_os"]==1358
         and g["total_expected_four_os_tests"]==5480 and g["demo_assertions_per_os"]==8
         and g["native_admission_gates_unmet"]==12 and g["production"]=="NOT_AUTHORIZED"
         and g["formal_bureau_certification"]=="NOT_CERTIFIED","GATE_CONTRADICTION")
    changed=set(subprocess.check_output(["git","diff","--name-only",PARENT,"HEAD"],cwd=ROOT,text=True).splitlines())
    allowed=set(["examples/apps/app062_verified_authenticated_contradiction_seal_chain/chain_app062.py","examples/apps/app062_verified_authenticated_contradiction_seal_chain/test_app062.py","examples/apps/app062_verified_authenticated_contradiction_seal_chain/demo_app062.py","RoadMap_APP062.md","governance/NORDOI_APP062_VERIFIED_AUTHENTICATED_CONTRADICTION_SEAL_CHAIN_V1.json",".github/workflows/nordoi_app062_verified_authenticated_contradiction_seal_chain.yml",".github/workflows/nordoi_app062_bureau_machine.yml","scripts/app062_bureau_machine_review.py"])
    need(changed==allowed,"HISTORICAL_OR_UNEXPECTED_CHANGE")
    need(g["suites_per_os"]==64 and g["max_chain_transitions"]==64,"GATE_SCOPE")
    adoption=json.loads((ROOT/".agentique-ai/ADOPTION.json").read_text("utf-8"))
    need(adoption["master"]["commit_sha"]=="167b667073d825695f889a9fb51a3de57e30ac21" and adoption["master"]["read_only"] is True,"MASTER_IDENTITY_MISMATCH")
    need(adoption["repository_instance"]["last_included_update"]=="UPDATE-0001","UPDATE_ID_MISMATCH")
    checks={
      "ATLAS": [(source,"prior.stored(folder"),(source,"prior.prior.load_seal("),(tests,"test_01_real_two_step_chain")],
      "FERRUM": [(source,"snapshot(root/parent)==before"),(tests,"test_11_restart_readonly"),(wf,"cargo build --offline --bin nordoi")],
      "BOUNDARY": [(source,"MAX_STEPS=64"),(source,"prior.prior.prior.separate(root,live)"),(tests,"test_12_scope_and_overlap")],
      "CIPHER": [(source,"CHAIN_PLAN_PIN_MISMATCH"),(source,"CHAIN_DECISION_PIN_MISMATCH"),(tests,"test_08_external_decision_pin_rejected")],
      "LEDGER": [(source,"CHAIN_SEQUENCE_MISMATCH"),(source,"CHAIN_SEAL_CONTINUITY_MISMATCH"),(tests,"test_09_truncated_chain_not_expected_head")],
      "CAPSTONE": [(source,'"reservation_release_authorized":False'),(source,'"execution_authorized":False'),(source,'"nonce_reset_authorized":False')],
      "ADVERSARY": [(tests,"test_03_missing_decision"),(tests,"test_05_cycle_rejected"),(tests,"test_07_stored_member_tamper")],
      "VERITY": [(wf,'test "$total" -eq 1370'),(wf,"macos-15-intel, macos-15, ubuntu-latest, windows-latest"),(demo,"assert len(claims)==8")],
      "GUARDIAN": [(source,'"production":"NOT_AUTHORIZED"'),(source,'"global_antirollback":"NOT_PROVEN"'),(source,'"historical_live_replay":"NOT_ATTESTED"')]
    }
    passed=[]
    for text,clause in checks[a.role]:
        need(clause in text,"CLAUSE_MISSING:"+clause)
        passed.append(clause)
    if a.role=="FERRUM":
        tree=ast.parse(source)
        calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)]
        need(not any(n.func.attr in ("unlink","rmdir","rmtree","remove","rename","replace","execute","reserve","consume","Popen","run","accept","register","preserve","write_bytes","write_text","issue","mkdir","safe_write","admit") for n in calls),"NO_REGISTRY_MUTATION_OR_NATIVE_EXECUTION")
        need("prior.stored(folder" in source and "snapshot(root/parent)==before" in source,"READONLY_REPLAY_AND_RECHECK")
        passed.append("READONLY_CHAIN_REPLAY")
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
    (a.proof_dir/("APP062_MACHINE_"+a.role+".json")).write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(receipt,sort_keys=True))

if __name__=="__main__":
    main()
