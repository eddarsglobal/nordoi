//! APP069 R3: read-only receiver policy and roster validation.
//! Never admits a package or native effect; no signing or subprocess.
use super::agent_dag::{bounded_file, hash};
use super::agent_request::RequestCursor as Cursor;
use super::{hex_bytes, write_stdout};
use std::collections::BTreeMap;
use std::ffi::OsString;
use std::path::Path;

type R<T> = Result<T, &'static str>;
const POLICY: &str = "NORDOI_AGENT_RECEIVER_POLICY_V1";
const ROSTER: &str = "NORDOI_AGENT_RECEIVER_REVOCATION_ROSTER_V1";
const RESULT: &str = "NORDOI_AGENT_NATIVE_TRUST_VALIDATION_V1";
const ACTIONS: [&str; 4] = ["inspect", "restore", "resume", "verify"];

fn need(ok: bool, code: &'static str) -> R<()> {
    if ok {
        Ok(())
    } else {
        Err(code)
    }
}
fn pin(s: &str) -> bool {
    s.len() == 64
        && s.bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}
fn safe(s: &str) -> bool {
    !s.is_empty()
        && s.bytes()
            .all(|b| b.is_ascii_alphanumeric() || b"._-".contains(&b))
}
fn token(c: &mut Cursor<'_>, b: u8) -> R<()> {
    c.whitespace();
    need(c.take(b), "TRUST_JSON_SYNTAX")
}
fn string(c: &mut Cursor<'_>) -> R<String> {
    c.whitespace();
    let s = c.quoted_string()?;
    need(safe(&s), "TRUST_STRING_FORMAT")?;
    Ok(s)
}
#[derive(Debug)]
enum Value {
    S(String),
    N(u32),
    A(Vec<String>),
    Null,
}
fn parse(raw: &[u8]) -> R<BTreeMap<String, Value>> {
    let source = std::str::from_utf8(raw).map_err(|_| "TRUST_UTF8")?;
    let mut c = Cursor::new(source);
    token(&mut c, b'{')?;
    let mut m = BTreeMap::new();
    loop {
        need(m.len() < 12, "TRUST_FIELDS_BOUND")?;
        let key = string(&mut c)?;
        token(&mut c, b':')?;
        c.whitespace();
        let v = match c.peek() {
            Some(b'"') => Value::S(string(&mut c)?),
            Some(b'0'..=b'9') => Value::N(c.u32_number()?),
            Some(b'n') => {
                for b in b"null" {
                    need(c.take(*b), "TRUST_NULL")?;
                }
                Value::Null
            }
            Some(b'[') => {
                token(&mut c, b'[')?;
                let mut a = Vec::new();
                c.whitespace();
                if !c.take(b']') {
                    loop {
                        need(a.len() < 32, "TRUST_ARRAY_BOUND")?;
                        a.push(string(&mut c)?);
                        c.whitespace();
                        if c.take(b']') {
                            break;
                        }
                        token(&mut c, b',')?;
                    }
                }
                Value::A(a)
            }
            _ => return Err("TRUST_JSON_TYPE"),
        };
        need(m.insert(key, v).is_none(), "TRUST_DUPLICATE_FIELD")?;
        c.whitespace();
        if c.take(b'}') {
            break;
        }
        token(&mut c, b',')?;
    }
    c.whitespace();
    need(c.peek().is_none(), "TRUST_TRAILING_BYTES")?;
    // Allowed strings are ASCII tokens, so quoting them needs no escaping.
    let fields = m
        .iter()
        .map(|(k, v)| {
            let v = match v {
                Value::S(s) => format!("\"{s}\""),
                Value::N(n) => n.to_string(),
                Value::Null => "null".to_owned(),
                Value::A(a) => format!(
                    "[{}]",
                    a.iter()
                        .map(|x| format!("\"{x}\""))
                        .collect::<Vec<_>>()
                        .join(",")
                ),
            };
            format!("\"{k}\":{v}")
        })
        .collect::<Vec<_>>();
    need(
        format!("{{{}}}\n", fields.join(",")).as_bytes() == raw,
        "TRUST_NOT_CANONICAL",
    )?;
    Ok(m)
}
type Obj = BTreeMap<String, Value>;
fn get<'a>(m: &'a Obj, k: &str) -> R<&'a Value> {
    m.get(k).ok_or("TRUST_MISSING_FIELD")
}
fn text<'a>(m: &'a Obj, k: &str) -> R<&'a str> {
    if let Value::S(s) = get(m, k)? {
        Ok(s)
    } else {
        Err("TRUST_STRING_REQUIRED")
    }
}
fn array<'a>(m: &'a Obj, k: &str) -> R<&'a [String]> {
    if let Value::A(a) = get(m, k)? {
        Ok(a)
    } else {
        Err("TRUST_ARRAY_REQUIRED")
    }
}
fn exact(m: &Obj, keys: &[&str]) -> R<()> {
    need(
        m.len() == keys.len() && keys.iter().all(|k| m.contains_key(*k)),
        "TRUST_SCHEMA_FIELDS",
    )
}
fn authority(m: &Obj) -> R<()> {
    need(
        text(m, "release")? == "RESEARCH_ONLY"
            && text(m, "pin_origin")? == "RECEIVER_SUPPLIED_NOT_EXTERNALLY_ATTESTED"
            && text(m, "signature")? == "NOT_PRESENT"
            && text(m, "production")? == "NOT_AUTHORIZED",
        "TRUST_AUTHORITY_CLAIM",
    )
}
fn load(path: &Path, expected: &str, max: usize) -> R<Obj> {
    need(pin(expected), "TRUST_PIN_FORMAT")?;
    let raw = bounded_file(path, max)?;
    need(
        hex_bytes(&hash::sha256(&raw)) == expected,
        "TRUST_PIN_MISMATCH",
    )?;
    parse(&raw)
}
fn policy(path: &Path, expected: &str, action: &str) -> R<Obj> {
    need(ACTIONS.contains(&action), "TRUST_ACTION_INVALID")?;
    let m = load(path, expected, 4096)?;
    exact(
        &m,
        &[
            "schema",
            "policy_id",
            "engine_sha256",
            "source_tree_sha256",
            "portable_sha256",
            "plan_sha256",
            "allowed_actions",
            "release",
            "pin_origin",
            "signature",
            "production",
        ],
    )?;
    need(text(&m, "schema")? == POLICY, "TRUST_POLICY_SCHEMA")?;
    let id = text(&m, "policy_id")?;
    need(
        id.len() <= 64 && id.as_bytes().first().is_some_and(u8::is_ascii_alphanumeric),
        "TRUST_POLICY_ID",
    )?;
    for k in [
        "engine_sha256",
        "source_tree_sha256",
        "portable_sha256",
        "plan_sha256",
    ] {
        need(pin(text(&m, k)?), "TRUST_POLICY_PIN")?;
    }
    let a = array(&m, "allowed_actions")?;
    need(
        !a.is_empty()
            && a.len() <= 4
            && a.iter().all(|x| ACTIONS.contains(&x.as_str()))
            && a.windows(2).all(|p| p[0] < p[1]),
        "TRUST_POLICY_ACTIONS",
    )?;
    authority(&m)?;
    need(a.iter().any(|x| x == action), "TRUST_ACTION_DENIED")?;
    Ok(m)
}
fn roster(path: &Path, expected: &str, floor: u32) -> R<Obj> {
    need((1..=1_000_000).contains(&floor), "TRUST_FLOOR")?;
    let m = load(path, expected, 8192)?;
    exact(
        &m,
        &[
            "schema",
            "generation",
            "state",
            "active_policy_sha256",
            "revoked_policy_sha256",
            "pin_origin",
            "signature",
            "release",
            "production",
            "durable_anti_rollback",
        ],
    )?;
    need(text(&m, "schema")? == ROSTER, "TRUST_ROSTER_SCHEMA")?;
    let Value::N(generation) = get(&m, "generation")? else {
        return Err("TRUST_GENERATION_TYPE");
    };
    need((floor..=1_000_000).contains(generation), "TRUST_GENERATION")?;
    let active = match (text(&m, "state")?, get(&m, "active_policy_sha256")?) {
        ("ACTIVE", Value::S(s)) if pin(s) => Some(s),
        ("FROZEN", Value::Null) => None,
        _ => return Err("TRUST_ROSTER_STATE"),
    };
    let revoked = array(&m, "revoked_policy_sha256")?;
    need(
        revoked.len() <= 32
            && revoked.iter().all(|x| pin(x))
            && revoked.windows(2).all(|p| p[0] < p[1]),
        "TRUST_REVOKED_LIST",
    )?;
    need(
        active.is_none_or(|x| !revoked.contains(x)),
        "TRUST_ACTIVE_REVOKED",
    )?;
    authority(&m)?;
    need(
        text(&m, "durable_anti_rollback")? == "NOT_PROVIDED",
        "TRUST_ROLLBACK_CLAIM",
    )?;
    Ok(m)
}
fn dispatch(args: &[OsString]) -> R<String> {
    let op = args
        .get(1)
        .and_then(|x| x.to_str())
        .ok_or("TRUST_OPERATION_REQUIRED")?;
    let required: &[&str] = match op {
        "policy-check" => &["--receiver-policy", "--expected-policy-sha256", "--action"],
        "roster-status" => &[
            "--receiver-roster",
            "--expected-roster-sha256",
            "--receiver-minimum-generation",
        ],
        "roster-policy-check" => &[
            "--receiver-roster",
            "--expected-roster-sha256",
            "--receiver-minimum-generation",
            "--receiver-policy",
            "--action",
        ],
        _ => return Err("TRUST_UNKNOWN_OPERATION"),
    };
    need(args.len() == 2 + 2 * required.len(), "TRUST_ARGUMENT_COUNT")?;
    let mut f = BTreeMap::new();
    for p in args[2..].as_chunks::<2>().0 {
        let k = p[0].to_str().ok_or("TRUST_FLAG_UTF8")?;
        let v = p[1].to_str().ok_or("TRUST_VALUE_UTF8")?;
        need(
            required.contains(&k)
                && !v.is_empty()
                && !v.starts_with('-')
                && f.insert(k, v).is_none(),
            "TRUST_FLAG_DENIED",
        )?;
    }
    let field = |k| f.get(k).copied().ok_or("TRUST_FLAG_MISSING");
    let suffix = "\"external_key_custody\":\"NOT_PROVEN\",\"package_admission\":\"NOT_PERFORMED\",\"native_effects\":\"NONE\",\"production\":\"NOT_AUTHORIZED\"";
    if op == "policy-check" {
        let expected = field("--expected-policy-sha256")?;
        let action = field("--action")?;
        let m = policy(Path::new(field("--receiver-policy")?), expected, action)?;
        return Ok(format!(
            "{{\"schema\":\"{RESULT}\",\"status\":\"POLICY_VALID\",\"policy_id\":\"{}\",\"policy_sha256\":\"{expected}\",\"action\":\"{action}\",{suffix}}}\n",
            text(&m, "policy_id")?
        ));
    }
    let expected = field("--expected-roster-sha256")?;
    let floor_str = field("--receiver-minimum-generation")?;
    let floor = floor_str.parse::<u32>().map_err(|_| "TRUST_FLOOR")?;
    need(floor.to_string() == floor_str, "TRUST_FLOOR")?;
    let rp = Path::new(field("--receiver-roster")?);
    let r = roster(rp, expected, floor)?;
    let Value::N(generation) = get(&r, "generation")? else {
        return Err("TRUST_GENERATION_TYPE");
    };
    let state = text(&r, "state")?;
    if op == "roster-status" {
        return Ok(format!(
            "{{\"schema\":\"{RESULT}\",\"status\":\"ROSTER_VALID\",\"roster_state\":\"{state}\",\"generation\":{generation},\"roster_sha256\":\"{expected}\",{suffix}}}\n"
        ));
    }
    need(state == "ACTIVE", "TRUST_FROZEN")?;
    let active = text(&r, "active_policy_sha256")?;
    let pp = Path::new(field("--receiver-policy")?);
    need(
        rp.canonicalize().map_err(|_| "TRUST_PATH")?
            != pp.canonicalize().map_err(|_| "TRUST_PATH")?,
        "TRUST_PATH_ALIAS",
    )?;
    let action = field("--action")?;
    let m = policy(pp, active, action)?;
    // Recheck roster bytes after policy validation; not a lock or admission.
    let _ = roster(rp, expected, floor)?;
    Ok(format!(
        "{{\"schema\":\"{RESULT}\",\"status\":\"POLICY_SELECTED\",\"policy_id\":\"{}\",\"policy_sha256\":\"{active}\",\"roster_sha256\":\"{expected}\",\"generation\":{generation},\"action\":\"{action}\",{suffix}}}\n",
        text(&m, "policy_id")?
    ))
}
pub(super) fn run_cli(args: &[OsString]) -> u8 {
    if args.len() == 2 && args[1] == "catalog" {
        let out = format!(
            "{{\"schema\":\"{RESULT}\",\"operations\":[\"policy-check\",\"roster-status\",\"roster-policy-check\"],\"scope\":\"READ_ONLY_PREFLIGHT\",\"package_admission\":\"NOT_PERFORMED\",\"fallback\":\"NONE\",\"production\":\"NOT_AUTHORIZED\"}}\n"
        );
        return if write_stdout(out.as_bytes()).is_ok() {
            0
        } else {
            3
        };
    }
    let (out, code) = match dispatch(args) {
        Ok(s) => (s, 0),
        Err(e) => (
            format!(
                "{{\"schema\":\"{RESULT}\",\"status\":\"REJECTED\",\"error_code\":\"{e}\",\"publication\":\"NOT_STARTED\",\"package_admission\":\"NOT_PERFORMED\"}}\n"
            ),
            2,
        ),
    };
    if write_stdout(out.as_bytes()).is_ok() {
        code
    } else {
        3
    }
}
