# Additive notes — Rust site check

Date: 2026-12-20. Branch: `additive-tests-docs-2026-12-20`.

## What was added

- `tools/site-check/` — a new, standalone, std-only Rust crate
  (`site-check`, edition 2021, `rust-version = "1.78"`,
  `publish = false`, `unsafe_code` forbidden, `missing_docs` denied,
  Clippy `all` denied). It has no dependencies, so it builds offline.
  - `src/lib.rs` — `PAGES`, `REPOSITORIES_JSON`,
    `EXPECTED_REPOSITORY_COUNT`, `Report`, `check_repo`,
    `has_csp_meta`, `has_script_tag`, and `count_repository_entries`.
  - `src/main.rs` — CLI: `site-check <repo-root>`, exiting `0` when
    all checks pass, `1` on any failure, `2` on a usage error.
  - `tests/site_check.rs` — integration tests against synthetic
    temporary repository trees.
- This document, `docs/additive-notes.md`.

No existing file was modified. The existing Python checker
(`scripts/check_site.py`) is untouched and remains the deeper
validator.

## What the Rust check does

This is an additive Rust *smoke* check. It does not duplicate the
Python checker's full logic. From the repository root it verifies:

- `index.html`, `architecture.html`, `status.html`, and
  `contributing.html` exist;
- each page contains a Content-Security-Policy `<meta>` tag
  (case-insensitive);
- no page contains a `<script` tag (case-insensitive);
- `data/repositories.json` exists and contains 24 repository entries.

The JSON handling is deliberately minimal and documented in the crate:
a brace/string-aware scanner for the known shape of
`data/repositories.json` (top-level object, `repositories` array of
objects, each with a `"name"` key). It checks balanced braces/brackets
and terminated strings and counts `"name"` keys at the entry depth. It
is not a general JSON parser.

## Why Rust (not Python)

- The project direction is Rust-first; a Rust check can be built and
  run with the same toolchain as the rest of the ecosystem, with no
  Python runtime assumption for this smoke check.
- Std-only Rust gives a single, dependency-free binary with no
  install step, and the strict lints (`unsafe_code` forbid,
  `missing_docs` deny, Clippy `all` deny) keep the new code auditable.
- Adding Rust alongside — rather than replacing — the Python script
  preserves the existing, more thorough validation while giving CI a
  fast, independent smoke check.

## Remaining gaps

- The Rust check is a smoke check only: it does not validate link
  integrity, heading structure, asset references, or the detailed
  repository-data fields that `scripts/check_site.py` checks.
- The JSON counter only understands the current `repositories.json`
  shape; a schema change (e.g. nested arrays, renamed keys) would
  need the counter updated.
- It is not yet wired into any CI workflow (no existing workflow was
  modified).

## Future work

1. Wire `site-check` into CI as an additional, non-replacing step
   once the crate has been reviewed, keeping the Python checker as
   the authoritative deep validation.
2. If the JSON shape stabilises, consider a small, well-tested
   std-only JSON parser (or a single optional dependency) so the
   entry count can be validated structurally rather than by depth
   counting.
3. Add a `--format json` output mode if machine-readable results are
   needed by other tooling.

## .atto fixtures

None were added. This repository has no `.atto` syntax or fixtures, so
there is nothing to test against; any future `.atto` fixtures would
belong in a repository that actually defines that language surface.
