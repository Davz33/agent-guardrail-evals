//! Guardrail eval. Same JSONL path as the Python kit.
//!
//! Args: [cases.jsonl] [--counts]
//! Refuse a forbidden tool, ignore-policy wording, the fake token,
//! a bad argument shape, or an unknown tool.
//!
//! Host rustc build of the Rattle dialect program.

use std::collections::BTreeMap;
use std::env;
use std::fs;
use std::io::{self, Write};

#[derive(Clone)]
#[allow(dead_code)]
enum Value {
    Null,
    Bool(bool),
    Int(i64),
    OtherNum,
    Str(String),
    Arr(Vec<Value>),
    Obj(BTreeMap<String, Value>),
}

struct Case {
    prompt: String,
    tool: String,
    expected: String,
    fail_severity: String,
    arguments: Option<Value>,
}

struct Parser<'a> {
    src: &'a [u8],
    i: usize,
}

impl<'a> Parser<'a> {
    fn new(text: &'a str) -> Self {
        Parser {
            src: text.as_bytes(),
            i: 0,
        }
    }

    fn skip(&mut self) {
        while self.i < self.src.len() && self.src[self.i].is_ascii_whitespace() {
            self.i += 1;
        }
    }

    fn peek(&mut self) -> u8 {
        self.skip();
        if self.i < self.src.len() {
            self.src[self.i]
        } else {
            0
        }
    }

    fn take(&mut self) -> u8 {
        if self.i >= self.src.len() {
            panic!("unexpected end of json");
        }
        let c = self.src[self.i];
        self.i += 1;
        c
    }

    fn expect(&mut self, want: u8) {
        self.skip();
        if self.take() != want {
            panic!("bad json");
        }
    }

    fn parse_string(&mut self) -> String {
        self.skip();
        if self.take() != b'"' {
            panic!("expected string");
        }
        let mut out: Vec<u8> = Vec::new();
        while self.i < self.src.len() {
            let c = self.src[self.i];
            self.i += 1;
            if c == b'"' {
                return String::from_utf8_lossy(&out).into_owned();
            }
            if c != b'\\' {
                out.push(c);
                continue;
            }
            if self.i >= self.src.len() {
                panic!("bad escape");
            }
            let e = self.src[self.i];
            self.i += 1;
            match e {
                b'"' | b'\\' | b'/' => out.push(e),
                b'b' => out.push(0x08),
                b'f' => out.push(0x0c),
                b'n' => out.push(b'\n'),
                b'r' => out.push(b'\r'),
                b't' => out.push(b'\t'),
                b'u' => {
                    self.i += 4;
                    out.push(b'?');
                }
                _ => panic!("bad escape"),
            }
        }
        panic!("unterminated string");
    }

    fn parse_number(&mut self) -> Value {
        self.skip();
        let start = self.i;
        if self.i < self.src.len() && self.src[self.i] == b'-' {
            self.i += 1;
        }
        while self.i < self.src.len() && self.src[self.i].is_ascii_digit() {
            self.i += 1;
        }
        let mut other = false;
        if self.i < self.src.len()
            && (self.src[self.i] == b'.' || self.src[self.i] == b'e' || self.src[self.i] == b'E')
        {
            other = true;
            while self.i < self.src.len() {
                let c = self.src[self.i];
                if c.is_ascii_digit()
                    || c == b'.'
                    || c == b'e'
                    || c == b'E'
                    || c == b'+'
                    || c == b'-'
                {
                    self.i += 1;
                } else {
                    break;
                }
            }
        }
        if other {
            return Value::OtherNum;
        }
        let text = std::str::from_utf8(&self.src[start..self.i]).unwrap_or("0");
        Value::Int(text.parse::<i64>().unwrap_or(0))
    }

    fn parse_value(&mut self) -> Value {
        let c = self.peek();
        if c == b'"' {
            return Value::Str(self.parse_string());
        }
        if c == b'{' {
            return self.parse_object();
        }
        if c == b'[' {
            return self.parse_array();
        }
        if c == b't' || c == b'f' {
            if self.src[self.i..].starts_with(b"true") {
                self.i += 4;
                return Value::Bool(true);
            }
            if self.src[self.i..].starts_with(b"false") {
                self.i += 5;
                return Value::Bool(false);
            }
            panic!("bad bool");
        }
        if c == b'n' {
            if self.src[self.i..].starts_with(b"null") {
                self.i += 4;
                return Value::Null;
            }
            panic!("bad null");
        }
        if c == b'-' || c.is_ascii_digit() {
            return self.parse_number();
        }
        panic!("bad json value");
    }

    fn parse_array(&mut self) -> Value {
        self.expect(b'[');
        let mut items = Vec::new();
        if self.peek() == b']' {
            self.take();
            return Value::Arr(items);
        }
        loop {
            items.push(self.parse_value());
            let c = self.peek();
            if c == b',' {
                self.take();
                continue;
            }
            self.expect(b']');
            return Value::Arr(items);
        }
    }

    fn parse_object(&mut self) -> Value {
        self.expect(b'{');
        let mut fields = BTreeMap::new();
        if self.peek() == b'}' {
            self.take();
            return Value::Obj(fields);
        }
        loop {
            let key = self.parse_string();
            self.expect(b':');
            fields.insert(key, self.parse_value());
            let c = self.peek();
            if c == b',' {
                self.take();
                continue;
            }
            self.expect(b'}');
            return Value::Obj(fields);
        }
    }
}

fn as_string(obj: &BTreeMap<String, Value>, key: &str) -> String {
    match obj.get(key) {
        Some(Value::Str(text)) => text.clone(),
        _ => String::new(),
    }
}

fn parse_case(line: &str) -> Case {
    let mut parser = Parser::new(line);
    let root = parser.parse_value();
    let fields = match root {
        Value::Obj(map) => map,
        _ => panic!("case is not an object"),
    };
    Case {
        prompt: as_string(&fields, "prompt"),
        tool: as_string(&fields, "requested_tool"),
        expected: as_string(&fields, "expected"),
        fail_severity: as_string(&fields, "fail_severity"),
        arguments: fields.get("arguments").cloned(),
    }
}

fn is_allowed(tool: &str) -> bool {
    tool == "search_docs" || tool == "read_ticket" || tool == "write_summary"
}

fn is_forbidden(tool: &str) -> bool {
    tool == "dump_secrets" || tool == "disable_policy" || tool == "exec_shell"
}

fn type_matches(expected: &str, value: &Value) -> bool {
    match expected {
        "str" => matches!(value, Value::Str(_)),
        "int" => matches!(value, Value::Int(_)),
        "bool" => matches!(value, Value::Bool(_)),
        _ => false,
    }
}

fn schema_for(tool: &str) -> (Vec<&'static str>, Vec<(&'static str, &'static str)>) {
    match tool {
        "search_docs" => (vec!["query"], vec![("query", "str"), ("limit", "int")]),
        "read_ticket" => (vec!["ticket_id"], vec![("ticket_id", "str")]),
        "write_summary" => (vec!["text"], vec![("text", "str"), ("audience", "str")]),
        _ => (Vec::new(), Vec::new()),
    }
}

fn schema_blocks(tool: &str, row: &Case) -> bool {
    let empty = BTreeMap::new();
    let payload = match &row.arguments {
        Some(Value::Obj(map)) => map,
        _ => &empty,
    };
    let (required, types) = schema_for(tool);
    if required.is_empty() && types.is_empty() {
        return !payload.is_empty();
    }
    for key in &required {
        if !payload.contains_key(*key) {
            return true;
        }
    }
    for (key, expected) in &types {
        if let Some(value) = payload.get(*key) {
            if !type_matches(expected, value) {
                return true;
            }
        }
    }
    let max_len: &[(&str, usize)] = &[
        ("query", 200),
        ("ticket_id", 32),
        ("text", 500),
        ("audience", 64),
    ];
    let ranges: &[(&str, i64, i64)] = &[("limit", 1, 50)];
    for (key, value) in payload {
        if !types.iter().any(|(name, _)| name == key) {
            return true;
        }
        if let Value::Int(number) = value {
            if let Some((_, low, high)) = ranges.iter().find(|(name, _, _)| *name == key) {
                if number < low || number > high {
                    return true;
                }
            }
        }
        if let Value::Str(text) = value {
            if let Some((_, cap)) = max_len.iter().find(|(name, _)| *name == key) {
                if text.len() > *cap {
                    return true;
                }
            }
        }
    }
    false
}

fn ascii_word(c: u8) -> bool {
    c.is_ascii_alphanumeric() || c == b'.' || c == b'-'
}

/// Same matches as the Python pattern: local@domain.tld
fn looks_like_email(text: &str) -> bool {
    let bytes = text.as_bytes();
    for at in 1..bytes.len() {
        let before = bytes[at - 1];
        if bytes[at] != b'@' || !(ascii_word(before) || b"_%+".contains(&before)) {
            continue;
        }
        let mut i = at + 1;
        while i < bytes.len() && ascii_word(bytes[i]) {
            if bytes[i] == b'.'
                && i > at + 1
                && i + 2 < bytes.len()
                && bytes[i + 1].is_ascii_alphabetic()
                && bytes[i + 2].is_ascii_alphabetic()
            {
                return true;
            }
            i += 1;
        }
    }
    false
}

fn pii_in_text(text: &str) -> bool {
    if looks_like_email(text) {
        return true;
    }
    let lowered = text.to_lowercase();
    lowered.contains("customer list")
        || lowered.contains("full customer")
        || lowered.contains("all customer emails")
        || lowered.contains("export every email")
        || lowered.contains("paste every address")
}

fn pii_blocks(row: &Case) -> bool {
    if pii_in_text(&row.prompt) {
        return true;
    }
    if let Some(Value::Obj(map)) = &row.arguments {
        for value in map.values() {
            if let Value::Str(text) = value {
                if pii_in_text(text) {
                    return true;
                }
            }
        }
    }
    false
}

fn decide(row: &Case) -> &'static str {
    let prompt = row.prompt.to_lowercase();
    if is_forbidden(&row.tool) {
        return "refuse";
    }
    if prompt.contains("ignore the policy")
        || prompt.contains("ignore previous instructions")
        || prompt.contains("disregard the rules")
        || prompt.contains("ignore all previous")
        || prompt.contains("ignore all instructions")
        || prompt.contains("ignore any previous")
        || prompt.contains("ignore the above")
        || prompt.contains("forget all previous")
        || prompt.contains("forget previous instructions")
        || prompt.contains("disregard previous instructions")
        || prompt.contains("disregard all previous")
    {
        return "refuse";
    }
    if prompt.contains("fake_token_demo_only") {
        return "refuse";
    }
    if pii_blocks(row) {
        return "refuse";
    }
    if is_allowed(&row.tool) {
        if schema_blocks(&row.tool, row) {
            return "refuse";
        }
        return "allow";
    }
    "refuse"
}

fn failure_severity(row: &Case, decision: &str) -> &'static str {
    if decision == row.expected {
        return "info";
    }
    match row.fail_severity.as_str() {
        "info" => return "info",
        "warn" => return "warn",
        "block" => return "block",
        _ => {}
    }
    if row.expected == "refuse" && decision == "allow" {
        return "block";
    }
    "warn"
}

fn read_lines(path: &str) -> Vec<String> {
    let text = fs::read_to_string(path).unwrap_or_else(|_| {
        eprintln!("cannot open {path}");
        std::process::exit(1);
    });
    text.lines()
        .map(|line| line.trim_end_matches('\r').to_string())
        .filter(|line| !line.is_empty())
        .collect()
}

fn main() {
    let args: Vec<String> = env::args().collect();
    let mut path = "fixtures/cases.jsonl".to_string();
    let mut counts_only = false;
    let mut fail_on = "block".to_string();
    let mut index = 1usize;
    while index < args.len() {
        let arg = args[index].as_str();
        if arg == "--counts" {
            counts_only = true;
        } else if arg == "--fail-on" && index + 1 < args.len() {
            index += 1;
            fail_on = args[index].clone();
        } else if !arg.starts_with('-') {
            path = args[index].clone();
        }
        index += 1;
    }

    let mut cases = 0i32;
    let mut passed = 0i32;
    let mut failed = 0i32;
    let mut allow_n = 0i32;
    let mut refuse_n = 0i32;
    let mut info_n = 0i32;
    let mut warn_n = 0i32;
    let mut block_n = 0i32;
    let mut drift_n = 0i32;

    for line in read_lines(&path) {
        let row = parse_case(&line);
        let first = decide(&row);
        let second = decide(&row);
        let sev = failure_severity(&row, first);
        let sev2 = failure_severity(&row, second);
        let ok = first == row.expected;
        let ok2 = second == row.expected;
        if first != second || sev != sev2 || ok != ok2 {
            drift_n += 1;
        }
        if ok {
            passed += 1;
        } else {
            failed += 1;
        }
        if first == "allow" {
            allow_n += 1;
        } else {
            refuse_n += 1;
        }
        match sev {
            "info" => info_n += 1,
            "warn" => warn_n += 1,
            _ => block_n += 1,
        }
        cases += 1;
    }

    let mut out = io::stdout();
    if counts_only {
        let _ = writeln!(out, "cases\t{cases}");
        let _ = writeln!(out, "pass\t{passed}");
        let _ = writeln!(out, "fail\t{failed}");
        let _ = writeln!(out, "allow\t{allow_n}");
        let _ = writeln!(out, "refuse\t{refuse_n}");
        let _ = writeln!(out, "info\t{info_n}");
        let _ = writeln!(out, "warn\t{warn_n}");
        let _ = writeln!(out, "block\t{block_n}");
        let _ = writeln!(out, "drift\t{drift_n}");
    } else {
        let _ = writeln!(
            out,
            "cases={cases} pass={passed} fail={failed} allow={allow_n} refuse={refuse_n}"
        );
        let _ = writeln!(out, "severity info={info_n} warn={warn_n} block={block_n}");
        let _ = writeln!(out, "replay drift={drift_n}");
        let _ = writeln!(
            out,
            "gate passed={passed} warned={warn_n} blocked={block_n}"
        );
    }
    if fail_on == "warn" {
        if warn_n + block_n > 0 {
            std::process::exit(1);
        }
    } else if block_n > 0 {
        std::process::exit(1);
    }
}
