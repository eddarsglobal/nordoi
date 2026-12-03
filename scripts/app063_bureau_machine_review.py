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
PARENT="e0c7a8120ea89b9c2a54f4129aba9e6934a87d3f"
APP=ROOT/"examples/apps/app063_portable_authenticated_contradiction_seal_chain_archive"
GATE=ROOT/"governance/NORDOI_APP063_PORTABLE_AUTHENTICATED_CONTRADICTION_SEAL_CHAIN_ARCHIVE_V1.json"

def need(v,code):
    if not v: raise ValueError(code)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--role",required=True,choices=guardian.ROLE_IDS)
    p.add_argument("--proof-dir",required=True,type=Path)
    a=p.parse_args()
    source=(APP/"archive_app063.py").read_text("utf-8")
    tests=(APP/"test_app063.py").read_text("utf-8")
    demo=(APP/"demo_app063.py").read_text("utf-8")
    wf=(ROOT/".github/workflows/nordoi_app063_portable_authenticated_contradiction_seal_chain_archive.yml").read_text("utf-8")
    g=json.loads(GATE.read_text("utf-8"))
    historical=guardian.audit(ROOT)
    current=research.audit(ROOT)
    need(historical["REVIEWS_SUBMITTED"]==0 and historical["BUREAU_CERTIFICATION"]=="PENDING"
         and historical["R6G"]=="LOCKED_BY_SEQUENCE"
         and current["APP_BUREAU_FORMAL_CERTIFICATION"]=="NOT_CERTIFIED","GUARDIAN_CONTRADICTION")
    need(g["parent_exact_sha"]==PARENT and g["total_tests_per_os"]==1382
         and g["new_tests_per_os"]==12 and g["prior_app_regressions_per_os"]==1370
         and g["total_expected_four_os_tests"]==5528 and g["demo_assertions_per_os"]==8
         and g["native_admission_gates_unmet"]==12 and g["production"]=="NOT_AUTHORIZED"
         and g["formal_bureau_certification"]=="NOT_CERTIFIED","GATE_CONTRADICTION")
    changed=set(subprocess.check_output(["git","diff","--name-only",PARENT,"HEAD"],cwd=ROOT,text=True).splitlines())
    allowed=set(["examples/apps/app063_portable_authenticated_contradiction_seal_chain_archive/archive_app063.py","examples/apps/app063_portable_authenticated_contradiction_seal_chain_archive/test_app063.py","examples/apps/app063_portable_authenticated_contradiction_seal_chain_archive/demo_app063.py","RoadMap_APP063.md","governance/NORDOI_APP063_PORTABLE_AUTHENTICATED_CONTRADICTION_SEAL_CHAIN_ARCHIVE_V1.json",".github/workflows/nordoi_app063_portable_authenticated_contradiction_seal_chain_archive.yml",".github/workflows/nordoi_app063_bureau_machine.yml","scripts/app063_bureau_machine_review.py"])
    allowed.update(["governance/ci/NORDOI_APP062_TIMING_PROFILE_V1.json","scripts/app_ci_timing_partition.py","docs/APP063_CI_WEIGHTED_PARTITION_CANDIDATE.md"])
    need(changed==allowed,"HISTORICAL_OR_UNEXPECTED_CHANGE")
    need(g["suites_per_os"]==65 and g["max_chain_transitions"]==64 and g["max_decoded_bytes"]==16777216 and g["max_archive_bytes"]==25165824,"GATE_SCOPE")
    adoption=json.loads((ROOT/".agentique-ai/ADOPTION.json").read_text("utf-8"))
    need(adoption["master"]["commit_sha"]=="167b667073d825695f889a9fb51a3de57e30ac21" and adoption["master"]["read_only"] is True,"MASTER_IDENTITY_MISMATCH")
    need(adoption["repository_instance"]["last_included_update"]=="UPDATE-0001","UPDATE_ID_MISMATCH")
    checks={
      "ATLAS": [(source,"prior.audit(successor,plan_file"),(source,"replay(doc,plan_pin"),(tests,"test_01_real_two_transition_archive")],
      "FERRUM": [(source,"portable.safe_write(dest,raw)"),(tests,"test_11_no_overwrite_or_registry_overlap"),(wf,"cargo build --offline --bin nordoi")],
      "BOUNDARY": [(source,"MAX_BYTES=16*1024*1024"),(source,"set(group)==set(LIMITS)"),(tests,"test_07_path_traversal_and_extra_members")],
      "CIPHER": [(source,"ARCHIVE_PIN_MISMATCH"),(source,"ARCHIVE_BASE64_INVALID"),(tests,"test_06_tampered_decision_rejected_even_repinned")],
      "LEDGER": [(source,"SOURCE_CHAIN_CHANGED"),(source,"ARCHIVE_REPLAY_MISMATCH"),(tests,"test_03_deterministic_archive")],
      "CAPSTONE": [(source,'"reservation_release_authorized":False'),(source,'"execution_authorized":False'),(source,'"nonce_reset_authorized":False')],
      "ADVERSARY": [(tests,"test_05_missing_decision_or_member"),(tests,"test_08_invalid_base64_and_noncanonical_json"),(tests,"test_10_invalid_source_no_publication")],
      "VERITY": [(wf,'test "$total" -eq 1382'),(wf,"macos-15-intel, macos-15, ubuntu-latest, windows-latest"),(demo,"assert len(claims)==8")],
      "GUARDIAN": [(source,'"production":"NOT_AUTHORIZED"'),(source,'"global_antirollback":"NOT_PROVEN"'),(source,'"historical_live_replay":"NOT_ATTESTED"')]
    }
    passed=[]
    for text,clause in checks[a.role]:
        need(clause in text,"CLAUSE_MISSING:"+clause)
        passed.append(clause)
    if a.role=="VERITY":
        from scripts.app_ci_timing_partition import partition,read_manifest
        rows=read_manifest(ROOT/".github/workflows/nordoi_app063_portable_authenticated_contradiction_seal_chain_archive.yml")
        profile=json.loads((ROOT/"governance/ci/NORDOI_APP062_TIMING_PROFILE_V1.json").read_text("utf-8"))
        need(len(rows)==65 and sum(int(r.rsplit("|",1)[1]) for r in rows)==1382,"MANIFEST")
        for os_name,count in (("windows-latest",4),("macos-15-intel",3),("macos-15",1),("ubuntu-latest",1)):
            bins=partition(rows,profile,os_name,count)
            need(sorted(i for b in bins for i in b)==list(range(1,66)),"EXACT_PARTITION")
            need(bins==partition(rows,profile,os_name,count),"NONDETERMINISTIC_PARTITION")
        passed.append("FOUR_EXACT_DETERMINISTIC_PARTITIONS")
    if a.role=="FERRUM":
        tree=ast.parse(source)
        calls=[n for n in ast.walk(tree) if isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute)]
        need(not any(n.func.attr in ("unlink","rmdir","rmtree","remove","rename","replace","execute","reserve","consume","Popen","run","accept","register","preserve","write_bytes","write_text","issue","admit") for n in calls),"NO_REGISTRY_MUTATION_OR_NATIVE_EXECUTION")
        verify=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="verify")
        need(not any(isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr in ("safe_write","mkdir") for n in ast.walk(verify)),"VERIFY_NO_DIRECT_MUTATION")
        need("portable.safe_write(dest,raw)" in source and "TemporaryDirectory" in source,"EXCLUSIVE_PUBLICATION_TEMP_REPLAY")
        passed.append("EXCLUSIVE_ARCHIVE_PUBLICATION_AND_ISOLATED_REPLAY")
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
    (a.proof_dir/("APP063_MACHINE_"+a.role+".json")).write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(receipt,sort_keys=True))

if __name__=="__main__":
    main()
