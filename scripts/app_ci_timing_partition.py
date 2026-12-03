#!/usr/bin/env python3
"""Deterministic, complete suite partition; timings only affect scheduling."""
import argparse
import json
from pathlib import Path
import re

PROFILE_SHA = "e0c7a8120ea89b9c2a54f4129aba9e6934a87d3f"
PROFILE_RUN = 47058605002
COUNTS = {"windows-latest": 4, "macos-15-intel": 3, "macos-15": 1, "ubuntu-latest": 1}

def require(condition, reason):
    if not condition:
        raise ValueError(reason)

def read_manifest(workflow):
    text = Path(workflow).read_text(encoding="utf-8")
    rows = [r.strip() for r in text.split("done <<'SUITES'\n", 1)[1].split("\n          SUITES", 1)[0].splitlines()]
    names = []
    for row in rows:
        folder, script, count = row.split("|")
        require(re.fullmatch(r"examples/apps/[a-zA-Z0-9_]+", folder) is not None, "INVALID_FOLDER")
        require(re.fullmatch(r"[a-zA-Z0-9_]+\.py", script) is not None and count.isdecimal() and int(count)>0, "INVALID_SUITE")
        names.append(script[:-3])
    require(len(rows) == len(set(rows)) == len(set(names)) and len(rows)>0, "DUPLICATE_OR_EMPTY_MANIFEST")
    return rows

def partition(rows, profile, os_name, count):
    require(os_name in COUNTS and COUNTS[os_name] == count and len(rows)>=count, "SHARD_COUNT")
    require(profile["schema"]=="NORDOI_CI_TIMING_PROFILE_V1" and profile["source_sha"]==PROFILE_SHA and profile["source_run"]==PROFILE_RUN, "PROFILE_IDENTITY")
    names=[r.split("|")[1][:-3] for r in rows]
    require(len(names)==len(set(names)), "DUPLICATE_SUITE")
    if count == 1:
        return [list(range(1, len(rows)+1))]
    weights=profile["windows" if os_name=="windows-latest" else "intel"]
    require(type(weights) is dict and weights and all(type(v) is int and v>0 for v in weights.values()), "INVALID_TIMINGS")
    require(set(weights).issubset(names), "PROFILE_SUITE_REMOVED")
    fallback=max(weights.values())
    costs=[weights.get(n,fallback) for n in names]
    bins=[[] for _ in range(count)]
    loads=[0]*count
    for i in sorted(range(len(rows)), key=lambda j:(-costs[j],j)):
        k=min(range(count),key=lambda j:(loads[j],j))
        bins[k].append(i+1)
        loads[k]+=costs[i]
    bins=[sorted(b) for b in bins]
    require(all(bins) and sorted(i for b in bins for i in b)==list(range(1,len(rows)+1)), "PARTITION_NOT_EXACT")
    return bins

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--workflow",required=True)
    p.add_argument("--profile",required=True)
    p.add_argument("--os",required=True,choices=COUNTS)
    p.add_argument("--count",required=True,type=int)
    p.add_argument("--index",required=True,type=int)
    a=p.parse_args()
    require(0<=a.index<a.count,"INVALID_INDEX")
    rows=read_manifest(a.workflow)
    profile=json.loads(Path(a.profile).read_text(encoding="utf-8"))
    bins=partition(rows,profile,a.os,a.count)
    print("|"+"|".join(map(str,bins[a.index]))+"|")

if __name__=="__main__":
    main()
