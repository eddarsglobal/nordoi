# APP-068-R2 — Unified Agent Runtime Interface (research candidate)

Single fixed CLI facade over APP006–015. Run from the repository with an existing Python 3 interpreter:

```sh
python3 -I -B -S examples/apps/app068_unified_runtime/agent_runtime.py catalog
```

The catalog describes 17 operations and exact required flags. Invoke the selected operation with the flags listed. The trusted caller supplies all paths, grants and separately obtained pins. Do not copy trust pins from an untrusted sender or derive authority from a plan. Example: `audit-batch --batch-root /trusted/outputs --receipts /trusted/receipts.jsonl`. Historical native JSON/JSONL output and exit codes 0/2/3 are retained; a wrapper error uses a separate dispatch schema, and abnormal delegate outcomes are not promoted. No extra positive receipt is added to native event streams. No shell, arbitrary script, inferred grant, retries, or automatic fallback. Existing native replay may recompute historical tasks in private temporary storage; ordinary resume only handles remaining tasks. The facade uses Python dispatch over the existing Rust binary, not a fully native Rust scheduler, OS sandbox, independent attestation, authenticated pin provenance or production admission. The 397 previously tested U02 cases are reused by exact file identity, not counted as new R2 executions. APP-068 C20 remains pending.