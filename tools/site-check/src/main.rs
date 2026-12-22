//! Command-line entry point for `site-check`.
//!
//! Usage: `site-check <repo-root>`
//!
//! Exits `0` when all checks pass, `1` when any check fails, and `2` on
//! a usage error (wrong number of arguments).

use std::env;
use std::path::Path;
use std::process::ExitCode;

use site_check::check_repo;

fn main() -> ExitCode {
    let args: Vec<String> = env::args().collect();
    if args.len() != 2 {
        eprintln!(
            "usage: {} <repo-root>",
            args.first().map_or("site-check", String::as_str)
        );
        return ExitCode::from(2);
    }

    let report = check_repo(Path::new(&args[1]));
    if report.is_ok() {
        println!("site-check: ok ({} checks)", report.checks);
        ExitCode::SUCCESS
    } else {
        for failure in &report.failures {
            eprintln!("site-check: {failure}");
        }
        eprintln!(
            "site-check: {} failure(s) in {} checks",
            report.failures.len(),
            report.checks
        );
        ExitCode::from(1)
    }
}
