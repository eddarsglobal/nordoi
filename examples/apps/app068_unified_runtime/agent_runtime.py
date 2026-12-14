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

# APP-069 R2: explicit trust namespace. The original ROUTES and catalog are
# unchanged. No inference, fallback, signing, or privilege elevation.
TRUST_ROUTES = {}
_TRUST_SCRIPTS = {
    "policy": "app016_receiver_trust_policy/receiver_app016.py",
    "roster": "app017_receiver_revocation/roster_app017.py",
    "freshness": "app018_local_freshness/freshness_app018.py",
    "head": "app019_external_head_pin/receiver_app019.py",
    "signed": "app020_signed_head_provenance/receiver_app020.py",
}
_POLICY = ("receiver-policy", "expected-policy-sha256", "portable-dir")
_ROSTER = ("receiver-roster", "expected-roster-sha256", "receiver-minimum-generation")
_ANCHOR = ("anchor-root",)
_HEAD = _ANCHOR + ("expected-head-sha256",)
_PACKAGE = ("receiver-roster", "receiver-policy", "portable-dir")
_IDENTITY = _ANCHOR + ("authority-id", "receiver-id")
_SIGNED = _IDENTITY + ("trusted-public-key", "expected-public-key-sha256",
                      "signed-statement", "detached-signature",
                      "minimum-sequence", "minimum-generation")
def _trust_route(tier, action, flags, effects):
    TRUST_ROUTES[tier + "-" + action] = (_TRUST_SCRIPTS[tier], action, flags, effects)

for _tier, _flags in (
    ("policy", _POLICY),
    ("roster", _ROSTER + ("receiver-policy", "portable-dir")),
    ("freshness", _ANCHOR + _PACKAGE),
    ("head", _HEAD + _PACKAGE),
    ("signed", _SIGNED + _PACKAGE),
):
    for _action in ("inspect", "verify", "restore", "resume"):
        _required = _flags
        _effect = "inspection; no native execution"
        if _action != "inspect":
            _required += ("engine", "source-root")
            _effect = "temporary pinned native replay"
        if _action in ("restore", "resume"):
            _required += ("restore-root",)
            _effect = "explicit destination; delegated trust checks and native effects"
        _trust_route(_tier, _action, _required, _effect)
for _tier, _flags in (("roster", _ROSTER), ("freshness", _ANCHOR),
                      ("head", _HEAD), ("signed", _SIGNED)):
    _trust_route(_tier, "status", _flags, "status; no native execution")
for _action in ("bootstrap", "advance"):
    _trust_route("freshness", _action, _ANCHOR + _ROSTER, "explicit local journal mutation")
    _trust_route("head", _action, (_ANCHOR if _action == "bootstrap" else _HEAD) + _ROSTER,
                 "explicit local journal mutation; output pin candidate")
_trust_route("head", "capture", _ANCHOR, "unauthenticated pin candidate only")
_trust_route("signed", "propose", _IDENTITY, "unsigned statement candidate only")

# APP069 R4: explicit receiver-authorized restore and native suffix.
TRUST_ROUTES["signed-continue"] = ("app069_signed_continuation/signed_continue.py", "continue",
    _SIGNED + _PACKAGE + ("engine", "source-root", "restore-root", "expected-engine-sha256"),
    "explicit fresh destination; signed restore and audited native suffix; no retry")

# APP070 R2: additive versioned lifecycle namespace. Keep both historical
# catalogs byte-for-byte unchanged. No inferred keys, no automatic fallback.
LIFECYCLE_ROUTES = {}
_LIFECYCLE = _ANCHOR + ("authority-chain-file", "expected-chain-sha256",
    "expected-root-key-sha256", "authority-id", "receiver-id", "minimum-epoch", "minimum-sequence",
    "minimum-generation", "signed-statement", "detached-signature")
_LIVE = ("witness-url", "witness-public-key", "expected-witness-key-sha256",
    "minimum-witness-counter")
for _tier, _script, _flags in (
    ("authority", "app021_authority_rotation/receiver_app021.py", _LIFECYCLE),
    ("live", "app022_live_freshness_witness/receiver_app022.py", _LIFECYCLE + _LIVE),
):
    for _action in ("status", "inspect", "verify", "restore", "resume"):
        _required = _flags
        _effect = "status; no native execution"
        if _action != "status":
            _required += _PACKAGE
            _effect = "inspection; no native execution"
        if _action in ("verify", "restore", "resume"):
            _required += ("engine", "source-root")
            _effect = "temporary pinned native replay"
        if _action in ("restore", "resume"):
            _required += ("restore-root",)
            _effect = "explicit destination; revalidation before native effects"
        if _tier == "live":
            _effect += "; explicit loopback live witness"
        LIFECYCLE_ROUTES[_tier+"-"+_action] = (_script, _action, _required, _effect)

# APP070 R3: explicit concurrent and forensic contracts over recovered U04.
# The sequential native path, legacy and trust catalogs remain unchanged.
RECOVERY_ROUTES = {
    "concurrent-dag": ("app023_bounded_concurrent_dag/run_app023.py", "",
        PLAN + NATIVE + GRANT + PLAN_PIN + ("max-in-flight",),
        "explicit empty destination; pinned plan; one or two real Rust workers"),
    "concurrent-resume": ("app024_verified_concurrent_resume/run_app024.py", "",
        PORTABLE + RESTORE + NATIVE + ("max-in-flight",),
        "explicit restored root; verified missing suffix only"),
    "audit-interruption": ("app025_interrupted_dag_forensics/audit_app025.py", "",
        PORTABLE + RESTORE + ("suffix-events", "expected-suffix-sha256"),
        "read-only recovery classification; no native execution or retry"),
}

# APP071 R2: explicit checkpoint reconstruction and separately authorized
# continuation. This is host-authorized research, not receiver trust admission.
CUSTODY_ROUTES = {
    "reconstruct-checkpoint": ("app026_verified_checkpoint_reconstruction/reconstruct_app026.py", "",
        PORTABLE + RESTORE + ("suffix-events", "expected-suffix-sha256", "destination"),
        "explicit fresh checkpoint destination; no native execution; independent pin required"),
    "resume-reconstructed": ("app027_verified_reconstructed_resume/resume_app027.py", "",
        ("old", "old-pin", "root", "suffix", "suffix-pin", "new", "new-pin", "engine",
         "engine-pin", "source", "source-pin", "workers", "attempt", "consent"),
        "explicit host consent, five external pins and fresh attempt; missing native suffix only; no retry"),
}

# APP071 R3: additive local reservation namespace. Exclusivity applies only
# to cooperating APP028 callers on a stable trusted local filesystem.
# Existing unreserved operations retain their original scope; no global lock.
RESERVATION_ROUTES = {
    "reservation-status": ("app028_local_exclusive_resume/exclusive_app028.py", "status",
        ("root",), "read-only local observation; not an execution grant"),
    "resume-exclusive": ("app028_local_exclusive_resume/exclusive_app028.py", "run",
        tuple(f for f in CUSTODY_ROUTES["resume-reconstructed"][2] if f != "attempt"),
        "explicit consent and five pins; persistent exclusive reservation; missing suffix only; no reclaim"),
    "audit-reservation": ("app029_reservation_forensics/audit_app029.py", "",
        ("old", "root", "suffix", "new", "old-pin", "suffix-pin", "new-pin", "engine-pin", "source-pin", "final-suffix-pin"),
        "read-only evidence audit; no native execution, retry or release authority"),
}

# APP071 R4: additive verified archive namespace. An archive is evidence,
# never execution authority, reservation release, or independent attestation.
ARCHIVE_ROUTES = {
    "archive-reservation": ("app030_verified_reservation_archive/archive_app030.py", "archive",
        ("target",) + RESERVATION_ROUTES["audit-reservation"][2],
        "explicit fresh disjoint archive; verified reservation evidence only; sources retained"),
    "verify-archive": ("app030_verified_reservation_archive/archive_app030.py", "verify",
        ("target", "expected-pin"), "offline read-only verification against external archive pin; no execution or release grant"),
}

# APP072 R2: portable evidence transfer, not execution authority.
TRANSFER_ROUTES = {
    "export": ("app031_pinned_evidence_transfer/transfer_app031.py", "export",
        ("archive", "packet", "archive-pin"), "fresh local packet; source archive retained"),
    "receive": ("app031_pinned_evidence_transfer/transfer_app031.py", "receive",
        ("packet", "target", "archive-pin", "transfer-pin"), "fresh verified local archive; no execution grant"),
    "prepare-signed": ("app032_signed_evidence_transfer/signed_app032.py", "prepare",
        ("packet", "target", "transfer-pin", "archive-pin", "sender", "receiver", "nonce", "key-pin"),
        "fresh unsigned canonical statement; external signing required"),
    "receive-signed": ("app032_signed_evidence_transfer/signed_app032.py", "receive",
        ("packet", "target", "transfer-pin", "archive-pin", "sender", "receiver", "nonce", "key-pin", "public-key", "signed-statement", "signature"),
        "verify recipient-pinned SSHSIG and local evidence; nonce comparison only"),
}

# APP072 R3: local recipient nonce consumption, not distributed admission.
RECEPTION_ROUTES = {
    "issue-challenge": ("app033_local_nonce_consumption/nonce_app033.py", "issue",
        ("registry", "sender", "receiver", "transfer-pin", "archive-pin", "key-pin"),
        "explicit trusted local registry; fresh recipient challenge"),
    "receive-once": ("app033_local_nonce_consumption/nonce_app033.py", "receive",
        ("registry",) + TRANSFER_ROUTES["receive-signed"][2],
        "verify signature and evidence before permanent local nonce consumption; no reclaim"),
    "audit-reception": ("app034_reception_forensics/audit_app034.py", "",
        ("registry",) + TRANSFER_ROUTES["receive-signed"][2],
        "read-only classification; temporary verification; no reset or execution grant"),
}

# APP072 R4: recipient-local destination binding over signed evidence.
BOUND_RECEPTION_ROUTES = {
    "issue-bound-challenge": ("app035_destination_bound_reception/bound_app035.py", "issue",
        ("registry", "target", "sender", "receiver", "transfer-pin", "archive-pin", "key-pin"),
        "fresh recipient challenge bound to local destination path and parent identity"),
    "receive-bound": ("app035_destination_bound_reception/bound_app035.py", "receive",
        RECEPTION_ROUTES["receive-once"][2],
        "verify signature, local destination binding and evidence before exclusive publication"),
    "audit-bound": ("app035_destination_bound_reception/bound_app035.py", "audit",
        RECEPTION_ROUTES["audit-reception"][2],
        "read-only destination identity and evidence verification; no reset or execution grant"),
}

# APP073 R2: explicit recipient acknowledgment; no signing or execution authority.
ACK_ROUTES = {
    "prepare-ack": ("app036_signed_reception_ack/ack_app036.py", "prepare",
        BOUND_RECEPTION_ROUTES["audit-bound"][2] + ("receiver-key-pin","challenge-pin","ack"),
        "fresh unsigned canonical acknowledgment after verified local reception"),
    "verify-ack": ("app036_signed_reception_ack/ack_app036.py", "verify",
        ("sender","receiver","nonce","transfer-pin","archive-pin","key-pin","receiver-key-pin","challenge-pin","ack","ack-signature","receiver-public-key"),
        "verify recipient SSHSIG against explicit sender-provisioned pins; no remote state proof"),
}

# APP073 R3: explicit sender registry and separate contradiction journal.
ACK_CONTEXT = ("sender","receiver","nonce","transfer-pin","archive-pin","key-pin","receiver-key-pin","challenge-pin")
ACK_INPUTS = ("ack","ack-signature","receiver-public-key")
ACK_REGISTRY_ROUTES = {
    "register-ack": ("app037_sender_ack_registry/registry_app037.py", "register",
        ("registry",)+ACK_CONTEXT,"fresh expected context; no overwrite"),
    "accept-ack": ("app037_sender_ack_registry/registry_app037.py", "accept",
        ("registry",)+ACK_CONTEXT+ACK_INPUTS,"exclusive local acceptance; duplicate and signed contradiction refused"),
    "audit-ack": ("app037_sender_ack_registry/registry_app037.py", "audit",
        ("registry",)+ACK_CONTEXT,"read-only verification of registered context and stored signed evidence"),
}
CONFLICT_JOURNAL_ROUTES = {
    "preserve-conflict": ("app038_signed_conflict_journal/conflict_app038.py", "preserve",
        ("registry","journal")+ACK_CONTEXT+ACK_INPUTS,"explicit exclusive preservation of verified conflicting signed evidence"),
    "audit-conflict": ("app038_signed_conflict_journal/conflict_app038.py", "audit",
        ("registry","journal")+ACK_CONTEXT+("conflict-pin",),"read-only targeted verification; original registry unchanged"),
}
# APP073 R4: externally pinned visible journal seals and append-only continuity.
SEAL_CONTEXT = ("registry-path","journal","contexts-file","output","contexts-pin")
CONTINUITY_CONTEXT = ("registry-path","journal","old-seal","new-seal","old-contexts","new-contexts","output","old-pin","new-pin","old-contexts-pin","new-contexts-pin")
JOURNAL_SEAL_ROUTES = {
    "seal-journal": ("app039_conflict_journal_seal/seal_app039.py","seal",SEAL_CONTEXT,
        "exclusive canonical visible journal seal; external context pin required"),
    "verify-seal": ("app039_conflict_journal_seal/seal_app039.py","verify",SEAL_CONTEXT+("seal-pin",),
        "read-only re-audit against external seal pin"),
}
SEAL_CONTINUITY_ROUTES = {
    "publish-transition": ("app040_journal_seal_continuity/continuity_app040.py","publish",CONTINUITY_CONTEXT,
        "exclusive proof of strict growth preserving historical contexts and entries"),
    "verify-transition": ("app040_journal_seal_continuity/continuity_app040.py","verify",CONTINUITY_CONTEXT+("transition-pin",),
        "read-only verification of pinned transition and current successor journal"),
}
# APP074 R2: exclusive successor and read-only bounded chain verification.
SUCCESSOR_CONTEXT=("successors","registry-path","journal","old-seal","new-seal","old-contexts","new-contexts","old-pin","new-pin","old-contexts-pin","new-contexts-pin","transition-pin")
CHAIN_CONTEXT=("successors","evidence-root","plan-file","plan-pin","anchor-pin")
SEAL_SUCCESSOR_ROUTES={
    "accept-successor":("app041_exclusive_seal_successor/successor_app041.py","accept",SUCCESSOR_CONTEXT,"exclusive local successor decision; duplicate and alternative refused"),
    "audit-successor":("app041_exclusive_seal_successor/successor_app041.py","audit",SUCCESSOR_CONTEXT,"read-only verification of accepted successor against external pins"),
}
SEAL_CHAIN_ROUTES={
    "audit-chain":("app042_verified_seal_chain/chain_app042.py","",CHAIN_CONTEXT,"read-only verification of 1 to 64 transitions and historical snapshots"),
}
# APP074 R3: portable evidence archives and external signature verification.
CHAIN_ARCHIVE_CONTEXT=("successors","evidence-root","plan-file","output","plan-pin","anchor-pin")
CHAIN_ARCHIVE_VERIFY=("output","archive-pin","source-plan-pin","anchor-pin")
SIGNED_CHAIN_CONTEXT=("archive","statement","sender","receiver","nonce","key-pin","archive-pin","source-plan-pin","anchor-pin","head-pin")
CHAIN_ARCHIVE_ROUTES={
    "create-archive":("app043_portable_chain_archive/archive_app043.py","archive",CHAIN_ARCHIVE_CONTEXT,"explicit exclusive portable archive; bounded replay of allowlisted evidence"),
    "verify-archive":("app043_portable_chain_archive/archive_app043.py","verify",CHAIN_ARCHIVE_VERIFY,"temporary isolated replay; no original source locations required"),
}
SIGNED_CHAIN_ARCHIVE_ROUTES={
    "prepare-statement":("app044_signed_chain_archive/signed_app044.py","prepare",SIGNED_CHAIN_CONTEXT,"explicit exclusive unsigned statement; external signing only"),
    "verify-signed-archive":("app044_signed_chain_archive/signed_app044.py","verify",SIGNED_CHAIN_CONTEXT+("signature","public-key"),"verify pinned external SSHSIG Ed25519 signature and replay archive"),
}
# APP074 R4: explicit local challenge and exclusive archive admission.
ARCHIVE_ADMISSION_CONTEXT=("challenges","sender","receiver","key-pin","archive-pin","source-plan-pin","anchor-pin","head-pin")
ARCHIVE_ADMISSION_PROOF=ARCHIVE_ADMISSION_CONTEXT+("nonce","archive","statement","signature","public-key")
CHAIN_ARCHIVE_ADMISSION_ROUTES={
    "issue-challenge":("app045_archive_nonce_admission/admission_app045.py","issue",ARCHIVE_ADMISSION_CONTEXT,"recipient-generated 256-bit nonce; exclusive local challenge"),
    "accept-archive":("app045_archive_nonce_admission/admission_app045.py","accept",ARCHIVE_ADMISSION_PROOF,"authenticate signed archive before permanent exclusive nonce consumption"),
    "audit-admission":("app045_archive_nonce_admission/admission_app045.py","audit",ARCHIVE_ADMISSION_PROOF,"read-only receipt verification by replay of original authenticated evidence"),
}
ADMISSION_EVIDENCE_CONTEXT=("receipt-pin","sender","receiver","nonce","key-pin","archive-pin","source-plan-pin","anchor-pin","head-pin")
ADMISSION_EVIDENCE_LIVE=("challenges","archive","statement","signature","public-key")
ADMISSION_EVIDENCE_ACK=("package","ack","package-pin","receiver-key-pin")+ADMISSION_EVIDENCE_CONTEXT
ADMISSION_PACKAGE_ROUTES={
    "pack-admission-evidence":("app046_portable_admission_evidence/evidence_app046.py","pack",("output",)+ADMISSION_EVIDENCE_CONTEXT+ADMISSION_EVIDENCE_LIVE,"exclusive portable evidence publication after authenticated local receipt replay"),
    "verify-admission-evidence":("app046_portable_admission_evidence/evidence_app046.py","verify",("output",)+ADMISSION_EVIDENCE_CONTEXT+("package-pin",),"read-only bounded replay under external package and receipt pins"),
}
SIGNED_ADMISSION_ROUTES={
    "prepare-recipient-ack":("app047_signed_admission_evidence/ack_app047.py","prepare",ADMISSION_EVIDENCE_ACK+ADMISSION_EVIDENCE_LIVE,"exclusive unsigned recipient declaration after live local receipt audit"),
    "verify-recipient-ack":("app047_signed_admission_evidence/ack_app047.py","verify",ADMISSION_EVIDENCE_ACK+("ack-signature","receiver-public-key"),"verify external recipient SSHSIG Ed25519 signature and portable evidence replay"),
}
ADMISSION_ACK_REGISTRY_CONTEXT=("ack-registry","sender","receiver","nonce","key-pin","archive-pin","source-plan-pin","anchor-pin","head-pin","receiver-key-pin")
ADMISSION_ACK_REGISTRY_PROOF=ADMISSION_ACK_REGISTRY_CONTEXT+("package","ack","ack-signature","receiver-public-key","package-pin","receipt-pin")
ADMISSION_ACK_REGISTRY_ROUTES={
    "register-ack-expectation":("app048_sender_admission_ack_registry/sender_app048.py","register",ADMISSION_ACK_REGISTRY_CONTEXT,"exclusive local preregistration of expected challenge and recipient key"),
    "accept-recipient-ack":("app048_sender_admission_ack_registry/sender_app048.py","accept",ADMISSION_ACK_REGISTRY_PROOF,"authenticate externally pinned evidence before exclusive permanent local acceptance"),
    "audit-recipient-ack":("app048_sender_admission_ack_registry/sender_app048.py","audit",ADMISSION_ACK_REGISTRY_CONTEXT,"read-only audit of stable local registry and stored authenticated evidence"),
}
ADMISSION_CONFLICT_CONTEXT=("journal","sender","receiver","nonce","key-pin","archive-pin","source-plan-pin","anchor-pin","head-pin","receiver-key-pin","package-pin","receipt-pin","original-record-pin","conflicting-ack-pin")
ADMISSION_CONFLICT_PROOF=ADMISSION_CONFLICT_CONTEXT+("ack-registry","package","ack","ack-signature","receiver-public-key")
ADMISSION_CONFLICT_ROUTES={
    "preserve-admission-conflict":("app049_admission_conflict_journal/conflict_app049.py","preserve",ADMISSION_CONFLICT_PROOF,"exclusive local preservation of two authenticated distinct declarations under externally pinned expectations"),
    "audit-admission-conflict":("app049_admission_conflict_journal/conflict_app049.py","audit",ADMISSION_CONFLICT_CONTEXT,"read-only replay of both stored authenticated declarations"),
}
ADMISSION_SEAL_CONTEXT=("journal-id","journal","plan","plan-pin")
ADMISSION_SEAL_ROUTES={
    "seal-admission-genesis":("app050_conflict_journal_seal/seal_app050.py","seal",ADMISSION_SEAL_CONTEXT+("output",),"exclusive genesis seal after bounded inventory replay"),
    "extend-admission-seal":("app050_conflict_journal_seal/seal_app050.py","seal",ADMISSION_SEAL_CONTEXT+("output","parent","parent-pin"),"exclusive successor publication with strict additive inventory and pinned parent"),
    "audit-admission-seal":("app050_conflict_journal_seal/seal_app050.py","audit",ADMISSION_SEAL_CONTEXT+("seal-file","seal-pin"),"read-only live inventory replay against pinned plan and seal"),
    "verify-admission-transition":("app050_conflict_journal_seal/seal_app050.py","transition",("journal-id","parent","child","parent-pin","child-pin"),"structural append-only transition verification, not snapshot authenticity"),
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
    if args == ["trust-catalog"]:
        emit({"schema": "NORDOI_AGENT_TRUST_CATALOG_V1", "status": "CATALOG",
              "authority": "EXPLICIT_TRUSTED_RECEIVER_ARGUMENTS_ONLY",
              "selection": "trust <operation>", "fallback": "NONE",
              "external_key_custody": "NOT_PROVEN",
              "production": "NOT_AUTHORIZED",
              "operations": [{"name": name, "required_flags": ["--"+f for f in route[2]],
                              "effects": route[3]} for name, route in sorted(TRUST_ROUTES.items())],
              "output": "DELEGATED_JSON_OR_JSONL_UNCHANGED"})
        return 0
    if args == ["trust-lifecycle-catalog"]:
        emit({"schema":"NORDOI_AGENT_TRUST_LIFECYCLE_CATALOG_V1","status":"CATALOG",
              "authority":"EXPLICIT_TRUSTED_RECEIVER_ARGUMENTS_ONLY",
              "selection":"trust-lifecycle <operation>","fallback":"NONE",
              "external_key_custody":"NOT_PROVEN","global_antirollback":"NOT_PROVEN",
              "production":"NOT_AUTHORIZED",
              "operations":[{"name":name,"required_flags":["--"+f for f in route[2]],
                             "effects":route[3]} for name,route in sorted(LIFECYCLE_ROUTES.items())],
              "output":"DELEGATED_JSON_OR_JSONL_UNCHANGED"})
        return 0
    if args == ["recovery-catalog"]:
        emit({"schema":"NORDOI_AGENT_RECOVERY_CATALOG_V1","status":"CATALOG",
              "authority":"EXPLICIT_TRUSTED_CALLER_ARGUMENTS_ONLY",
              "selection":"recovery <operation>","fallback":"NONE",
              "automatic_retry":"NONE","global_antirollback":"NOT_PROVEN",
              "production":"NOT_AUTHORIZED",
              "operations":[{"name":name,"required_flags":["--"+f for f in route[2]],
                             "effects":route[3]} for name,route in sorted(RECOVERY_ROUTES.items())],
              "output":"DELEGATED_JSON_OR_JSONL_UNCHANGED"})
        return 0
    if args == ["recovery-custody-catalog"]:
        emit({"schema":"NORDOI_AGENT_RECOVERY_CUSTODY_CATALOG_V1","status":"CATALOG",
              "authority":"EXPLICIT_TRUSTED_HOST_ARGUMENTS_ONLY",
              "selection":"recovery-custody <operation>","fallback":"NONE",
              "automatic_retry":"NONE","automatic_resume":"NONE",
              "external_pin_authentication":"NOT_PROVEN",
              "global_antirollback":"NOT_PROVEN","production":"NOT_AUTHORIZED",
              "operations":[{"name":name,"required_flags":["--"+f for f in route[2]],
                             "effects":route[3]} for name,route in sorted(CUSTODY_ROUTES.items())],
              "output":"DELEGATED_JSON_OR_JSONL_UNCHANGED"})
        return 0
    if args == ["recovery-reservation-catalog"]:
        emit({"schema":"NORDOI_AGENT_RECOVERY_RESERVATION_CATALOG_V1","status":"CATALOG",
              "authority":"EXPLICIT_TRUSTED_HOST_ARGUMENTS_ONLY",
              "selection":"recovery-reservation <operation>","fallback":"NONE",
              "exclusivity":"COOPERATING_APP028_CALLERS_ONLY",
              "prior_unreserved_routes":"UNCHANGED_NOT_COVERED",
              "stable_trusted_local_filesystem_required":True,
              "automatic_retry":"NONE","automatic_reclaim":"NONE",
              "reservation_release":"NOT_AUTHORIZED","global_antirollback":"NOT_PROVEN",
              "external_pin_authentication":"NOT_PROVEN","crash_durability":"UNCLAIMED",
              "production":"NOT_AUTHORIZED",
              "operations":[{"name":name,"required_flags":["--"+f for f in route[2]],
                             "effects":route[3]} for name,route in sorted(RESERVATION_ROUTES.items())],
              "output":"DELEGATED_JSON_OR_JSONL_UNCHANGED"})
        return 0
    if args == ["recovery-archive-catalog"]:
        emit({"schema":"NORDOI_AGENT_RECOVERY_ARCHIVE_CATALOG_V1","status":"CATALOG",
              "authority":"EXPLICIT_TRUSTED_HOST_ARGUMENTS_ONLY",
              "selection":"recovery-archive <operation>","fallback":"NONE",
              "automatic_retry":"NONE","automatic_resume":"NONE",
              "reservation_release":"NOT_AUTHORIZED","archive_is_execution_authority":False,
              "original_workspace_identity_reverified_offline":False,
              "external_pin_authentication":"NOT_PROVEN","global_antirollback":"NOT_PROVEN",
              "crash_durability":"UNCLAIMED","production":"NOT_AUTHORIZED",
              "operations":[{"name":name,"required_flags":["--"+f for f in route[2]],
                             "effects":route[3]} for name,route in sorted(ARCHIVE_ROUTES.items())],
              "output":"DELEGATED_JSON_OR_JSONL_UNCHANGED"})
        return 0
    if args == ["evidence-transfer-catalog"]:
        emit({"schema":"NORDOI_AGENT_EVIDENCE_TRANSFER_CATALOG_V1","status":"CATALOG",
              "authority":"EXPLICIT_TRUSTED_HOST_ARGUMENTS_ONLY",
              "selection":"evidence-transfer <operation>","fallback":"NONE",
              "automatic_retry":"NONE","automatic_resume":"NONE",
              "execution_authorized":False,"reservation_release_authorized":False,
              "transport_network":"NOT_IMPLEMENTED","transport_encrypted":False,
              "external_pin_authentication":"NOT_PROVEN","independent_key_custody":"NOT_PROVEN",
              "nonce_consumption":"NOT_IMPLEMENTED_IN_THIS_NAMESPACE",
              "distributed_anti_replay":"NOT_PROVEN","crash_durability":"UNCLAIMED",
              "production":"NOT_AUTHORIZED",
              "operations":[{"name":name,"required_flags":["--"+f for f in route[2]],
                             "effects":route[3]} for name,route in sorted(TRANSFER_ROUTES.items())],
              "output":"DELEGATED_JSON_OR_JSONL_UNCHANGED"})
        return 0
    if args == ["evidence-reception-catalog"]:
        emit({"schema":"NORDOI_AGENT_EVIDENCE_RECEPTION_CATALOG_V1","status":"CATALOG",
              "authority":"EXPLICIT_TRUSTED_RECEIVER_ARGUMENTS_ONLY",
              "selection":"evidence-reception <operation>","fallback":"NONE",
              "local_replay_scope":"COOPERATING_RECEIVERS_SAME_STABLE_REGISTRY",
              "prior_transfer_routes":"UNCHANGED_NOT_COVERED",
              "stable_trusted_local_filesystem_required":True,
              "nonce_reset_authorized":False,"automatic_retry":"NONE",
              "execution_authorized":False,"reservation_release_authorized":False,
              "historical_destination_identity":"NOT_RECORDED_BY_APP033",
              "independent_key_custody":"NOT_PROVEN","external_pin_authentication":"NOT_PROVEN",
              "distributed_anti_replay":"NOT_PROVEN","global_antirollback":"NOT_PROVEN",
              "crash_durability":"UNCLAIMED","transport_network":"NOT_IMPLEMENTED",
              "production":"NOT_AUTHORIZED",
              "operations":[{"name":name,"required_flags":["--"+f for f in route[2]],
                             "effects":route[3]} for name,route in sorted(RECEPTION_ROUTES.items())],
              "output":"DELEGATED_JSON_OR_JSONL_UNCHANGED"})
        return 0
    if args == ["evidence-bound-reception-catalog"]:
        emit({"schema":"NORDOI_AGENT_EVIDENCE_BOUND_RECEPTION_CATALOG_V1","status":"CATALOG",
              "authority":"EXPLICIT_TRUSTED_RECEIVER_ARGUMENTS_ONLY",
              "selection":"evidence-bound-reception <operation>","fallback":"NONE",
              "destination_binding":"LOCAL_DEVICE_INODE_AND_PATH",
              "destination_signed_by_sender":False,"cryptographic_hardware_identity":False,
              "local_replay_scope":"COOPERATING_APP035_CALLERS_SAME_STABLE_REGISTRY",
              "prior_transfer_and_reception_routes":"UNCHANGED_NOT_COVERED",
              "stable_trusted_local_filesystem_required":True,
              "hostile_concurrent_filesystem_protection":"NOT_PROVEN",
              "inode_reuse_protection":"NOT_PROVEN",
              "nonce_reset_authorized":False,"automatic_retry":"NONE",
              "execution_authorized":False,"reservation_release_authorized":False,
              "independent_key_custody":"NOT_PROVEN","external_pin_authentication":"NOT_PROVEN",
              "distributed_anti_replay":"NOT_PROVEN","global_antirollback":"NOT_PROVEN",
              "crash_durability":"UNCLAIMED","transport_network":"NOT_IMPLEMENTED",
              "production":"NOT_AUTHORIZED",
              "operations":[{"name":name,"required_flags":["--"+f for f in route[2]],
                             "effects":route[3]} for name,route in sorted(BOUND_RECEPTION_ROUTES.items())],
              "output":"DELEGATED_JSON_OR_JSONL_UNCHANGED"})
        return 0
    if args == ["evidence-acknowledgment-catalog"]:
        emit({"schema":"NORDOI_AGENT_EVIDENCE_ACKNOWLEDGMENT_CATALOG_V1","status":"CATALOG",
              "selection":"evidence-acknowledgment <operation>","authority":"EXPLICIT_TRUSTED_ARGUMENTS_ONLY",
              "fallback":"NONE","signature":"EXTERNAL_SSHSIG_ED25519","private_key_input":False,
              "remote_filesystem_independently_verified":False,"current_remote_state_proven":False,
              "ack_replay_prevention":"NOT_IMPLEMENTED","independent_key_custody":"NOT_PROVEN",
              "external_pin_authentication":"NOT_PROVEN","execution_authorized":False,
              "reservation_release_authorized":False,"nonce_reset_authorized":False,"automatic_retry":"NONE",
              "transport_network":"NOT_IMPLEMENTED","production":"NOT_AUTHORIZED",
              "operations":[{"name":name,"required_flags":["--"+f for f in route[2]],"effects":route[3]}
                            for name,route in sorted(ACK_ROUTES.items())],
              "output":"DELEGATED_JSON_OR_JSONL_UNCHANGED"})
        return 0
    if args in (["evidence-ack-registry-catalog"],["evidence-conflict-journal-catalog"]):
        journal = args[0]=="evidence-conflict-journal-catalog"
        routes = CONFLICT_JOURNAL_ROUTES if journal else ACK_REGISTRY_ROUTES
        emit({"schema":"NORDOI_AGENT_EVIDENCE_CONFLICT_JOURNAL_CATALOG_V1" if journal else "NORDOI_AGENT_EVIDENCE_ACK_REGISTRY_CATALOG_V1","status":"CATALOG",
              "selection":"evidence-conflict-journal <operation>" if journal else "evidence-ack-registry <operation>",
              "authority":"EXPLICIT_TRUSTED_ARGUMENTS_ONLY","fallback":"NONE",
              "local_exclusivity":"COOPERATING_CALLERS_SAME_STABLE_TRUSTED_LOCAL_REGISTRY",
              "journal_completeness":"NOT_PROVEN","global_antirollback":"NOT_PROVEN",
              "distributed_anti_replay":"NOT_PROVEN","crash_durability":"UNCLAIMED",
              "hostile_concurrent_filesystem_protection":"NOT_PROVEN",
              "remote_filesystem_independently_verified":False,"current_remote_state_proven":False,
              "independent_key_custody":"NOT_PROVEN","external_pin_authentication":"NOT_PROVEN",
              "execution_authorized":False,"reservation_release_authorized":False,"nonce_reset_authorized":False,
              "automatic_retry":"NONE","transport_network":"NOT_IMPLEMENTED","production":"NOT_AUTHORIZED",
              "operations":[{"name":name,"required_flags":["--"+f for f in route[2]],"effects":route[3]}
                            for name,route in sorted(routes.items())],
              "output":"DELEGATED_JSON_OR_JSONL_UNCHANGED"})
        return 0
    if args in (["evidence-journal-seal-catalog"],["evidence-seal-continuity-catalog"]):
        continuity = args[0]=="evidence-seal-continuity-catalog"
        routes = SEAL_CONTINUITY_ROUTES if continuity else JOURNAL_SEAL_ROUTES
        emit({"schema":"NORDOI_AGENT_EVIDENCE_SEAL_CONTINUITY_CATALOG_V1" if continuity else "NORDOI_AGENT_EVIDENCE_JOURNAL_SEAL_CATALOG_V1","status":"CATALOG",
              "selection":"evidence-seal-continuity <operation>" if continuity else "evidence-journal-seal <operation>",
              "authority":"EXPLICIT_TRUSTED_ARGUMENTS_ONLY","fallback":"NONE",
              "scope":"VISIBLE_JOURNAL_SNAPSHOT","external_pin_required_for_verification":True,
              "historical_seal_trust":"EXTERNAL_PIN_REQUIRED","external_pin_authentication":"NOT_PROVEN",
              "journal_completeness":"NOT_PROVEN","fork_prevention":"NOT_PROVEN","global_antirollback":"NOT_PROVEN",
              "distributed_anti_replay":"NOT_PROVEN","crash_durability":"UNCLAIMED",
              "hostile_concurrent_filesystem_protection":"NOT_PROVEN","current_remote_state_proven":False,
              "execution_authorized":False,"reservation_release_authorized":False,"nonce_reset_authorized":False,
              "automatic_retry":"NONE","transport_network":"NOT_IMPLEMENTED","production":"NOT_AUTHORIZED",
              "operations":[{"name":name,"required_flags":["--"+f for f in route[2]],"effects":route[3]}
                            for name,route in sorted(routes.items())],
              "output":"DELEGATED_JSON_OR_JSONL_UNCHANGED"})
        return 0
    if args in (["evidence-seal-successor-catalog"],["evidence-seal-chain-catalog"]):
        chain=args[0]=="evidence-seal-chain-catalog"
        routes=SEAL_CHAIN_ROUTES if chain else SEAL_SUCCESSOR_ROUTES
        emit({"schema":"NORDOI_AGENT_EVIDENCE_SEAL_CHAIN_CATALOG_V1" if chain else "NORDOI_AGENT_EVIDENCE_SEAL_SUCCESSOR_CATALOG_V1","status":"CATALOG",
              "selection":"evidence-seal-chain <operation>" if chain else "evidence-seal-successor <operation>",
              "authority":"EXPLICIT_TRUSTED_ARGUMENTS_ONLY","fallback":"NONE","scope":"SINGLE_TRUSTED_LOCAL_REGISTRY",
              "external_pin_required_for_verification":True,"external_pin_authentication":"NOT_PROVEN",
              "distributed_consensus":"NOT_PROVEN","distributed_fork_prevention":"NOT_PROVEN","global_antirollback":"NOT_PROVEN","freshness":"NOT_PROVEN",
              "crash_durability":"UNCLAIMED","hostile_concurrent_filesystem_protection":"NOT_PROVEN",
              "execution_authorized":False,"reservation_release_authorized":False,"nonce_reset_authorized":False,
              "automatic_retry":"NONE","transport_network":"NOT_IMPLEMENTED","production":"NOT_AUTHORIZED",
              "operations":[{"name":name,"required_flags":["--"+f for f in route[2]],"effects":route[3]} for name,route in sorted(routes.items())],
              "output":"DELEGATED_JSON_OR_JSONL_UNCHANGED"})
        return 0
    if args in (["evidence-chain-archive-catalog"],["evidence-signed-chain-archive-catalog"]):
        signed_archive=args[0]=="evidence-signed-chain-archive-catalog"
        routes=SIGNED_CHAIN_ARCHIVE_ROUTES if signed_archive else CHAIN_ARCHIVE_ROUTES
        emit({"schema":"NORDOI_AGENT_EVIDENCE_SIGNED_CHAIN_ARCHIVE_CATALOG_V1" if signed_archive else "NORDOI_AGENT_EVIDENCE_CHAIN_ARCHIVE_CATALOG_V1","status":"CATALOG",
              "selection":"evidence-signed-chain-archive <operation>" if signed_archive else "evidence-chain-archive <operation>",
              "authority":"EXPLICIT_TRUSTED_ARGUMENTS_ONLY","fallback":"NONE","scope":"BOUNDED_PORTABLE_CHAIN_EVIDENCE",
              "external_pin_required_for_verification":True,"external_pin_authentication":"NOT_PROVEN","original_locations_required":False,
              "signature_verification":"SSHSIG_ED25519_EXTERNAL" if signed_archive else "NOT_AN_ARCHIVE_SIGNATURE",
              "private_key_accepted":False,"signing":"EXTERNAL_ONLY","nonce_consumption":"NOT_IMPLEMENTED","independent_key_custody":"NOT_PROVEN",
              "distributed_consensus":"NOT_PROVEN","global_antirollback":"NOT_PROVEN","freshness":"NOT_PROVEN","transport_encrypted":False,
              "execution_authorized":False,"reservation_release_authorized":False,"nonce_reset_authorized":False,
              "automatic_retry":"NONE","transport_network":"NOT_IMPLEMENTED","production":"NOT_AUTHORIZED",
              "operations":[{"name":name,"required_flags":["--"+f for f in route[2]],"effects":route[3]} for name,route in sorted(routes.items())],
              "output":"DELEGATED_JSON_OR_JSONL_UNCHANGED"})
        return 0
    if args==["evidence-chain-archive-admission-catalog"]:
        emit({"schema":"NORDOI_AGENT_EVIDENCE_CHAIN_ARCHIVE_ADMISSION_CATALOG_V1","status":"CATALOG",
              "selection":"evidence-chain-archive-admission <operation>",
              "authority":"EXPLICIT_TRUSTED_ARGUMENTS_ONLY","fallback":"NONE","scope":"COOPERATING_RECEIVERS_SAME_STABLE_REGISTRY",
              "external_pin_required_for_verification":True,"external_pin_authentication":"NOT_PROVEN",
              "nonce_consumption":"PERMANENT_LOCAL_MARKER","nonce_origin":"RECIPIENT_GENERATED_256_BITS",
              "archive_uniqueness_across_distinct_challenges":"NOT_CLAIMED","incomplete_marker":"BLOCK_PERMANENTLY",
              "distributed_anti_replay":"NOT_PROVEN","global_antirollback":"NOT_PROVEN","freshness":"NOT_PROVEN","crash_durability":"UNCLAIMED",
              "hostile_concurrent_filesystem_protection":"NOT_PROVEN","independent_key_custody":"NOT_PROVEN",
              "private_key_accepted":False,"execution_authorized":False,"reservation_release_authorized":False,"nonce_reset_authorized":False,
              "automatic_retry":"NONE","transport_network":"NOT_IMPLEMENTED","production":"NOT_AUTHORIZED",
              "operations":[{"name":name,"required_flags":["--"+f for f in route[2]],"effects":route[3]} for name,route in sorted(CHAIN_ARCHIVE_ADMISSION_ROUTES.items())],
              "output":"DELEGATED_JSON_OR_JSONL_UNCHANGED"})
        return 0
    if args in (["evidence-admission-package-catalog"],["evidence-signed-admission-catalog"]):
        signed=args[0]=="evidence-signed-admission-catalog"
        routes=SIGNED_ADMISSION_ROUTES if signed else ADMISSION_PACKAGE_ROUTES
        emit({"schema":"NORDOI_AGENT_SIGNED_ADMISSION_CATALOG_V1" if signed else "NORDOI_AGENT_ADMISSION_PACKAGE_CATALOG_V1","status":"CATALOG",
              "selection":"evidence-signed-admission <operation>" if signed else "evidence-admission-package <operation>",
              "authority":"EXPLICIT_TRUSTED_ARGUMENTS_ONLY","fallback":"NONE","scope":"BOUNDED_PORTABLE_ADMISSION_EVIDENCE",
              "external_pin_required_for_verification":True,"external_pin_authentication":"NOT_PROVEN",
              "independent_historical_acceptance":"NOT_PROVEN","live_nonce_state":"NOT_VERIFIED","ack_replay_prevention":"NOT_IMPLEMENTED",
              "independent_key_custody":"NOT_PROVEN","private_key_accepted":False,"signing":"EXTERNAL_ONLY",
              "global_antirollback":"NOT_PROVEN","freshness":"NOT_PROVEN","transport_encrypted":False,
              "execution_authorized":False,"reservation_release_authorized":False,"nonce_reset_authorized":False,
              "automatic_retry":"NONE","transport_network":"NOT_IMPLEMENTED","production":"NOT_AUTHORIZED",
              "operations":[{"name":name,"required_flags":["--"+f for f in route[2]],"effects":route[3]} for name,route in sorted(routes.items())],
              "output":"DELEGATED_JSON_OR_JSONL_UNCHANGED"})
        return 0
    if args==["evidence-admission-ack-registry-catalog"]:
        emit({"schema":"NORDOI_AGENT_ADMISSION_ACK_REGISTRY_CATALOG_V1","status":"CATALOG",
              "selection":"evidence-admission-ack-registry <operation>","authority":"EXPLICIT_TRUSTED_ARGUMENTS_ONLY",
              "fallback":"NONE","scope":"COOPERATING_SENDERS_SAME_STABLE_REGISTRY",
              "external_pin_required_for_acceptance":True,"external_pin_authentication":"NOT_PROVEN",
              "audit_trust":"STABLE_LOCAL_REGISTRY_AND_REGISTERED_CONTEXT","incomplete_marker":"BLOCK_PERMANENTLY",
              "conflict_persistence":"NOT_IMPLEMENTED","distributed_anti_replay":"NOT_PROVEN","global_antirollback":"NOT_PROVEN",
              "independent_historical_acceptance":"NOT_PROVEN","live_nonce_state":"NOT_VERIFIED",
              "independent_key_custody":"NOT_PROVEN","freshness":"NOT_PROVEN","crash_durability":"UNCLAIMED",
              "private_key_accepted":False,"execution_authorized":False,"reservation_release_authorized":False,
              "nonce_reset_authorized":False,"automatic_retry":"NONE","transport_network":"NOT_IMPLEMENTED","production":"NOT_AUTHORIZED",
              "operations":[{"name":name,"required_flags":["--"+f for f in route[2]],"effects":route[3]} for name,route in sorted(ADMISSION_ACK_REGISTRY_ROUTES.items())],
              "output":"DELEGATED_JSON_OR_JSONL_UNCHANGED"})
        return 0
    if args in (["evidence-admission-conflict-journal-catalog"],["evidence-admission-journal-seal-catalog"]):
        seal=args[0]=="evidence-admission-journal-seal-catalog"
        routes=ADMISSION_SEAL_ROUTES if seal else ADMISSION_CONFLICT_ROUTES
        emit({"schema":"NORDOI_AGENT_ADMISSION_JOURNAL_SEAL_CATALOG_V1" if seal else "NORDOI_AGENT_ADMISSION_CONFLICT_JOURNAL_CATALOG_V1","status":"CATALOG",
              "selection":"evidence-admission-journal-seal <operation>" if seal else "evidence-admission-conflict-journal <operation>",
              "authority":"EXPLICIT_TRUSTED_ARGUMENTS_ONLY","fallback":"NONE","scope":"STABLE_LOCAL_FILESYSTEM_COOPERATING_PROCESSES",
              "external_pin_required_for_verification":True,"external_pin_authentication":"NOT_PROVEN","independent_key_custody":"NOT_PROVEN",
              "fraud_proven":False,"remote_state_proven":False,"journal_completeness":"NOT_PROVEN",
              "global_antirollback":"NOT_PROVEN","distributed_anti_replay":"NOT_PROVEN","trusted_timestamp":"NOT_PROVEN",
              "exclusive_successor":"NOT_IMPLEMENTED","seal_signature":"NOT_IMPLEMENTED","snapshot_authenticity":"REQUIRES_LIVE_AUDIT",
              "crash_durability":"UNCLAIMED","private_key_accepted":False,"execution_authorized":False,"reservation_release_authorized":False,
              "nonce_reset_authorized":False,"automatic_retry":"NONE","transport_network":"NOT_IMPLEMENTED","production":"NOT_AUTHORIZED",
              "operations":[{"name":name,"required_flags":["--"+f for f in route[2]],"effects":route[3]} for name,route in sorted(routes.items())],
              "output":"DELEGATED_JSON_OR_JSONL_UNCHANGED"})
        return 0
    native = args[:2] == ["--backend","native"]
    if native:
        args=args[2:]
    lifecycle = bool(args and args[0] == "trust-lifecycle")
    trust = bool(args and args[0] in ("trust","trust-lifecycle"))
    if trust:
        if native:
            return refuse("NATIVE_TRUST_NOT_ADMITTED")
        args = args[1:]
    recovery = bool(not trust and args and args[0] == "recovery")
    if recovery:
        if native:
            return refuse("NATIVE_RECOVERY_NOT_ADMITTED")
        args = args[1:]
    custody = bool(not trust and not recovery and args and args[0] == "recovery-custody")
    if custody:
        if native:
            return refuse("NATIVE_CUSTODY_NOT_ADMITTED")
        args = args[1:]
    reservation = bool(not trust and not recovery and not custody and args and args[0] == "recovery-reservation")
    if reservation:
        if native:
            return refuse("NATIVE_RESERVATION_NOT_ADMITTED")
        args = args[1:]
    archive = bool(not trust and not recovery and not custody and not reservation and args and args[0] == "recovery-archive")
    if archive:
        if native:
            return refuse("NATIVE_ARCHIVE_NOT_ADMITTED")
        args = args[1:]
    transfer = bool(not trust and not recovery and not custody and not reservation and not archive and args and args[0] == "evidence-transfer")
    if transfer:
        if native:
            return refuse("NATIVE_TRANSFER_NOT_ADMITTED")
        args = args[1:]
    reception = bool(not trust and not recovery and not custody and not reservation and not archive and not transfer and args and args[0] == "evidence-reception")
    if reception:
        if native:
            return refuse("NATIVE_RECEPTION_NOT_ADMITTED")
        args = args[1:]
    bound_reception = bool(not trust and not recovery and not custody and not reservation and not archive and not transfer and not reception and args and args[0] == "evidence-bound-reception")
    if bound_reception:
        if native:
            return refuse("NATIVE_BOUND_RECEPTION_NOT_ADMITTED")
        args = args[1:]
    acknowledgment = bool(not trust and not recovery and not custody and not reservation and not archive and not transfer and not reception and not bound_reception and args and args[0] == "evidence-acknowledgment")
    if acknowledgment:
        if native:
            return refuse("NATIVE_ACKNOWLEDGMENT_NOT_ADMITTED")
        args = args[1:]
    ack_registry = bool(not trust and not recovery and not custody and not reservation and not archive and not transfer and not reception and not bound_reception and not acknowledgment and args and args[0] == "evidence-ack-registry")
    if ack_registry:
        if native:
            return refuse("NATIVE_ACK_REGISTRY_NOT_ADMITTED")
        args = args[1:]
    conflict_journal = bool(not trust and not recovery and not custody and not reservation and not archive and not transfer and not reception and not bound_reception and not acknowledgment and not ack_registry and args and args[0] == "evidence-conflict-journal")
    if conflict_journal:
        if native:
            return refuse("NATIVE_CONFLICT_JOURNAL_NOT_ADMITTED")
        args = args[1:]
    journal_seal = bool(not trust and not recovery and not custody and not reservation and not archive and not transfer and not reception and not bound_reception and not acknowledgment and not ack_registry and not conflict_journal and args and args[0] == "evidence-journal-seal")
    if journal_seal:
        if native:
            return refuse("NATIVE_JOURNAL_SEAL_NOT_ADMITTED")
        args = args[1:]
    seal_continuity = bool(not trust and not recovery and not custody and not reservation and not archive and not transfer and not reception and not bound_reception and not acknowledgment and not ack_registry and not conflict_journal and not journal_seal and args and args[0] == "evidence-seal-continuity")
    if seal_continuity:
        if native:
            return refuse("NATIVE_SEAL_CONTINUITY_NOT_ADMITTED")
        args = args[1:]
    prior_namespace=trust or recovery or custody or reservation or archive or transfer or reception or bound_reception or acknowledgment or ack_registry or conflict_journal or journal_seal or seal_continuity
    seal_successor=bool(not prior_namespace and args and args[0]=="evidence-seal-successor")
    seal_chain=bool(not prior_namespace and not seal_successor and args and args[0]=="evidence-seal-chain")
    if seal_successor or seal_chain:
        if native:return refuse("NATIVE_SEAL_SUCCESSOR_NOT_ADMITTED" if seal_successor else "NATIVE_SEAL_CHAIN_NOT_ADMITTED")
        args=args[1:]
    chain_archive=bool(not prior_namespace and not seal_successor and not seal_chain and args and args[0]=="evidence-chain-archive")
    signed_chain_archive=bool(not prior_namespace and not seal_successor and not seal_chain and not chain_archive and args and args[0]=="evidence-signed-chain-archive")
    if chain_archive or signed_chain_archive:
        if native:return refuse("NATIVE_CHAIN_ARCHIVE_NOT_ADMITTED" if chain_archive else "NATIVE_SIGNED_CHAIN_ARCHIVE_NOT_ADMITTED")
        args=args[1:]
    chain_archive_admission=bool(not prior_namespace and not seal_successor and not seal_chain and not chain_archive and not signed_chain_archive and args and args[0]=="evidence-chain-archive-admission")
    if chain_archive_admission:
        if native:return refuse("NATIVE_CHAIN_ARCHIVE_ADMISSION_NOT_ADMITTED")
        args=args[1:]
    admission_package=bool(not prior_namespace and not seal_successor and not seal_chain and not chain_archive and not signed_chain_archive and not chain_archive_admission and args and args[0]=="evidence-admission-package")
    signed_admission=bool(not prior_namespace and not seal_successor and not seal_chain and not chain_archive and not signed_chain_archive and not chain_archive_admission and not admission_package and args and args[0]=="evidence-signed-admission")
    if admission_package or signed_admission:
        if native:return refuse("NATIVE_ADMISSION_EVIDENCE_NOT_ADMITTED")
        args=args[1:]
    admission_ack_registry=bool(not prior_namespace and not seal_successor and not seal_chain and not chain_archive and not signed_chain_archive and not chain_archive_admission and not admission_package and not signed_admission and args and args[0]=="evidence-admission-ack-registry")
    if admission_ack_registry:
        if native:return refuse("NATIVE_ADMISSION_ACK_REGISTRY_NOT_ADMITTED")
        args=args[1:]
    admission_conflict=bool(not prior_namespace and not seal_successor and not seal_chain and not chain_archive and not signed_chain_archive and not chain_archive_admission and not admission_package and not signed_admission and not admission_ack_registry and args and args[0]=="evidence-admission-conflict-journal")
    admission_seal=bool(not prior_namespace and not seal_successor and not seal_chain and not chain_archive and not signed_chain_archive and not chain_archive_admission and not admission_package and not signed_admission and not admission_ack_registry and not admission_conflict and args and args[0]=="evidence-admission-journal-seal")
    if admission_conflict or admission_seal:
        if native:return refuse("NATIVE_ADMISSION_CONFLICT_NOT_ADMITTED")
        args=args[1:]
    routes = ADMISSION_CONFLICT_ROUTES if admission_conflict else ADMISSION_SEAL_ROUTES if admission_seal else ADMISSION_ACK_REGISTRY_ROUTES if admission_ack_registry else ADMISSION_PACKAGE_ROUTES if admission_package else SIGNED_ADMISSION_ROUTES if signed_admission else CHAIN_ARCHIVE_ADMISSION_ROUTES if chain_archive_admission else SIGNED_CHAIN_ARCHIVE_ROUTES if signed_chain_archive else CHAIN_ARCHIVE_ROUTES if chain_archive else SEAL_CHAIN_ROUTES if seal_chain else SEAL_SUCCESSOR_ROUTES if seal_successor else SEAL_CONTINUITY_ROUTES if seal_continuity else JOURNAL_SEAL_ROUTES if journal_seal else CONFLICT_JOURNAL_ROUTES if conflict_journal else ACK_REGISTRY_ROUTES if ack_registry else ACK_ROUTES if acknowledgment else BOUND_RECEPTION_ROUTES if bound_reception else RECEPTION_ROUTES if reception else TRANSFER_ROUTES if transfer else ARCHIVE_ROUTES if archive else RESERVATION_ROUTES if reservation else CUSTODY_ROUTES if custody else RECOVERY_ROUTES if recovery else LIFECYCLE_ROUTES if lifecycle else TRUST_ROUTES if trust else ROUTES
    if not args or args[0] not in routes:
        return refuse("UNKNOWN_OPERATION")
    script, action, required, _ = routes[args[0]]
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
        if trust and name in ("receiver-minimum-generation", "minimum-generation", "minimum-sequence"):
            bound = 128 if name == "minimum-sequence" else 1000000
            if re.fullmatch(r"[1-9][0-9]{0,6}", value) is None or int(value) > bound:
                return refuse("INVALID_TRUST_FLOOR")
        if lifecycle and name in ("minimum-epoch","minimum-witness-counter"):
            bound = 16 if name == "minimum-epoch" else 2147483647
            if re.fullmatch(r"[1-9][0-9]{0,9}", value) is None or int(value)>bound:
                return refuse("INVALID_LIFECYCLE_FLOOR")
        if lifecycle and name == "witness-url":
            match = re.fullmatch(r"http://127\.0\.0\.1:([0-9]{1,5})/attest",value,re.ASCII)
            if match is None or not 1<=int(match.group(1))<=65535:
                return refuse("WITNESS_URL_LOCAL_LOOPBACK_REQUIRED")
        if recovery and name == "max-in-flight" and value not in ("1","2"):
            return refuse("INVALID_CONCURRENCY_BOUND")
        if custody and name in ("old-pin","suffix-pin","new-pin","engine-pin","source-pin") and re.fullmatch(r"[0-9a-f]{64}",value) is None:
            return refuse("INVALID_PIN_FORMAT")
        if custody and name == "workers" and value not in ("1","2"):
            return refuse("INVALID_CONCURRENCY_BOUND")
        if custody and name == "consent" and value != "EXECUTE_REMAINING_NATIVE_RESEARCH_TASKS":
            return refuse("EXPLICIT_RESEARCH_EXECUTION_REQUIRED")
        if reservation and name.endswith("-pin") and re.fullmatch(r"[0-9a-f]{64}",value) is None:
            return refuse("INVALID_PIN_FORMAT")
        if reservation and name == "workers" and value not in ("1","2"):
            return refuse("INVALID_CONCURRENCY_BOUND")
        if reservation and name == "consent" and value != "EXECUTE_REMAINING_NATIVE_RESEARCH_TASKS":
            return refuse("EXPLICIT_RESEARCH_EXECUTION_REQUIRED")
        if archive and name.endswith("-pin") and re.fullmatch(r"[0-9a-f]{64}",value) is None:
            return refuse("INVALID_PIN_FORMAT")
        if transfer and (name.endswith("-pin") or name == "nonce") and re.fullmatch(r"[0-9a-f]{64}",value) is None:
            return refuse("INVALID_PIN_FORMAT")
        if reception and (name.endswith("-pin") or name == "nonce") and re.fullmatch(r"[0-9a-f]{64}",value) is None:
            return refuse("INVALID_PIN_FORMAT")
        if bound_reception and (name.endswith("-pin") or name == "nonce") and re.fullmatch(r"[0-9a-f]{64}",value) is None:
            return refuse("INVALID_PIN_FORMAT")
        if acknowledgment and (name.endswith("-pin") or name == "nonce") and re.fullmatch(r"[0-9a-f]{64}",value) is None:
            return refuse("INVALID_PIN_FORMAT")
        if (ack_registry or conflict_journal) and (name.endswith("-pin") or name == "nonce") and re.fullmatch(r"[0-9a-f]{64}",value) is None:
            return refuse("INVALID_PIN_FORMAT")
        if (journal_seal or seal_continuity or seal_successor or seal_chain) and name.endswith("-pin") and re.fullmatch(r"[0-9a-f]{64}",value) is None:
            return refuse("INVALID_PIN_FORMAT")
        if admission_seal and name=="journal-id" and re.fullmatch(r"[0-9a-f]{64}",value) is None:
            return refuse("INVALID_PIN_FORMAT")
        if (chain_archive or signed_chain_archive or chain_archive_admission or admission_package or signed_admission or admission_ack_registry or admission_conflict or admission_seal) and (name.endswith("-pin") or name=="nonce") and re.fullmatch(r"[0-9a-f]{64}",value) is None:
            return refuse("INVALID_PIN_FORMAT")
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
    if recovery and args[0] == "concurrent-dag":
        # The historic APP023 accepts a plan path, not an external plan pin.
        # Pin the exact bounded bytes and delegate a private immutable-by-contract
        # snapshot; no caller-selected code, no additional scheduling engine.
        from hashlib import sha256
        from tempfile import TemporaryDirectory
        plan = Path(supplied["plan"])
        try:
            if plan.is_symlink() or not plan.is_file() or plan.stat().st_size>32768:
                return refuse("DAG_PLAN_NOT_BOUNDED_REGULAR_FILE")
            with plan.open("rb") as handle:
                raw=handle.read(32769)
            if not raw or len(raw)>32768:
                return refuse("DAG_PLAN_NOT_BOUNDED_REGULAR_FILE")
            if sha256(raw).hexdigest()!=supplied["expected-plan-sha256"]:
                return refuse("PLAN_PIN_MISMATCH")
            with TemporaryDirectory(prefix="nordoi-app070-pinned-plan-") as temp:
                snapshot=Path(temp)/"plan.json"
                snapshot.write_bytes(raw)
                snapshot.chmod(0o400)
                child=[sys.executable,"-I","-B","-S",str(target)]
                for name in required:
                    if name=="expected-plan-sha256":continue
                    child.extend(("--"+name,str(snapshot) if name=="plan" else supplied[name]))
                try:
                    result=subprocess.run(child,stdin=subprocess.DEVNULL,shell=False)
                except (OSError,KeyboardInterrupt):
                    # An attempted native effect is not safe to retry.
                    return 3
                return result.returncode if result.returncode in (0,2,3) else 3
        except OSError:
            return 3
    child = [sys.executable, "-I", "-B", "-S", str(target)]
    # APP070 R2-FIX1: isolated live receiver imports one pinned historical
    # sibling explicitly; do not extend the caller's module search path.
    if script == "app022_live_freshness_witness/receiver_app022.py":
        child = [sys.executable, "-I", "-B", "-S", "-c",
                 "import hashlib\nimport importlib.util\nfrom pathlib import Path\nimport runpy\nimport sys\ntarget = Path(sys.argv[1])\nwitness = target.parent / \"witness_app022.py\"\nif (not target.is_file() or target.is_symlink() or target.resolve(strict=True) != target\n        or not witness.is_file() or witness.is_symlink()\n        or witness.resolve(strict=True) != witness):\n    raise SystemExit(3)\nwith witness.open(\"rb\") as f:\n    raw = f.read(131073)\nif len(raw) > 131072 or hashlib.sha256(raw).hexdigest() != \"1c5c58581f440f6b9db0d9055e2b5712a924597bfa0c1b5eedfa2fe2ef1e68ce\":\n    raise SystemExit(3)\nspec = importlib.util.spec_from_file_location(\"witness_app022\", str(witness))\nif spec is None or spec.loader is None or \"witness_app022\" in sys.modules:\n    raise SystemExit(3)\nmodule = importlib.util.module_from_spec(spec)\nsys.modules[\"witness_app022\"] = module\nexec(compile(raw, str(witness), \"exec\"), module.__dict__)\nsys.argv = sys.argv[1:]\nrunpy.run_path(str(target), run_name=\"__main__\")\n", str(target)]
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
