//! Integration tests for the `site-check` crate.

use site_check::{
    check_repo, count_repository_entries, has_csp_meta, has_script_tag, PAGES, REPOSITORIES_JSON,
};
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicUsize, Ordering};

static COUNTER: AtomicUsize = AtomicUsize::new(0);

fn temp_root() -> PathBuf {
    let id = COUNTER.fetch_add(1, Ordering::SeqCst);
    let root = std::env::temp_dir().join(format!("site-check-test-{}-{id}", std::process::id()));
    let _ = fs::remove_dir_all(&root);
    fs::create_dir_all(&root).expect("create temp root");
    root
}

fn write_file(root: &Path, relative: &str, content: &str) {
    let path = root.join(relative);
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent).expect("create parent dirs");
    }
    fs::write(&path, content).expect("write fixture file");
}

const GOOD_PAGE: &str = "<!DOCTYPE html>\n<html><head>\n<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'\">\n</head><body>ok</body></html>\n";

fn repositories_json(count: usize) -> String {
    let mut entries = String::new();
    for i in 0..count {
        entries.push_str(&format!(
            "    {{\"name\": \"repo-{i}\", \"summary\": \"s\"}},\n"
        ));
    }
    // Drop the trailing comma on the last entry.
    if let Some(last) = entries
        .char_indices()
        .rev()
        .find(|(_, c)| !c.is_whitespace())
    {
        entries.truncate(last.0);
    }
    format!("{{\n  \"generated_for\": \"test\",\n  \"repositories\": [\n{entries}\n  ]\n}}\n")
}

fn populate_good(root: &Path) {
    for page in PAGES {
        write_file(root, page, GOOD_PAGE);
    }
    write_file(root, REPOSITORIES_JSON, &repositories_json(24));
}

#[test]
fn passes_on_a_good_fixture_tree() {
    let root = temp_root();
    populate_good(&root);
    let report = check_repo(&root);
    assert!(report.is_ok(), "unexpected failures: {:?}", report.failures);
    let _ = fs::remove_dir_all(&root);
}

#[test]
fn fails_when_a_page_is_missing() {
    let root = temp_root();
    populate_good(&root);
    fs::remove_file(root.join("status.html")).expect("remove fixture");
    let report = check_repo(&root);
    assert!(!report.is_ok());
    assert!(report.failures.iter().any(|f| f.contains("status.html")));
    let _ = fs::remove_dir_all(&root);
}

#[test]
fn fails_when_csp_meta_is_missing() {
    let root = temp_root();
    populate_good(&root);
    write_file(
        &root,
        "index.html",
        "<html><head></head><body>x</body></html>",
    );
    let report = check_repo(&root);
    assert!(!report.is_ok());
    assert!(report
        .failures
        .iter()
        .any(|f| f.contains("index.html") && f.contains("Content-Security-Policy")));
    let _ = fs::remove_dir_all(&root);
}

#[test]
fn fails_when_a_script_tag_is_present() {
    let root = temp_root();
    populate_good(&root);
    write_file(
        &root,
        "index.html",
        "<html><head><meta http-equiv=\"Content-Security-Policy\" content=\"x\"></head><body><SCRIPT src=\"x.js\"></SCRIPT></body></html>",
    );
    let report = check_repo(&root);
    assert!(!report.is_ok());
    assert!(report.failures.iter().any(|f| f.contains("<script>")));
    let _ = fs::remove_dir_all(&root);
}

#[test]
fn fails_when_repository_count_is_wrong() {
    let root = temp_root();
    populate_good(&root);
    write_file(&root, REPOSITORIES_JSON, &repositories_json(23));
    let report = check_repo(&root);
    assert!(!report.is_ok());
    assert!(report.failures.iter().any(|f| f.contains("found 23")));
    let _ = fs::remove_dir_all(&root);
}

#[test]
fn csp_and_script_helpers_are_case_insensitive() {
    assert!(has_csp_meta(
        "<META HTTP-EQUIV=\"content-security-policy\" content=\"x\">"
    ));
    assert!(!has_csp_meta("<meta name=\"description\" content=\"x\">"));
    assert!(has_script_tag("<ScRiPt>"));
    assert!(!has_script_tag("<p>no script here</p>"));
}

#[test]
fn counts_repository_entries_and_rejects_unbalanced_json() {
    assert_eq!(count_repository_entries(&repositories_json(24)), Some(24));
    assert_eq!(count_repository_entries(&repositories_json(0)), Some(0));
    assert_eq!(
        count_repository_entries("{\"repositories\": [{\"name\": \"a\"}"),
        None
    );
    assert_eq!(
        count_repository_entries("{\"repositories\": [{\"name\": \"a\"}]]}"),
        None
    );
    assert_eq!(
        count_repository_entries("{\"repositories\": [{\"name\": \"unterminated}"),
        None
    );
    // A "name" key outside the repositories array depth is not counted.
    assert_eq!(
        count_repository_entries("{\"name\": \"top\", \"repositories\": [{\"name\": \"a\"}]}"),
        Some(1)
    );
}
