"""Paired, same-engine, equivalent-work benchmark; no promised acceleration."""
import hashlib,json,os,statistics,subprocess,sys,tempfile,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
APPS=HERE.parent
sys.path.insert(0,str(APPS/"app007_pinned_replay"))
import verify_app007 as pinned
ENGINE=Path(os.environ["NORDOI_R4_ENGINE"])
SOURCE=APPS/"app003_integrated_quality/src"
FACADE=APPS/"app068_unified_runtime/agent_runtime.py"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def snapshot(p):return {str(x.relative_to(p)):sha(x) for x in p.rglob("*") if x.is_file()}
with tempfile.TemporaryDirectory(prefix="nordoi_r4_bench_") as tmp:
    base=Path(tmp);plan=base/"plan.json"
    plan.write_text(json.dumps({"schema":"NORDOI_AGENT_DAG_V1","nodes":[{"key_code":k,"depends_on":[],"gate":"always"} for k in [73,59,60,80]]}))
    ep=sha(ENGINE);sp=pinned.source_tree_sha256(SOURCE);pp=sha(plan)
    results={"legacy":[],"native":[]};pairs=[]
    for i in range(5):
        pair={}
        for mode in (("legacy","native") if i%2==0 else ("native","legacy")):
            root=base/f"{i}-{mode}";root.mkdir()
            cmd=[sys.executable,"-I","-B","-S",str(FACADE)]
            if mode=="native":cmd+=["--backend","native"]
            cmd+=["dag","--engine",str(ENGINE),"--source-root",str(SOURCE),"--expected-engine-sha256",ep,"--expected-source-sha256",sp,"--plan",str(plan),"--grant-output-dir",str(root)]
            if mode=="native":cmd+=["--expected-plan-sha256",pp]
            start=time.perf_counter_ns();p=subprocess.run(cmd,capture_output=True,timeout=180);elapsed=(time.perf_counter_ns()-start)/1e9
            if p.returncode!=0:raise RuntimeError((mode,p.returncode,p.stdout[-1000:],p.stderr[-1000:]))
            events=[json.loads(l) for l in p.stdout.splitlines()]
            assert len(events)==4 and all(e["status"]=="COMMITTED" for e in events)
            files=snapshot(root);assert len(files)==8
            results[mode].append(elapsed);pair[mode]=(events,files)
        assert pair["legacy"]==pair["native"],"NON_EQUIVALENT_WORK"
        pairs.append({"pair":i+1,"legacy_seconds":results["legacy"][-1],"native_seconds":results["native"][-1]})
    old=statistics.median(results["legacy"]);new=statistics.median(results["native"])
    print(json.dumps({"schema":"NORDOI_APP068_R4_BENCH_V1","engine_sha256":ep,"paired_trials":5,"jobs_per_run":4,"equivalent_events_and_files":"PASS","samples":pairs,"median_legacy_seconds":old,"median_native_seconds":new,"speed_ratio":old/new,"native_change_percent":100*(new/old-1),"scope":"same new engine, end-to-end facade, local sequential DAG, no general speed guarantee"},sort_keys=True))
