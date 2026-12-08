"""APP-068 R2: fixed, offline dispatch to qualified U02 adapters.
The caller supplies trusted CLI arguments; a plan is never an authority.
No shell, no generated command, no inferred pins or grants, no retries.
"""
from __future__ import annotations
import json
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
APPS = HERE.parent
REPO = HERE.parents[2]
NATIVE = ("engine", "source-root", "expected-engine-sha256", "expected-source-sha256")
PLAN = ("plan",)
GRANT = ("grant-output-dir",)
PLAN_PIN = ("expected-plan-sha256",)
PREFIX = ("prefix-events", "expected-prefix-sha256")
BATCH = ("batch-root", "receipts")
HANDOFF = ("bundle-dir", "native-root")
SEAL = ("expected-seal-sha256",)
PORTABLE = ("portable-dir", "expected-portable-sha256")
RESTORE = ("restore-root",)
# script, fixed subcommand, exact required flags, effect description.
ROUTES = {
    "audit-batch": ("app006_readonly_audit/audit_app006.py", "", BATCH, "read-only"),
    "replay-batch": ("app007_pinned_replay/verify_app007.py", "", BATCH + ("requests", "expected-requests-sha256") + NATIVE, "temporary native replay"),
    "workflow": ("app008_conditional_workflow/run_app008.py", "", PLAN + NATIVE + GRANT, "explicit output grant"),
    "dag": ("app009_agent_dag/run_app009.py", "", PLAN + NATIVE + GRANT, "explicit output grant"),
    "audit-dag": ("app010_readonly_dag_audit/audit_app010.py", "", ("dag-root", "events") + PLAN + PLAN_PIN, "read-only"),
    "resume-dag": ("app011_verified_resume/run_app011.py", "", PLAN + PREFIX + PLAN_PIN + GRANT + NATIVE, "explicit output grant"),
    "checkpoint": ("app012_clean_checkpoint/run_app012.py", "", PLAN + PLAN_PIN + GRANT + NATIVE + ("stop-after",), "explicit output grant"),
    "seal-handoff": ("app013_verified_handoff/handoff_app013.py", "seal", HANDOFF + PLAN + ("prefix-events",) + PLAN_PIN, "explicit new handoff destination"),
    "verify-handoff": ("app013_verified_handoff/handoff_app013.py", "verify", HANDOFF + SEAL, "read-only"),
    "resume-handoff": ("app013_verified_handoff/handoff_app013.py", "resume", HANDOFF + SEAL + NATIVE, "explicit native root"),
    "pack-portable": ("app014_portable_checkpoint/portable_app014.py", "pack", ("portable-dir", "handoff-dir", "native-root", "expected-handoff-sha256"), "explicit new portable destination"),
    "verify-portable": ("app014_portable_checkpoint/portable_app014.py", "verify", PORTABLE, "read-only"),
    "restore-portable": ("app014_portable_checkpoint/portable_app014.py", "restore", PORTABLE + RESTORE, "explicit restore root"),
    "resume-portable": ("app014_portable_checkpoint/portable_app014.py", "resume", PORTABLE + RESTORE + NATIVE, "explicit restore root"),
    "verify-replay": ("app015_independent_native_replay/replay_app015.py", "verify-replay", PORTABLE + NATIVE, "temporary native replay"),
    "restore-replay": ("app015_independent_native_replay/replay_app015.py", "restore-replay", PORTABLE + RESTORE + NATIVE, "explicit restore root"),
    "resume-replay": ("app015_independent_native_replay/replay_app015.py", "resume-replay", PORTABLE + RESTORE + NATIVE, "explicit restore root"),
}
SCHEMA = "NORDOI_AGENT_RUNTIME_DISPATCH_V1"
def emit(obj):
    print(json.dumps(obj, ensure_ascii=True, sort_keys=True, separators=(",", ":")), flush=True)

def refuse(code):
    emit({"schema": SCHEMA, "status": "REJECTED", "error_code": code,
          "publication": "NOT_STARTED"})
    return 2


NATIVE_ROUTES = frozenset(("dag", "checkpoint", "resume-dag"))
def native_dispatch(op, supplied):
    engine = Path(supplied["engine"])
    try:
        # Absolute path, never resolve the command through PATH.
        if not engine.is_file() or engine.is_symlink():
            return refuse("NATIVE_ENGINE_NOT_REGULAR")
        engine = engine.resolve(strict=True)
    except OSError:
        return refuse("NATIVE_ENGINE_UNAVAILABLE")
    if op == "resume-dag":
        audit = APPS / "app010_readonly_dag_audit/audit_app010.py"
        try:
            from hashlib import sha256
            path = Path(supplied["prefix-events"])
            if path.is_symlink() or not path.is_file() or path.stat().st_size > 524288:
                return refuse("PREFIX_NOT_BOUNDED_FILE")
            with path.open("rb") as f:
                raw = f.read(524289)
            if len(raw)>524288 or sha256(raw).hexdigest()!=supplied["expected-prefix-sha256"]:
                return refuse("PREFIX_PIN_MISMATCH")
            checked = subprocess.run([sys.executable,"-I","-B","-S",str(audit),
                "--dag-root",supplied["grant-output-dir"],"--plan",supplied["plan"],
                "--events",str(path),"--expected-plan-sha256",supplied["expected-plan-sha256"]],
                stdin=subprocess.DEVNULL,capture_output=True,timeout=60)
            report = json.loads(checked.stdout)
            if (checked.returncode!=3 or report.get("status")!="INCONCLUSIVE"
                or report.get("terminal_error") is not None
                or report.get("original_events_sha256")!=supplied["expected-prefix-sha256"]
                or not (0 < report.get("events_checked",0) < report.get("nodes_in_plan",0))):
                return refuse("INDEPENDENT_PREFIX_AUDIT_DENIED")
        except (OSError,ValueError,TypeError,AttributeError,subprocess.TimeoutExpired):
            return refuse("INDEPENDENT_PREFIX_AUDIT_FAILED")
    child = [str(engine),"agent-dag-native",supplied["plan"],supplied["source-root"],
             "--grant-output-dir",supplied["grant-output-dir"],
             "--expected-engine-sha256",supplied["expected-engine-sha256"],
             "--expected-source-sha256",supplied["expected-source-sha256"],
             "--expected-plan-sha256",supplied["expected-plan-sha256"]]
    if op == "checkpoint":
        child += ["--stop-after",supplied["stop-after"]]
    if op == "resume-dag":
        child += ["--prefix-events",supplied["prefix-events"],
                  "--expected-prefix-sha256",supplied["expected-prefix-sha256"]]
    # Validate selected engine bytes BEFORE launching it, not just in the child.
    try:
        from hashlib import sha256
        with engine.open("rb") as f:
            data=f.read(134217729)
        if len(data)>134217728 or sha256(data).hexdigest()!=supplied["expected-engine-sha256"]:
            return refuse("ENGINE_PIN_MISMATCH")
        result=subprocess.run(child,stdin=subprocess.DEVNULL,shell=False)
    except OSError:
        return refuse("NATIVE_DELEGATE_START_FAILED")
    except KeyboardInterrupt:
        return 3
    return result.returncode if result.returncode in (0,2,3) else 3

def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if args == ["catalog"]:
        native_flags = {op: ["--"+f for f in ROUTES[op][2]] + (["--expected-plan-sha256"] if op=="dag" else []) for op in sorted(NATIVE_ROUTES)}
        emit({"schema": SCHEMA, "status": "CATALOG",
              "authority": "EXPLICIT_TRUSTED_CALLER_ARGUMENTS_ONLY",
              "operations": [{"name": name, "required_flags": ["--"+f for f in route[2]],
                              "effects": route[3]} for name, route in sorted(ROUTES.items())],
              "output": "DELEGATED_JSON_OR_JSONL_UNCHANGED",
              "native_backend": {"selection":"--backend native before operation","operations":native_flags,"fallback":"NONE","resume_audit":"APP010_READ_ONLY"}})
        return 0
    native = args[:2] == ["--backend","native"]
    if native:
        args=args[2:]
    if not args or args[0] not in ROUTES:
        return refuse("UNKNOWN_OPERATION")
    script, action, required, _ = ROUTES[args[0]]
    if native and args[0] not in NATIVE_ROUTES:
        return refuse("NATIVE_OPERATION_NOT_ADMITTED")
    if native and args[0]=="dag":
        required += ("expected-plan-sha256",)
    tokens = args[1:]
    if len(tokens) != 2 * len(required):
        return refuse("ARGUMENT_COUNT")
    supplied = {}
    for key, value in zip(tokens[::2], tokens[1::2]):
        if not key.startswith("--") or key[2:] not in required or key[2:] in supplied:
            return refuse("UNKNOWN_OR_DUPLICATE_FLAG")
        if not value or value.startswith("-") or "\0" in value:
            return refuse("INVALID_FLAG_VALUE")
        name = key[2:]
        if name.endswith("-sha256") and re.fullmatch(r"[0-9a-f]{64}", value) is None:
            return refuse("INVALID_PIN_FORMAT")
        if name == "stop-after" and re.fullmatch(r"[1-7]", value) is None:
            return refuse("INVALID_CHECKPOINT_BOUND")
        supplied[name] = value
    if set(supplied) != set(required):
        return refuse("MISSING_REQUIRED_FLAG")
    if native:
        return native_dispatch(args[0],supplied)
    # Fixed local code only. Inputs may never select a script, interpreter or subcommand.
    target = APPS / script
    try:
        if not target.is_file() or target.is_symlink() or target.parent.is_symlink():
            return refuse("DELEGATE_UNAVAILABLE")
        if target.resolve(strict=True) != target:
            return refuse("DELEGATE_PATH_CHANGED")
    except OSError:
        return refuse("DELEGATE_UNAVAILABLE")
    child = [sys.executable, "-I", "-B", "-S", str(target)]
    if action:
        child.append(action)
    # Relative paths retain the caller's working-directory semantics.
    for name in required:
        child.extend(("--"+name, supplied[name]))
    try:
        result = subprocess.run(child, stdin=subprocess.DEVNULL, shell=False)
    except OSError:
        return refuse("DELEGATE_START_FAILED")
    except KeyboardInterrupt:
        return 3
    # Never promote a partial, uncertain or failed delegate to success.
    # Do not append a wrapper receipt to native JSONL.
    return result.returncode if result.returncode in (0, 2, 3) else 3

if __name__ == "__main__":
    raise SystemExit(main())
