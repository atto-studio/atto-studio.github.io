//! Additive, std-only site smoke checks for this repository.
//!
//! This crate checks that the four HTML pages exist, carry a
//! Content-Security-Policy meta tag, contain no `<script` tags, and that
//! `data/repositories.json` contains the expected number of repository
//! entries. It is a smoke check only: it does not replace the existing
//! `scripts/check_site.py`, which performs deeper validation.
//!
//! The JSON handling is deliberately minimal and honest: it is a
//! brace/string-aware scanner for the known shape of
//! `data/repositories.json` (a top-level object with a `repositories`
//! array of objects, each with a `"name"` key), not a general JSON
//! parser. It verifies balanced braces/brackets and terminated strings
//! and counts `"name"` keys at the repository-entry depth.

use std::fs;
use std::path::Path;

/// HTML pages checked, relative to the repository root.
pub const PAGES: &[&str] = &[
    "index.html",
    "architecture.html",
    "status.html",
    "contributing.html",
];

/// Path of the repository data file, relative to the repository root.
pub const REPOSITORIES_JSON: &str = "data/repositories.json";

/// Expected number of repository entries in `data/repositories.json`.
pub const EXPECTED_REPOSITORY_COUNT: usize = 24;

/// Result of checking a repository root.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Report {
    /// Human-readable failures, in deterministic order.
    pub failures: Vec<String>,
    /// Number of individual checks performed.
    pub checks: usize,
}

impl Report {
    /// Returns `true` when no failures were recorded.
    #[must_use]
    pub fn is_ok(&self) -> bool {
        self.failures.is_empty()
    }
}

/// Check `root` for the site smoke checks described in the crate docs.
#[must_use]
pub fn check_repo(root: &Path) -> Report {
    let mut failures = Vec::new();
    let mut checks = 0usize;

    for page in PAGES {
        checks += 1;
        let path = root.join(page);
        let content = match fs::read_to_string(&path) {
            Ok(content) => content,
            Err(_) => {
                failures.push(format!("missing or unreadable page: {page}"));
                continue;
            }
        };
        checks += 1;
        if !has_csp_meta(&content) {
            failures.push(format!("{page}: missing Content-Security-Policy meta tag"));
        }
        checks += 1;
        if has_script_tag(&content) {
            failures.push(format!("{page}: must not contain <script> tags"));
        }
    }

    checks += 1;
    let json_path = root.join(REPOSITORIES_JSON);
    match fs::read_to_string(&json_path) {
        Ok(content) => match count_repository_entries(&content) {
            Some(count) if count == EXPECTED_REPOSITORY_COUNT => {}
            Some(count) => failures.push(format!(
                "{REPOSITORIES_JSON}: expected {EXPECTED_REPOSITORY_COUNT} repository entries, found {count}"
            )),
            None => failures.push(format!(
                "{REPOSITORIES_JSON}: not balanced/parseable JSON for the expected shape"
            )),
        },
        Err(_) => failures.push(format!("missing or unreadable file: {REPOSITORIES_JSON}")),
    }

    Report { failures, checks }
}

/// Returns `true` if `content` contains a `<meta>` tag naming a
/// Content-Security-Policy (case-insensitive).
#[must_use]
pub fn has_csp_meta(content: &str) -> bool {
    let lower = content.to_ascii_lowercase();
    lower.contains("<meta") && lower.contains("content-security-policy")
}

/// Returns `true` if `content` contains a `<script` tag (case-insensitive).
#[must_use]
pub fn has_script_tag(content: &str) -> bool {
    content.to_ascii_lowercase().contains("<script")
}

/// Count repository entries in `data/repositories.json` content.
///
/// Returns `None` if the input is not balanced (unmatched braces or
/// brackets, or an unterminated string). Otherwise counts string tokens
/// equal to `"name"` that appear as keys inside an object nested one
/// bracket level deep inside the top-level object — i.e. entries of the
/// `repositories` array in the known file shape. This is not a general
/// JSON parser; see the crate-level documentation.
#[must_use]
pub fn count_repository_entries(content: &str) -> Option<usize> {
    let mut brace_depth: i64 = 0;
    let mut bracket_depth: i64 = 0;
    let mut in_string = false;
    let mut escaped = false;
    let mut string_start: Option<usize> = None;
    let mut count = 0usize;
    let bytes = content.as_bytes();

    for (index, &byte) in bytes.iter().enumerate() {
        if in_string {
            if escaped {
                escaped = false;
            } else if byte == b'\\' {
                escaped = true;
            } else if byte == b'"' {
                in_string = false;
                if let Some(start) = string_start.take() {
                    // The token is the bytes between the quotes. Only
                    // count it when it is exactly `name` and sits at
                    // entry depth (brace 2, bracket 1).
                    if &content[start..index] == "name" && brace_depth == 2 && bracket_depth == 1 {
                        count += 1;
                    }
                }
            }
            continue;
        }
        match byte {
            b'"' => {
                in_string = true;
                string_start = Some(index + 1);
            }
            b'{' => brace_depth += 1,
            b'}' => {
                brace_depth -= 1;
                if brace_depth < 0 {
                    return None;
                }
            }
            b'[' => bracket_depth += 1,
            b']' => {
                bracket_depth -= 1;
                if bracket_depth < 0 {
                    return None;
                }
            }
            _ => {}
        }
    }

    if in_string || brace_depth != 0 || bracket_depth != 0 {
        return None;
    }
    Some(count)
}
