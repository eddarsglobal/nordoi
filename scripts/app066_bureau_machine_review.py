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
PARENT="1e2731953c106acd258775368c6e92fad8e73cc0"
ENTRY="5e463619a88c53f4a0edde9d210b18613afe538d"
APP=ROOT/"examples/apps/app066_portable_exclusive_contradiction_archive_admission_evidence"
GATE=ROOT/"governance/NORDOI_APP066_PORTABLE_EXCLUSIVE_CONTRADICTION_ARCHIVE_ADMISSION_EVIDENCE_V1.json"

def need(v,code):
    if not v: raise ValueError(code)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--role",required=True,choices=guardian.ROLE_IDS)
    p.add_argument("--proof-dir",required=True,type=Path)
    a=p.parse_args()
    source=(APP/"evidence_app066.py").read_text("utf-8")
    tests=(APP/"test_app066.py").read_text("utf-8")
    demo=(APP/"demo_app066.py").read_text("utf-8")
    wf=(ROOT/".github/workflows/nordoi_app066_portable_exclusive_contradiction_archive_admission_evidence.yml").read_text("utf-8")
    g=json.loads(GATE.read_text("utf-8"))
    historical=guardian.audit(ROOT)
    current=research.audit(ROOT)
    need(historical["REVIEWS_SUBMITTED"]==0 and historical["BUREAU_CERTIFICATION"]=="PENDING"
         and historical["R6G"]=="LOCKED_BY_SEQUENCE"
         and current["APP_BUREAU_FORMAL_CERTIFICATION"]=="NOT_CERTIFIED","GUARDIAN_CONTRADICTION")
    need(g["parent_exact_sha"]==PARENT and g["total_tests_per_os"]==1418
         and g["new_tests_per_os"]==12 and g["prior_app_regressions_per_os"]==1406
         and g["total_expected_four_os_tests"]==5672 and g["demo_assertions_per_os"]==8
         and g["native_admission_gates_unmet"]==12 and g["production"]=="NOT_AUTHORIZED"
         and g["formal_bureau_certification"]=="NOT_CERTIFIED","GATE_CONTRADICTION")
    need(g["adoption_entry_sha"]==ENTRY,"ADOPTION_ENTRY")
    subprocess.run(["git","merge-base","--is-ancestor",ENTRY,PARENT],cwd=ROOT,check=True)
    need(subprocess.check_output(["git","rev-parse","HEAD^"],cwd=ROOT,text=True).strip()==PARENT,"IMMEDIATE_PARENT")
    changed=set(subprocess.check_output(["git","diff","--name-only",PARENT,"HEAD"],cwd=ROOT,text=True).splitlines())
    need(changed==set(["examples/apps/app066_portable_exclusive_contradiction_archive_admission_evidence/evidence_app066.py","examples/apps/app066_portable_exclusive_contradiction_archive_admission_evidence/test_app066.py","examples/apps/app066_portable_exclusive_contradiction_archive_admission_evidence/demo_app066.py",".github/workflows/nordoi_app066_portable_exclusive_contradiction_archive_admission_evidence.yml",".github/workflows/nordoi_app066_bureau_machine.yml","scripts/app066_bureau_machine_review.py","governance/NORDOI_APP066_PORTABLE_EXCLUSIVE_CONTRADICTION_ARCHIVE_ADMISSION_EVIDENCE_V1.json","RoadMap_APP066.md"]),"HISTORICAL_OR_UNEXPECTED_CHANGE")
    adoption=json.loads((ROOT/".agentique-ai/ADOPTION.json").read_text("utf-8"))
    need(adoption["master"]["commit_sha"]=="448fd1ded1616ada4ce6e6fbc1682b5bd9b30e8e" and adoption["master"]["read_only"] is True,"MASTER_IDENTITY_MISMATCH")
    need(adoption["repository_instance"]["last_included_update"]=="UPDATE-0002","UPDATE_ID_MISMATCH")
    need(g["suites_per_os"]==68 and g["ci_physical_jobs"]==29 and g["ci_logical_controls"]==22,"GATE_SCOPE")
    checks={
      "ATLAS": [(source,"prior.audit(challenges=challenges"),(source,"EXCLUSIVE_ARCHIVE_ACCEPTANCE_VERIFIED"),(tests,"test_01_real_acceptance_evidence")],
      "FERRUM": [(source,"portable.safe_write(dest,raw)"),(tests,"test_11_readonly_restart_no_overwrite"),(wf,"cargo build --offline --bin nordoi")],
      "BOUNDARY": [(source,"MAX_PACKAGE=40*1024*1024"),(source,"set(members)==set(LIMITS)"),(tests,"test_08_extra_member_path_refused")],
      "CIPHER": [(source,"ACCEPTANCE_RECEIPT_PIN_MISMATCH"),(source,"PACKAGE_BASE64_INVALID"),(tests,"test_07_signature_tamper_even_with_new_package_pin")],
      "LEDGER": [(source,"SOURCE_EVIDENCE_CHANGED"),(source,"ADMISSION_REPLAY_MISMATCH"),(tests,"test_03_deterministic_exact_members")],
      "CAPSTONE": [(source,'"reservation_release_authorized":False'),(source,'"execution_authorized":False'),(source,'"nonce_reset_authorized":False')],
      "ADVERSARY": [(tests,"test_04_unconsumed_or_incomplete_refused"),(tests,"test_06_receipt_tamper_even_with_new_package_pin"),(tests,"test_10_source_receipt_tamper_no_publication")],
      "VERITY": [(wf,'test "$total" -eq 1418'),(wf,"macos-15-intel, macos-15, ubuntu-latest, windows-latest"),(demo,"assert len(claims)==8")],
      "GUARDIAN": [(source,'"production":"NOT_AUTHORIZED"'),(source,'"independent_historical_acceptance":"NOT_PROVEN"'),(source,'"live_nonce_state":"NOT_VERIFIED"')]
    }
    passed=[]
    for text,clause in checks[a.role]:
        need(clause in text,"CLAUSE_MISSING:"+clause)
        passed.append(clause)
    if a.role=="VERITY":
        from scripts.app_ci_timing_partition import partition,read_manifest
        rows=read_manifest(ROOT/".github/workflows/nordoi_app066_portable_exclusive_contradiction_archive_admission_evidence.yml")
        prior_rows=read_manifest(ROOT/".github/workflows/nordoi_app065_exclusive_signed_contradiction_archive_admission.yml")
        profile=json.loads((ROOT/"governance/ci/NORDOI_APP062_TIMING_PROFILE_V1.json").read_text("utf-8"))
        need(len(rows)==68 and sum(int(r.rsplit("|",1)[1]) for r in rows)==1418 and rows[1:]==prior_rows,"MANIFEST")
        for os_name,count in (("windows-latest",4),("macos-15-intel",3),("macos-15",1),("ubuntu-latest",1)):
            bins=partition(rows,profile,os_name,count)
            need(sorted(i for b in bins for i in b)==list(range(1,69)),"EXACT_PARTITION")
            need(bins==partition(rows,profile,os_name,count),"NONDETERMINISTIC_PARTITION")
        passed.append("FOUR_EXACT_DETERMINISTIC_PARTITIONS")
    if a.role=="FERRUM":
        tree=ast.parse(source)
        calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)]
        need(not any(n.func.attr in ("unlink","rmdir","rmtree","remove","rename","replace","execute","reserve","consume","Popen","run","register","preserve","write_bytes","write_text","admit","accept","issue") for n in calls),"NO_LIVE_ADMISSION_RESET_OR_NATIVE_EXECUTION")
        verify=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="verify")
        need(not any(isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr in ("mkdir","safe_write") for n in ast.walk(verify)),"VERIFY_NO_DIRECT_MUTATION")
        need(source.index("rec=replay(files,receipt_pin,trust)")<source.index("portable.safe_write(dest,raw)") and "TemporaryDirectory" in source,"REPLAY_BEFORE_EXCLUSIVE_PUBLICATION")
        passed.append("DISPOSABLE_REPLAY_NO_LIVE_CONSUMPTION")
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
    (a.proof_dir/("APP066_MACHINE_"+a.role+".json")).write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(receipt,sort_keys=True))

if __name__=="__main__":
    main()
