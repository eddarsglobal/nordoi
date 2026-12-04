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
PARENT="34d0ad37b8ecaf0893b84b1f5ec9e495ca74a46c"
ENTRY="5e463619a88c53f4a0edde9d210b18613afe538d"
APP=ROOT/"examples/apps/app065_exclusive_signed_contradiction_archive_admission"
GATE=ROOT/"governance/NORDOI_APP065_EXCLUSIVE_SIGNED_CONTRADICTION_ARCHIVE_ADMISSION_V1.json"

def need(v,code):
    if not v: raise ValueError(code)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--role",required=True,choices=guardian.ROLE_IDS)
    p.add_argument("--proof-dir",required=True,type=Path)
    a=p.parse_args()
    source=(APP/"admission_app065.py").read_text("utf-8")
    tests=(APP/"test_app065.py").read_text("utf-8")
    demo=(APP/"demo_app065.py").read_text("utf-8")
    wf=(ROOT/".github/workflows/nordoi_app065_exclusive_signed_contradiction_archive_admission.yml").read_text("utf-8")
    g=json.loads(GATE.read_text("utf-8"))
    historical=guardian.audit(ROOT)
    current=research.audit(ROOT)
    need(historical["REVIEWS_SUBMITTED"]==0 and historical["BUREAU_CERTIFICATION"]=="PENDING"
         and historical["R6G"]=="LOCKED_BY_SEQUENCE"
         and current["APP_BUREAU_FORMAL_CERTIFICATION"]=="NOT_CERTIFIED","GUARDIAN_CONTRADICTION")
    need(g["parent_exact_sha"]==PARENT and g["total_tests_per_os"]==1406
         and g["new_tests_per_os"]==12 and g["prior_app_regressions_per_os"]==1394
         and g["total_expected_four_os_tests"]==5624 and g["demo_assertions_per_os"]==8
         and g["native_admission_gates_unmet"]==12 and g["production"]=="NOT_AUTHORIZED"
         and g["formal_bureau_certification"]=="NOT_CERTIFIED","GATE_CONTRADICTION")
    need(g["adoption_entry_sha"]==ENTRY,"ADOPTION_ENTRY")
    need(subprocess.check_output(["git","rev-parse",ENTRY+"^"],cwd=ROOT,text=True).strip()==PARENT,"ENTRY_PARENT")
    entry_changed=set(subprocess.check_output(["git","diff","--name-only",PARENT,ENTRY],cwd=ROOT,text=True).splitlines())
    need(entry_changed==set([".agentique-ai/ADOPTION.json",".agentique-ai/AI_CODING.md",".agentique-ai/AI_OPTIMIZATION.md",".agentique-ai/AI_REASONING.md",".agentique-ai/AI_SPEC.md",".agentique-ai/UPDATE.md","AGENTS.md","PROJECT.md"]),"ENTRY_SCOPE")
    need(subprocess.check_output(["git","rev-parse","HEAD^"],cwd=ROOT,text=True).strip()==ENTRY,"IMMEDIATE_PARENT")
    changed=set(subprocess.check_output(["git","diff","--name-only",ENTRY,"HEAD"],cwd=ROOT,text=True).splitlines())
    need(changed==set(["examples/apps/app065_exclusive_signed_contradiction_archive_admission/admission_app065.py","examples/apps/app065_exclusive_signed_contradiction_archive_admission/test_app065.py","examples/apps/app065_exclusive_signed_contradiction_archive_admission/demo_app065.py",".github/workflows/nordoi_app065_exclusive_signed_contradiction_archive_admission.yml",".github/workflows/nordoi_app065_bureau_machine.yml","scripts/app065_bureau_machine_review.py","governance/NORDOI_APP065_EXCLUSIVE_SIGNED_CONTRADICTION_ARCHIVE_ADMISSION_V1.json","RoadMap_APP065.md"]),"HISTORICAL_OR_UNEXPECTED_CHANGE")
    adoption=json.loads((ROOT/".agentique-ai/ADOPTION.json").read_text("utf-8"))
    need(adoption["master"]["commit_sha"]=="448fd1ded1616ada4ce6e6fbc1682b5bd9b30e8e" and adoption["master"]["read_only"] is True,"MASTER_IDENTITY_MISMATCH")
    need(adoption["repository_instance"]["last_included_update"]=="UPDATE-0002","UPDATE_ID_MISMATCH")
    need(g["suites_per_os"]==67 and g["ci_physical_jobs"]==29 and g["ci_logical_controls"]==22,"GATE_SCOPE")
    checks={
      "ATLAS": [(source,"prior.verify(archive,statement,signature,public_key"),(source,"SIGNED_AUTHENTICATED_CONTRADICTION_CHAIN_ARCHIVE_VERIFIED"),(tests,"test_01_real_acceptance_and_audit")],
      "FERRUM": [(source,"consumed.mkdir(mode=0o700)"),(tests,"test_03_two_real_competing_receivers"),(wf,"cargo build --offline --bin nordoi")],
      "BOUNDARY": [(source,"CHALLENGE_INPUT_OVERLAP"),(source,"MAX_RECORD=16384"),(tests,"test_05_unissued_nonce_refused")],
      "CIPHER": [(source,"secrets.token_hex(32)"),(source,"prior.expected(**trust)"),(tests,"test_04_wrong_signature_does_not_consume")],
      "LEDGER": [(source,"CONSUMPTION_RECEIPT_MISMATCH"),(source,"CONSUMPTION_CHANGED_DURING_AUDIT"),(tests,"test_11_readonly_restart_audit")],
      "CAPSTONE": [(source,'"reservation_release_authorized":False'),(source,'"execution_authorized":False'),(source,'"nonce_reset_authorized":False')],
      "ADVERSARY": [(tests,"test_07_incomplete_marker_permanent"),(tests,"test_08_interrupted_publication_permanent"),(tests,"test_09_tampered_receipt_refused")],
      "VERITY": [(wf,'test "$total" -eq 1406'),(wf,"macos-15-intel, macos-15, ubuntu-latest, windows-latest"),(demo,"assert len(claims)==8")],
      "GUARDIAN": [(source,'"production":"NOT_AUTHORIZED"'),(source,'"global_antirollback":"NOT_PROVEN"'),(source,'"historical_live_replay":"NOT_ATTESTED"')]
    }
    passed=[]
    for text,clause in checks[a.role]:
        need(clause in text,"CLAUSE_MISSING:"+clause)
        passed.append(clause)
    if a.role=="VERITY":
        from scripts.app_ci_timing_partition import partition,read_manifest
        rows=read_manifest(ROOT/".github/workflows/nordoi_app065_exclusive_signed_contradiction_archive_admission.yml")
        prior_rows=read_manifest(ROOT/".github/workflows/nordoi_app064_signed_portable_authenticated_contradiction_seal_chain_archive.yml")
        profile=json.loads((ROOT/"governance/ci/NORDOI_APP062_TIMING_PROFILE_V1.json").read_text("utf-8"))
        need(len(rows)==67 and sum(int(r.rsplit("|",1)[1]) for r in rows)==1406 and rows[1:]==prior_rows,"MANIFEST")
        for os_name,count in (("windows-latest",4),("macos-15-intel",3),("macos-15",1),("ubuntu-latest",1)):
            bins=partition(rows,profile,os_name,count)
            need(sorted(i for b in bins for i in b)==list(range(1,68)),"EXACT_PARTITION")
            need(bins==partition(rows,profile,os_name,count),"NONDETERMINISTIC_PARTITION")
        passed.append("FOUR_EXACT_DETERMINISTIC_PARTITIONS")
    if a.role=="FERRUM":
        tree=ast.parse(source)
        calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)]
        need(not any(n.func.attr in ("unlink","rmdir","rmtree","remove","rename","replace","execute","reserve","consume","Popen","run","register","preserve","write_bytes","write_text","admit") for n in calls),"NO_RESET_OR_NATIVE_EXECUTION")
        audit=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="audit")
        need(not any(isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr in ("mkdir","safe_write") for n in ast.walk(audit)),"AUDIT_NO_DIRECT_MUTATION")
        need(source.index("verified=prior.verify(")<source.index("consumed.mkdir(")<source.index('portable.safe_write(consumed/"START.json"'),"AUTHENTICATE_BEFORE_EXCLUSIVE_CLAIM")
        passed.append("EXCLUSIVE_CLAIM_NO_RESET_READONLY_AUDIT")
    if a.role=="ADVERSARY":
        need(sum(isinstance(n,ast.FunctionDef) and n.name.startswith("test_") for n in ast.walk(ast.parse(tests)))==12,"TEST_COUNT")
        passed.append("TWELVE_TESTS")
    if a.role=="GUARDIAN":
        for action in ("CERTIFIED_RESEARCH","NATIVE_ADMISSION","PRODUCTION"):
            need(guardian.deny_transition(action)["TRANSITION"]=="BLOCK","PRIVILEGED_TRANSITION")
        passed.append("THREE_PRIVILEGED_TRANSITIONS_BLOCKED")
    head=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip()
    receipt={"role":a.role,"source_sha":head,"parent_exact_sha":PARENT,"adoption_entry_sha":ENTRY,
        "review_mode":"DETERMINISTIC_MACHINE_NOT_INDEPENDENT_AGENT",
        "checks":passed,"status":"PASS_WITH_CONTROLS_RESEARCH_ONLY",
        "formal_bureau_certification":"NOT_CERTIFIED","production":"NOT_AUTHORIZED"}
    a.proof_dir.mkdir(parents=True,exist_ok=True)
    (a.proof_dir/("APP065_MACHINE_"+a.role+".json")).write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(receipt,sort_keys=True))

if __name__=="__main__":
    main()
