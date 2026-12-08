//! APP068 R4 research-only native DAG, checkpoint and verified suffix.
//! Reuse APP004 capture and the existing SHA256 implementation; no Python,
//! extra process, external dependency, new grant or automatic recovery.
use super::agent_request::RequestCursor as Cursor;
use super::*;
#[path = "../../effect_audit/hash.rs"]
pub(super) mod hash;

const PLAN_LIMIT: usize = 32768;
const ENGINE_LIMIT: usize = 134217728;
const SOURCE_LIMIT: usize = 1048576;
type R<T> = Result<T, &'static str>;

#[derive(Debug)]
struct Node {
    key: u32,
    deps: Vec<usize>,
    gate: String,
}
fn require(ok: bool, reason: &'static str) -> R<()> {
    if ok {
        Ok(())
    } else {
        Err(reason)
    }
}
fn byte(c: &mut Cursor<'_>, b: u8) -> R<()> {
    c.whitespace();
    require(c.take(b), "DAG_INVALID_JSON")
}
fn string(c: &mut Cursor<'_>) -> R<String> {
    c.whitespace();
    c.quoted_string()
}
fn number(c: &mut Cursor<'_>) -> R<u32> {
    c.whitespace();
    c.u32_number()
}
fn deps(c: &mut Cursor<'_>) -> R<Vec<usize>> {
    byte(c, b'[')?;
    let mut result = Vec::new();
    c.whitespace();
    if c.take(b']') {
        return Ok(result);
    }
    loop {
        require(result.len() < 8, "DAG_TOO_MANY_DEPENDENCIES")?;
        result.push(number(c)? as usize);
        c.whitespace();
        if c.take(b']') {
            return Ok(result);
        }
        byte(c, b',')?;
    }
}
fn node(c: &mut Cursor<'_>, index: usize) -> R<Node> {
    byte(c, b'{')?;
    let mut key = None;
    let mut dependencies = None;
    let mut gate = None;
    for i in 0..3 {
        if i > 0 {
            byte(c, b',')?;
        }
        let name = string(c)?;
        byte(c, b':')?;
        match name.as_str() {
            "key_code" if key.is_none() => key = Some(number(c)?),
            "depends_on" if dependencies.is_none() => dependencies = Some(deps(c)?),
            "gate" if gate.is_none() => gate = Some(string(c)?),
            _ => return Err("DAG_NODE_FIELDS_INVALID"),
        }
    }
    byte(c, b'}')?;
    let node = Node {
        key: key.ok_or("DAG_KEY_MISSING")?,
        deps: dependencies.ok_or("DAG_DEPS_MISSING")?,
        gate: gate.ok_or("DAG_GATE_MISSING")?,
    };
    require(
        matches!(
            node.gate.as_str(),
            "always"
                | "all_committed"
                | "all_approved"
                | "all_rejected"
                | "any_approved"
                | "any_rejected"
        ),
        "DAG_GATE_INVALID",
    )?;
    require(
        (node.gate == "always") == node.deps.is_empty(),
        "DAG_GATE_DEPENDENCIES_CONTRADICT",
    )?;
    let mut last = 0;
    for &d in &node.deps {
        require(d > last && d < index, "DAG_REFERENCE_NOT_PRIOR_ASCENDING")?;
        last = d;
    }
    Ok(node)
}
fn nodes(c: &mut Cursor<'_>) -> R<Vec<Node>> {
    byte(c, b'[')?;
    let mut result = Vec::new();
    loop {
        require(result.len() < 8, "DAG_NODE_COUNT_INVALID")?;
        result.push(node(c, result.len() + 1)?);
        c.whitespace();
        if c.take(b']') {
            return Ok(result);
        }
        byte(c, b',')?;
    }
}
fn parse(raw: &[u8]) -> R<Vec<Node>> {
    require(
        !raw.is_empty() && raw.len() <= PLAN_LIMIT,
        "DAG_PLAN_SIZE_INVALID",
    )?;
    let text = std::str::from_utf8(raw).map_err(|_| "DAG_INVALID_UTF8")?;
    let mut c = Cursor::new(text);
    byte(&mut c, b'{')?;
    let mut schema = false;
    let mut result = None;
    for i in 0..2 {
        if i > 0 {
            byte(&mut c, b',')?;
        }
        let key = string(&mut c)?;
        byte(&mut c, b':')?;
        match key.as_str() {
            "schema" if !schema => {
                require(
                    string(&mut c)? == "NORDOI_AGENT_DAG_V1",
                    "DAG_SCHEMA_INVALID",
                )?;
                schema = true;
            }
            "nodes" if result.is_none() => result = Some(nodes(&mut c)?),
            _ => return Err("DAG_FIELDS_INVALID"),
        }
    }
    byte(&mut c, b'}')?;
    c.whitespace();
    require(
        c.peek().is_none() && schema,
        "DAG_TRAILING_OR_MISSING_SCHEMA",
    )?;
    result.ok_or("DAG_NODES_MISSING")
}
fn enabled(n: &Node, decisions: &[Option<u8>]) -> bool {
    let mut d = n.deps.iter().map(|&i| decisions[i - 1]);
    match n.gate.as_str() {
        "always" => true,
        "all_committed" => d.all(|v| v.is_some()),
        "all_approved" => d.all(|v| v == Some(1)),
        "all_rejected" => d.all(|v| v == Some(0)),
        "any_approved" => d.any(|v| v == Some(1)),
        "any_rejected" => d.any(|v| v == Some(0)),
        _ => false,
    }
}
pub(super) fn bounded_file(path: &Path, max: usize) -> R<Vec<u8>> {
    let meta = fs::symlink_metadata(path).map_err(|_| "REGULAR_FILE_REQUIRED")?;
    require(
        meta.is_file() && !meta.file_type().is_symlink() && meta.len() <= max as u64,
        "FILE_BOUND_OR_TYPE",
    )?;
    let mut bytes = Vec::new();
    File::open(path)
        .map_err(|_| "FILE_OPEN_FAILED")?
        .take(max as u64 + 1)
        .read_to_end(&mut bytes)
        .map_err(|_| "FILE_READ_FAILED")?;
    require(bytes.len() <= max, "FILE_BOUND_EXCEEDED")?;
    Ok(bytes)
}
fn real_dir(path: &Path) -> R<()> {
    let meta = fs::symlink_metadata(path).map_err(|_| "DIRECTORY_REQUIRED")?;
    require(
        meta.is_dir() && !meta.file_type().is_symlink(),
        "DIRECTORY_TYPE_INVALID",
    )
}
pub(super) fn exact_names(path: &Path, names: &[&str]) -> bool {
    if real_dir(path).is_err() {
        return false;
    }
    let Ok(items) = fs::read_dir(path) else {
        return false;
    };
    let mut observed = BTreeSet::new();
    for item in items {
        let Ok(item) = item else {
            return false;
        };
        let Ok(name) = item.file_name().into_string() else {
            return false;
        };
        if !names.contains(&name.as_str()) || !observed.insert(name) {
            return false;
        }
    }
    observed.len() == names.len()
}
fn collect(
    root: &Path,
    dir: &Path,
    files: &mut Vec<(String, PathBuf)>,
    dirs: &mut usize,
    depth: usize,
) -> R<()> {
    require(depth <= 32 && *dirs < 256, "SOURCE_DIRECTORY_BOUND")?;
    *dirs += 1;
    for item in fs::read_dir(dir).map_err(|_| "SOURCE_LIST_FAILED")? {
        let path = item.map_err(|_| "SOURCE_LIST_FAILED")?.path();
        let meta = fs::symlink_metadata(&path).map_err(|_| "SOURCE_META_FAILED")?;
        require(!meta.file_type().is_symlink(), "SOURCE_SYMLINK_DENIED")?;
        if meta.is_dir() {
            collect(root, &path, files, dirs, depth + 1)?;
        } else {
            require(
                meta.is_file() && files.len() < 64,
                "SOURCE_FILE_COUNT_OR_TYPE",
            )?;
            let relative = path
                .strip_prefix(root)
                .map_err(|_| "SOURCE_RELATIVE_PATH")?;
            let name = relative
                .components()
                .map(|c| c.as_os_str().to_str().ok_or("SOURCE_NAME_UTF8"))
                .collect::<R<Vec<_>>>()?
                .join("/");
            require(name.len() <= 4096, "SOURCE_PATH_TOO_LONG")?;
            files.push((name, path));
        }
    }
    Ok(())
}
fn source_hash(root: &Path) -> R<String> {
    real_dir(root)?;
    let mut files = Vec::new();
    collect(root, root, &mut files, &mut 0, 0)?;
    require(!files.is_empty(), "SOURCE_EMPTY")?;
    files.sort_by(|a, b| a.0.cmp(&b.0));
    let mut total = 0usize;
    let mut input = b"NORDOI_APP007_SOURCE_TREE_V1\0".to_vec();
    for (name, path) in files {
        let content = bounded_file(&path, SOURCE_LIMIT)?;
        total += content.len();
        require(total <= SOURCE_LIMIT, "SOURCE_TOO_LARGE")?;
        input.extend((name.len() as u32).to_be_bytes());
        input.extend(name.as_bytes());
        input.extend((content.len() as u64).to_be_bytes());
        input.extend(hash::sha256(&content));
    }
    Ok(hex_bytes(&hash::sha256(&input)))
}
fn file_hash(p: &Path, max: usize) -> R<String> {
    Ok(hex_bytes(&hash::sha256(&bounded_file(p, max)?)))
}
fn pin(p: &OsStr) -> R<String> {
    let s = p.to_str().ok_or("PIN_UTF8")?;
    require(
        s.len() == 64
            && s.bytes()
                .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)),
        "PIN_FORMAT",
    )?;
    Ok(s.to_owned())
}
fn error(code: &str, status: &str, publication: &str, exit: u8) -> u8 {
    let out=format!("{{\"schema\":\"NORDOI_AGENT_DAG_NATIVE_ERROR_V1\",\"status\":\"{status}\",\"error_code\":\"{code}\",\"publication\":\"{publication}\"}}\n");
    if write_stdout(out.as_bytes()).is_err() {
        return 3;
    }
    exit
}

// Strict bounded receipt decoder: no duplicate fields, unknown value types,
// unbounded recursion, float coercion or untrusted authority.
#[derive(Debug)]
enum Value {
    S(String),
    N(u32),
    A(Vec<Value>),
    O(BTreeMap<String, Value>),
}
fn value(c: &mut Cursor<'_>, depth: usize) -> R<Value> {
    require(depth < 12, "PREFIX_DEPTH")?;
    c.whitespace();
    match c.peek() {
        Some(b'"') => Ok(Value::S(string(c)?)),
        Some(b'0'..=b'9') => Ok(Value::N(number(c)?)),
        Some(b'[') => {
            byte(c, b'[')?;
            let mut a = Vec::new();
            c.whitespace();
            if c.take(b']') {
                return Ok(Value::A(a));
            }
            loop {
                require(a.len() < 64, "PREFIX_ARRAY_BOUND")?;
                a.push(value(c, depth + 1)?);
                c.whitespace();
                if c.take(b']') {
                    break;
                }
                byte(c, b',')?;
            }
            Ok(Value::A(a))
        }
        Some(b'{') => {
            byte(c, b'{')?;
            let mut m = BTreeMap::new();
            c.whitespace();
            if c.take(b'}') {
                return Ok(Value::O(m));
            }
            loop {
                require(m.len() < 32, "PREFIX_OBJECT_BOUND")?;
                let key = string(c)?;
                byte(c, b':')?;
                require(!m.contains_key(&key), "PREFIX_DUPLICATE_KEY")?;
                m.insert(key, value(c, depth + 1)?);
                c.whitespace();
                if c.take(b'}') {
                    break;
                }
                byte(c, b',')?;
            }
            Ok(Value::O(m))
        }
        _ => Err("PREFIX_JSON_TYPE"),
    }
}
type Obj = BTreeMap<String, Value>;
fn obj(v: &Value) -> R<&Obj> {
    if let Value::O(o) = v {
        Ok(o)
    } else {
        Err("PREFIX_OBJECT_REQUIRED")
    }
}
fn get<'a>(o: &'a Obj, k: &str) -> R<&'a Value> {
    o.get(k).ok_or("PREFIX_FIELD_MISSING")
}
fn strval(v: &Value) -> R<&str> {
    if let Value::S(s) = v {
        Ok(s)
    } else {
        Err("PREFIX_STRING_REQUIRED")
    }
}
fn num(v: &Value) -> R<u32> {
    if let Value::N(n) = v {
        Ok(*n)
    } else {
        Err("PREFIX_INTEGER_REQUIRED")
    }
}
fn arr(v: &Value) -> R<&[Value]> {
    if let Value::A(a) = v {
        Ok(a)
    } else {
        Err("PREFIX_ARRAY_REQUIRED")
    }
}
fn field<'a>(o: &'a Obj, k: &str) -> R<&'a str> {
    strval(get(o, k)?)
}
fn keys(o: &Obj, expected: &[&str]) -> R<()> {
    require(
        o.len() == expected.len() && expected.iter().all(|k| o.contains_key(*k)),
        "PREFIX_FIELDS_INVALID",
    )
}
fn eq(o: &Obj, k: &str, s: &str) -> R<()> {
    require(field(o, k)? == s, "PREFIX_STRING_MISMATCH")
}
fn hex_shape(s: &str, n: Option<usize>) -> bool {
    !s.is_empty()
        && s.len().is_multiple_of(2)
        && n.is_none_or(|x| s.len() == x)
        && s.bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}
fn verify_receipt(v: &Value, n: &Node, decision: u8, root: &Path, index: usize) -> R<()> {
    let o = obj(v)?;
    keys(
        o,
        &[
            "schema",
            "status",
            "entry_module",
            "key_code",
            "module_count",
            "decision",
            "selected",
            "bundle",
            "files",
            "authority",
            "publication",
            "partial_final_state",
            "crash_durability",
            "rule_receipt_hex",
            "bundle_receipt_sha256",
        ],
    )?;
    for (k, v) in [
        ("schema", "NORDOI_AGENT_BUNDLE_RESULT_V1"),
        ("status", "COMMITTED"),
        ("entry_module", "app.main"),
        ("bundle", "quality-decision"),
        ("publication", "DIRECTORY_RENAME"),
        ("partial_final_state", "FORBIDDEN"),
        ("crash_durability", "UNCLAIMED"),
        (
            "selected",
            if decision == 1 {
                "approved"
            } else {
                "rejected"
            },
        ),
    ] {
        eq(o, k, v)?;
    }
    require(
        num(get(o, "key_code")?)? == n.key
            && num(get(o, "module_count")?)? == 2
            && num(get(o, "decision")?)? == u32::from(decision),
        "PREFIX_RECEIPT_BINDING",
    )?;
    let auth = obj(get(o, "authority")?)?;
    keys(auth, &["mode", "grant_count", "ambient", "overwrite"])?;
    eq(auth, "mode", "EXPLICIT")?;
    eq(auth, "ambient", "NONE")?;
    eq(auth, "overwrite", "DENIED")?;
    require(num(get(auth, "grant_count")?)? == 2, "PREFIX_AUTHORITY")?;
    require(
        hex_shape(field(o, "rule_receipt_hex")?, None)
            && hex_shape(field(o, "bundle_receipt_sha256")?, Some(64)),
        "PREFIX_PROOF_SHAPE",
    )?;
    let job = root.join(format!("job-{index:04}"));
    let bundle = job.join("quality-decision");
    require(
        exact_names(&job, &["quality-decision"])
            && exact_names(&bundle, &["decision.txt", "report.txt"]),
        "PREFIX_FILE_SET",
    )?;
    let files = arr(get(o, "files")?)?;
    require(files.len() == 2, "PREFIX_FILE_COUNT")?;
    let mut names = BTreeSet::new();
    for f in files {
        let f = obj(f)?;
        keys(f, &["name", "bytes", "content", "proof_sha256"])?;
        let name = field(f, "name")?;
        require(
            matches!(name, "decision.txt" | "report.txt") && names.insert(name),
            "PREFIX_FILE_NAME",
        )?;
        let content = field(f, "content")?.as_bytes();
        require(
            content.len() <= 65_536
                && num(get(f, "bytes")?)? as usize == content.len()
                && hex_shape(field(f, "proof_sha256")?, Some(64)),
            "PREFIX_FILE_RECEIPT",
        )?;
        require(
            bounded_file(&bundle.join(name), 65_536)? == content,
            "PREFIX_FILE_CONTENT",
        )?;
    }
    Ok(())
}
fn verify_prefix(
    raw: &[u8],
    nodes: &[Node],
    plan: &str,
    root: &Path,
) -> R<(Vec<Option<u8>>, bool)> {
    require(
        !raw.is_empty() && raw.len() <= 524_288 && raw.ends_with(b"\n"),
        "PREFIX_BOUNDS",
    )?;
    let crlf = raw.ends_with(b"\r\n");
    let mut decisions = Vec::new();
    let mut jobs = Vec::new();
    for line in raw[..raw.len() - 1].split(|b| *b == b'\n') {
        require(decisions.len() + 1 < nodes.len(), "PREFIX_MUST_BE_PROPER")?;
        let line = if crlf {
            line.strip_suffix(b"\r").ok_or("PREFIX_NEWLINE")?
        } else {
            line
        };
        require(!line.is_empty() && !line.contains(&b'\r'), "PREFIX_LINE")?;
        let text = std::str::from_utf8(line).map_err(|_| "PREFIX_UTF8")?;
        let mut c = Cursor::new(text);
        let v = value(&mut c, 0)?;
        c.whitespace();
        require(c.peek().is_none(), "PREFIX_TRAILING")?;
        let o = obj(&v)?;
        let index = decisions.len() + 1;
        let n = &nodes[index - 1];
        eq(o, "schema", "NORDOI_AGENT_DAG_EVENT_V1")?;
        eq(o, "gate", &n.gate)?;
        eq(o, "plan_sha256", plan)?;
        require(num(get(o, "step")?)? as usize == index, "PREFIX_STEP")?;
        let dep = arr(get(o, "depends_on")?)?;
        require(dep.len() == n.deps.len(), "PREFIX_DEPENDENCIES")?;
        for (x, y) in dep.iter().zip(&n.deps) {
            require(num(x)? as usize == *y, "PREFIX_DEPENDENCIES")?;
        }
        let run = enabled(n, &decisions);
        match field(o, "status")? {
            "SKIPPED" => {
                keys(
                    o,
                    &[
                        "schema",
                        "step",
                        "status",
                        "gate",
                        "depends_on",
                        "plan_sha256",
                        "reason",
                    ],
                )?;
                require(!run, "PREFIX_INVALID_SKIP")?;
                eq(o, "reason", "DEPENDENCY_GATE_FALSE")?;
                decisions.push(None);
            }
            "COMMITTED" => {
                keys(
                    o,
                    &[
                        "schema",
                        "step",
                        "status",
                        "gate",
                        "depends_on",
                        "plan_sha256",
                        "job",
                        "decision",
                        "native_receipt",
                    ],
                )?;
                require(run, "PREFIX_GATE_FALSE")?;
                let job = format!("job-{index:04}");
                eq(o, "job", &job)?;
                let d = num(get(o, "decision")?)?;
                require(d <= 1, "PREFIX_DECISION")?;
                verify_receipt(get(o, "native_receipt")?, n, d as u8, root, index)?;
                decisions.push(Some(d as u8));
                jobs.push(job);
            }
            _ => return Err("PREFIX_UNCERTAIN_OR_FAILED"),
        }
    }
    require(!decisions.is_empty(), "PREFIX_EMPTY")?;
    let names = jobs.iter().map(String::as_str).collect::<Vec<_>>();
    require(exact_names(root, &names), "PREFIX_ROOT_INVENTORY")?;
    Ok((decisions, crlf))
}

struct Admission {
    nodes: Vec<Node>,
    plan_hash: String,
    source: PathBuf,
    grant: PathBuf,
    engine: PathBuf,
    engine_pin: String,
    source_pin: String,
    stop: usize,
    plan: PathBuf,
    prefix: Option<(PathBuf, String)>,
    prior: Vec<Option<u8>>,
    crlf: bool,
    audit: Option<(PathBuf, String)>,
}
fn admit(a: &[std::ffi::OsString]) -> R<Admission> {
    require(matches!(a.len(), 11 | 13 | 15), "DAG_ARGUMENT_COUNT")?;
    for (i, key) in [
        (3, "--grant-output-dir"),
        (5, "--expected-engine-sha256"),
        (7, "--expected-source-sha256"),
        (9, "--expected-plan-sha256"),
    ] {
        require(a[i].as_os_str() == OsStr::new(key), "DAG_ARGUMENT_SYNTAX")?;
    }
    let engine_pin = pin(&a[6])?;
    let source_pin = pin(&a[8])?;
    let plan_pin = pin(&a[10])?;
    let plan_path = PathBuf::from(&a[1]);
    let plan = bounded_file(&plan_path, PLAN_LIMIT)?;
    let plan_hash = hex_bytes(&hash::sha256(&plan));
    require(plan_hash == plan_pin, "PLAN_PIN_MISMATCH")?;
    let nodes = parse(&plan)?;
    let stop = if a.len() == 13 {
        require(
            a[11].as_os_str() == OsStr::new("--stop-after"),
            "CHECKPOINT_FLAG",
        )?;
        let n = a[12]
            .to_str()
            .ok_or("CHECKPOINT_BOUND")?
            .parse::<usize>()
            .map_err(|_| "CHECKPOINT_BOUND")?;
        require(n > 0 && n < nodes.len(), "CHECKPOINT_BOUND")?;
        n
    } else {
        nodes.len()
    };
    let raw_source = Path::new(&a[2]);
    let raw_grant = Path::new(&a[4]);
    real_dir(raw_source)?;
    real_dir(raw_grant)?;
    let source = raw_source.canonicalize().map_err(|_| "SOURCE_RESOLVE")?;
    let grant = raw_grant.canonicalize().map_err(|_| "GRANT_RESOLVE")?;
    require(
        !grant.starts_with(&source) && !source.starts_with(&grant),
        "GRANT_OVERLAPS_SOURCE",
    )?;

    let engine = env::current_exe()
        .and_then(|p| p.canonicalize())
        .map_err(|_| "ENGINE_PATH")?;
    require(
        file_hash(&engine, ENGINE_LIMIT)? == engine_pin,
        "ENGINE_PIN_MISMATCH",
    )?;
    require(source_hash(&source)? == source_pin, "SOURCE_PIN_MISMATCH")?;
    let (prefix, prior, crlf) = if a.len() == 15 {
        require(
            a[11].as_os_str() == OsStr::new("--prefix-events")
                && a[13].as_os_str() == OsStr::new("--expected-prefix-sha256"),
            "PREFIX_ARGUMENT_SYNTAX",
        )?;
        let path = PathBuf::from(&a[12]);
        let digest = pin(&a[14])?;
        let raw = bounded_file(&path, 524_288)?;
        require(
            hex_bytes(&hash::sha256(&raw)) == digest,
            "PREFIX_PIN_MISMATCH",
        )?;
        let (prior, crlf) = verify_prefix(&raw, &nodes, &plan_hash, &grant)?;
        (Some((path, digest)), prior, crlf)
    } else {
        require(exact_names(&grant, &[]), "GRANT_NOT_EMPTY")?;
        (None, Vec::new(), false)
    };
    Ok(Admission {
        nodes,
        plan_hash,
        source,
        grant,
        engine,
        engine_pin,
        source_pin,
        stop,
        plan: plan_path,
        prefix,
        prior,
        crlf,
        audit: None,
    })
}
fn execute(a: Admission) -> u8 {
    let mut decisions = a.prior.clone();
    for (offset, n) in a
        .nodes
        .iter()
        .take(a.stop)
        .enumerate()
        .skip(decisions.len())
    {
        if file_hash(&a.plan, PLAN_LIMIT).ok().as_deref() != Some(&a.plan_hash)
            || a.prefix.as_ref().is_some_and(|(path, digest)| {
                file_hash(path, 524_288).ok().as_deref() != Some(digest.as_str())
            })
            || a.audit.as_ref().is_some_and(|(path, digest)| {
                file_hash(path, 524_288).ok().as_deref() != Some(digest.as_str())
            })
        {
            return error("TRUSTED_INPUT_CHANGED", "ERROR", "UNKNOWN", 3);
        }
        let index = offset + 1;
        let deps = n
            .deps
            .iter()
            .map(usize::to_string)
            .collect::<Vec<_>>()
            .join(",");
        let base=format!("\"schema\":\"NORDOI_AGENT_DAG_EVENT_V1\",\"step\":{index},\"gate\":\"{}\",\"depends_on\":[{deps}],\"plan_sha256\":\"{}\"",n.gate,a.plan_hash);
        let event = if !enabled(n, &decisions) {
            decisions.push(None);
            format!("{{{base},\"status\":\"SKIPPED\",\"reason\":\"DEPENDENCY_GATE_FALSE\"}}\n")
        } else {
            // Check pinned code/source before and after each actual native effect.
            if file_hash(&a.engine, ENGINE_LIMIT).ok().as_deref() != Some(&a.engine_pin)
                || source_hash(&a.source).ok().as_deref() != Some(&a.source_pin)
            {
                return error("PIN_CHANGED_DURING_RUN", "ERROR", "UNKNOWN", 3);
            }
            let name = format!("job-{index:04}");
            let target = a.grant.join(&name);
            if fs::create_dir(&target).is_err() {
                return error("JOB_DIRECTORY_CREATE_FAILED", "ERROR", "UNKNOWN", 3);
            }
            let (decision, receipt) = match app003::capture_agent_bundle(&a.source, n.key, &target)
            {
                Ok(result) => result,
                Err(_) => {
                    return error(
                        "NATIVE_OPERATION_FAILED_OR_UNVERIFIED",
                        "ERROR",
                        "UNKNOWN",
                        3,
                    )
                }
            };
            if file_hash(&a.engine, ENGINE_LIMIT).ok().as_deref() != Some(&a.engine_pin)
                || source_hash(&a.source).ok().as_deref() != Some(&a.source_pin)
            {
                return error("PIN_CHANGED_AFTER_EFFECT", "ERROR", "UNKNOWN", 3);
            }
            decisions.push(Some(decision));
            format!("{{{base},\"status\":\"COMMITTED\",\"job\":\"{name}\",\"decision\":{decision},\"native_receipt\":{}}}\n",receipt.trim_end())
        };
        let event = if a.crlf {
            format!("{}\r\n", event.trim_end_matches('\n'))
        } else {
            event
        };
        if write_stdout(event.as_bytes()).is_err() {
            return 3;
        }
    }
    0
}
pub(super) fn run_cli(arguments: &[std::ffi::OsString]) -> u8 {
    match admit(arguments) {
        Ok(a) => execute(a),
        Err(code) => error(code, "REJECTED", "NOT_STARTED", 2),
    }
}

// New interface only. APP010 is executed independently by a trusted caller.
// A hash binds the received audit report; it is not a signature or proof of
// the identity of the auditor. Recheck actual published bytes in Rust.
fn verify_audit(raw: &[u8], a: &Admission) -> R<()> {
    let s = std::str::from_utf8(raw).map_err(|_| "AUDIT_UTF8")?;
    let mut c = Cursor::new(s);
    let parsed = value(&mut c, 0)?;
    c.whitespace();
    require(c.peek().is_none(), "AUDIT_TRAILING")?;
    let o = obj(&parsed)?;
    keys(
        o,
        &[
            "schema",
            "status",
            "plan_sha256",
            "original_events_sha256",
            "nodes_in_plan",
            "events_checked",
            "committed_jobs_verified",
            "skipped_nodes_verified",
            "verified_jobs",
            "attestation",
            "p27_native_proof",
            "external_pin_authentication",
            "crash_durability",
            "concurrent_host_adversary",
        ],
    )?;
    for (k, v) in [
        ("schema", "NORDOI_AGENT_DAG_AUDIT_V1"),
        ("status", "INCONCLUSIVE"),
        ("plan_sha256", a.plan_hash.as_str()),
        (
            "attestation",
            "READ_ONLY_DAG_AND_REAL_FILE_CONSISTENCY_NOT_SIGNED",
        ),
        (
            "p27_native_proof",
            "SHAPE_ONLY_NOT_CRYPTOGRAPHICALLY_RECOMPUTED",
        ),
        ("external_pin_authentication", "NOT_PERFORMED"),
        ("crash_durability", "UNCLAIMED"),
        ("concurrent_host_adversary", "NOT_COVERED"),
    ] {
        eq(o, k, v)?;
    }
    let (_, prefix_pin) = a.prefix.as_ref().ok_or("AUDIT_PREFIX_REQUIRED")?;
    eq(o, "original_events_sha256", prefix_pin)?;
    let count = a.prior.iter().filter(|x| x.is_some()).count();
    require(
        num(get(o, "nodes_in_plan")?)? as usize == a.nodes.len()
            && num(get(o, "events_checked")?)? as usize == a.prior.len()
            && num(get(o, "committed_jobs_verified")?)? as usize == count
            && num(get(o, "skipped_nodes_verified")?)? as usize == a.prior.len() - count,
        "AUDIT_COUNTS",
    )?;
    let jobs = arr(get(o, "verified_jobs")?)?;
    require(jobs.len() == count, "AUDIT_JOB_COUNT")?;
    let mut job_iter = jobs.iter();
    for (i, d) in a.prior.iter().enumerate() {
        let Some(decision) = d else {
            continue;
        };
        let j = obj(job_iter.next().ok_or("AUDIT_JOB_MISSING")?)?;
        keys(
            j,
            &[
                "job",
                "key_code",
                "decision",
                "bundle_receipt_sha256_unverified",
                "files",
            ],
        )?;
        let name = format!("job-{:04}", i + 1);
        eq(j, "job", &name)?;
        require(
            num(get(j, "key_code")?)? == a.nodes[i].key
                && num(get(j, "decision")?)? == u32::from(*decision),
            "AUDIT_JOB_BINDING",
        )?;
        require(
            hex_shape(field(j, "bundle_receipt_sha256_unverified")?, Some(64)),
            "AUDIT_BUNDLE_SHAPE",
        )?;
        let files = arr(get(j, "files")?)?;
        require(files.len() == 2, "AUDIT_FILES")?;
        let mut names = BTreeSet::new();
        for f in files {
            let f = obj(f)?;
            keys(f, &["name", "size_bytes", "observed_sha256"])?;
            let n = field(f, "name")?;
            require(
                matches!(n, "decision.txt" | "report.txt") && names.insert(n),
                "AUDIT_FILE_NAME",
            )?;
            let actual = bounded_file(
                &a.grant.join(&name).join("quality-decision").join(n),
                65_536,
            )?;
            require(
                num(get(f, "size_bytes")?)? as usize == actual.len(),
                "AUDIT_FILE_SIZE",
            )?;
            eq(f, "observed_sha256", &hex_bytes(&hash::sha256(&actual)))?;
        }
    }
    Ok(())
}
const RUNTIME_CATALOG: &str = r###"{"schema":"NORDOI_AGENT_RUNTIME_NATIVE_V1","status":"CATALOG","operations":[{"name":"audit-batch","legacy_required_flags":["--batch-root","--receipts"],"backend":"LEGACY_EXPLICIT_ONLY"},{"name":"audit-dag","legacy_required_flags":["--dag-root","--events","--plan","--expected-plan-sha256"],"backend":"LEGACY_EXPLICIT_ONLY"},{"name":"checkpoint","legacy_required_flags":["--plan","--expected-plan-sha256","--grant-output-dir","--engine","--source-root","--expected-engine-sha256","--expected-source-sha256","--stop-after"],"backend":"NATIVE_IN_PROCESS","required_flags":["--plan","--source-root","--grant-output-dir","--expected-engine-sha256","--expected-source-sha256","--expected-plan-sha256","--engine","--stop-after"]},{"name":"dag","legacy_required_flags":["--plan","--engine","--source-root","--expected-engine-sha256","--expected-source-sha256","--grant-output-dir"],"backend":"NATIVE_IN_PROCESS","required_flags":["--plan","--source-root","--grant-output-dir","--expected-engine-sha256","--expected-source-sha256","--expected-plan-sha256","--engine"]},{"name":"pack-portable","legacy_required_flags":["--portable-dir","--handoff-dir","--native-root","--expected-handoff-sha256"],"backend":"LEGACY_EXPLICIT_ONLY"},{"name":"replay-batch","legacy_required_flags":["--batch-root","--receipts","--requests","--expected-requests-sha256","--engine","--source-root","--expected-engine-sha256","--expected-source-sha256"],"backend":"LEGACY_EXPLICIT_ONLY"},{"name":"restore-portable","legacy_required_flags":["--portable-dir","--expected-portable-sha256","--restore-root"],"backend":"LEGACY_EXPLICIT_ONLY"},{"name":"restore-replay","legacy_required_flags":["--portable-dir","--expected-portable-sha256","--restore-root","--engine","--source-root","--expected-engine-sha256","--expected-source-sha256"],"backend":"LEGACY_EXPLICIT_ONLY"},{"name":"resume-dag","legacy_required_flags":["--plan","--prefix-events","--expected-prefix-sha256","--expected-plan-sha256","--grant-output-dir","--engine","--source-root","--expected-engine-sha256","--expected-source-sha256"],"backend":"NATIVE_IN_PROCESS","required_flags":["--plan","--source-root","--grant-output-dir","--expected-engine-sha256","--expected-source-sha256","--expected-plan-sha256","--engine","--prefix-events","--expected-prefix-sha256","--audit-report","--expected-audit-sha256"]},{"name":"resume-handoff","legacy_required_flags":["--bundle-dir","--native-root","--expected-seal-sha256","--engine","--source-root","--expected-engine-sha256","--expected-source-sha256"],"backend":"LEGACY_EXPLICIT_ONLY"},{"name":"resume-portable","legacy_required_flags":["--portable-dir","--expected-portable-sha256","--restore-root","--engine","--source-root","--expected-engine-sha256","--expected-source-sha256"],"backend":"LEGACY_EXPLICIT_ONLY"},{"name":"resume-replay","legacy_required_flags":["--portable-dir","--expected-portable-sha256","--restore-root","--engine","--source-root","--expected-engine-sha256","--expected-source-sha256"],"backend":"LEGACY_EXPLICIT_ONLY"},{"name":"seal-handoff","legacy_required_flags":["--bundle-dir","--native-root","--plan","--prefix-events","--expected-plan-sha256"],"backend":"LEGACY_EXPLICIT_ONLY"},{"name":"verify-handoff","legacy_required_flags":["--bundle-dir","--native-root","--expected-seal-sha256"],"backend":"LEGACY_EXPLICIT_ONLY"},{"name":"verify-portable","legacy_required_flags":["--portable-dir","--expected-portable-sha256"],"backend":"LEGACY_EXPLICIT_ONLY"},{"name":"verify-replay","legacy_required_flags":["--portable-dir","--expected-portable-sha256","--engine","--source-root","--expected-engine-sha256","--expected-source-sha256"],"backend":"LEGACY_EXPLICIT_ONLY"},{"name":"workflow","legacy_required_flags":["--plan","--engine","--source-root","--expected-engine-sha256","--expected-source-sha256","--grant-output-dir"],"backend":"LEGACY_EXPLICIT_ONLY"}],"fallback":"NONE","authority":"EXPLICIT_TRUSTED_CALLER_ARGUMENTS_ONLY","resume_audit":"CALLER_PINNED_APP010_REPORT_AND_NATIVE_PREFIX_VERIFICATION","prelaunch_engine_authentication":"TRUSTED_CALLER_REQUIRED","output":"NATIVE_JSONL_OR_REJECTION_ENVELOPE"}"###;
fn runtime_admit(a: &[std::ffi::OsString]) -> R<Admission> {
    require(a.len() >= 2, "RUNTIME_OPERATION_REQUIRED")?;
    let op = a[1].to_str().ok_or("RUNTIME_OPERATION_UTF8")?;
    let mut flags = vec![
        "plan",
        "source-root",
        "grant-output-dir",
        "expected-engine-sha256",
        "expected-source-sha256",
        "expected-plan-sha256",
        "engine",
    ];
    match op {
        "dag" => {}
        "checkpoint" => flags.push("stop-after"),
        "resume-dag" => flags.extend([
            "prefix-events",
            "expected-prefix-sha256",
            "audit-report",
            "expected-audit-sha256",
        ]),
        _ => return Err("NATIVE_OPERATION_NOT_ADMITTED"),
    }
    require(a.len() == 2 + 2 * flags.len(), "RUNTIME_ARGUMENT_COUNT")?;
    let mut supplied = BTreeMap::<String, std::ffi::OsString>::new();
    for pair in a[2..].as_chunks::<2>().0 {
        let key = pair[0]
            .to_str()
            .and_then(|s| s.strip_prefix("--"))
            .ok_or("RUNTIME_FLAG")?;
        require(
            flags.contains(&key) && !supplied.contains_key(key),
            "RUNTIME_UNKNOWN_OR_DUPLICATE_FLAG",
        )?;
        require(
            !pair[1].is_empty() && !pair[1].to_string_lossy().starts_with('-'),
            "RUNTIME_VALUE",
        )?;
        supplied.insert(key.to_owned(), pair[1].clone());
    }
    let get_arg = |key: &str| supplied.get(key).cloned().ok_or("RUNTIME_REQUIRED_FLAG");
    // Match the explicit executable argument to this exact executing binary.
    // The caller must authenticate executable bytes BEFORE starting a process.
    let engine = PathBuf::from(get_arg("engine")?);
    let m = fs::symlink_metadata(&engine).map_err(|_| "RUNTIME_ENGINE_PATH")?;
    require(
        m.is_file() && !m.file_type().is_symlink(),
        "RUNTIME_ENGINE_TYPE",
    )?;
    require(
        engine.canonicalize().map_err(|_| "RUNTIME_ENGINE_PATH")?
            == env::current_exe()
                .and_then(|p| p.canonicalize())
                .map_err(|_| "RUNTIME_SELF_PATH")?,
        "RUNTIME_ENGINE_IDENTITY",
    )?;
    let mut ordered = vec![
        "agent-dag-native".into(),
        get_arg("plan")?,
        get_arg("source-root")?,
    ];
    for key in [
        "grant-output-dir",
        "expected-engine-sha256",
        "expected-source-sha256",
        "expected-plan-sha256",
    ] {
        ordered.push(format!("--{key}").into());
        ordered.push(get_arg(key)?);
    }
    if op == "checkpoint" {
        ordered.push("--stop-after".into());
        ordered.push(get_arg("stop-after")?);
    }
    if op == "resume-dag" {
        for key in ["prefix-events", "expected-prefix-sha256"] {
            ordered.push(format!("--{key}").into());
            ordered.push(get_arg(key)?);
        }
    }
    let mut admitted = admit(&ordered)?;
    if op == "resume-dag" {
        let path = PathBuf::from(get_arg("audit-report")?);
        let digest = pin(&get_arg("expected-audit-sha256")?)?;
        let raw = bounded_file(&path, 524_288)?;
        require(
            hex_bytes(&hash::sha256(&raw)) == digest,
            "AUDIT_PIN_MISMATCH",
        )?;
        verify_audit(&raw, &admitted)?;
        admitted.audit = Some((path, digest));
    }
    Ok(admitted)
}
pub(super) fn run_runtime_cli(a: &[std::ffi::OsString]) -> u8 {
    if a.len() == 2 && a[1].as_os_str() == OsStr::new("catalog") {
        return if write_stdout(format!("{RUNTIME_CATALOG}\n").as_bytes()).is_ok() {
            0
        } else {
            3
        };
    }
    match runtime_admit(a) {
        Ok(admitted) => execute(admitted),
        Err(code) => error(code, "REJECTED", "NOT_STARTED", 2),
    }
}
