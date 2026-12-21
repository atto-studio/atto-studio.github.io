# atto-studio.github.io

Official website and documentation for [Atto Studio](https://github.com/atto-studio), a native Rust IDE and model-independent AI coding harness.

## Status

> Status: static documentation site with four pages, no scripts, light/dark accessible CSS and a standard-library site checker. It is deployed to GitHub Pages at https://atto-studio.github.io; no product release is published. Remote CI passed on `ubuntu-latest`; Windows was not exercised.

## Implementation status

- Static HTML pages: `index.html`, `architecture.html`, `status.html`, `contributing.html`, plus `assets/site.css` with light/dark color-scheme support and visible focus styles.
- Every page uses a restrictive Content-Security-Policy meta tag, has no JavaScript, inline styles, event handlers or forms, and external links are HTTPS-only with `rel="noopener noreferrer"`.
- `data/repositories.json` lists all 24 repositories with summaries, groups and local evidence notes.
- `scripts/check_site.py` (Python standard library only) validates HTML structure, internal links and anchors, external link allowlist/HTTPS/rel attributes, CSP and accessibility basics, CSS external references, forbidden release/marketing claims, required status labels and all 24 repositories.
- CI workflow `.github/workflows/ci.yml` runs the site checker on GitHub-hosted runners.

## Build and test

This repository is static HTML, CSS, JSON and standard-library Python; it has no build step and no Rust crate.

```sh
python3 scripts/check_site.py
```

The checker has no third-party dependencies and makes no network requests by default. An optional `python3 scripts/check_site.py --check-external` performs HEAD requests to check external links; that mode was not executed.

## Verification record

- Date: 2026-12-20
- Platform: macOS 26.6.2 arm64 (Apple Silicon)
- Toolchain: rustc 1.98.0 (88d9e12ae 2026-08-18), cargo 1.98.0 (797e8a9bc 2026-08-05)
- Implementation revision: `0bcf529d13f15d19ba367eb05b7d0c1ea670e9bc` (this README status update is the following documentation-only commit)
- Source audit: no `LICENSE` file added (licensing pending); static site has no JavaScript, inline styles, event handlers or forms; external links are HTTPS-only to the atto-studio/atto-lang organizations.
- Evidence labels: `VERIFIED` = command executed locally with the stated outcome; `FAILED` = executed and failed (none at final verification); `NOT_EXECUTED` = not run or not available.

| Check | Outcome |
| --- | --- |
| Site checker: `python3 scripts/check_site.py` | VERIFIED (4 pages, 26 external links, 24 repositories, 0 errors) |
| Optional live external link check `python3 scripts/check_site.py --check-external` | NOT_EXECUTED: no network check was run |
| GitHub Pages deployment | VERIFIED (deployment run 50699917542 passed; https://atto-studio.github.io returned HTTP 200 on 2026-12-20) |
| GitHub Actions CI on `ubuntu-latest` | VERIFIED (run 50699920464 passed for revision `a90e83c383fbe95846377bf160665147298201b7`) |
| Windows runs | NOT_EXECUTED (no Windows runner configured) |

## Known limitations and non-claims

- The site is a static documentation preview deployed to GitHub Pages; no product release, installer or hosted application service is claimed.
- Roadmap items are explicitly labeled; no release binaries, installers, screenshots, benchmarks or hosted service are claimed.
- GitHub Actions site checks passed on `ubuntu-latest`; Windows was not exercised.


## Scope and ownership

Documents verified capabilities and clearly labels roadmap items.

## Planned capabilities

- Product overview and architecture
- Installation and usage guides
- Contributor and integration documentation

## Security and correctness requirements

Distinguish roadmap from shipped features; avoid invented screenshots, benchmarks and installation commands; document privacy implications.

## Qualification criteria

Check internal links, accessibility and release claims against actual artifacts. Record exact revisions, commands, platform and actual outcomes. Unexecuted checks remain NOT_EXECUTED.

## First implementation milestone

Publish a static documentation preview without claiming unreleased functionality.

## Ecosystem

- [Desktop IDE](https://github.com/atto-studio/atto-studio.rs): first-class source, agent chat and terminal tabs.
- [Harness](https://github.com/atto-studio/atto-harness.rs) and [agent runtime](https://github.com/atto-studio/atto-agent.rs): reusable headless execution.
- [Protocol](https://github.com/atto-studio/atto-studio-protocol.rs): versioned internal contracts.
- [Atto language and tooling](https://github.com/atto-lang): canonical syntax, compiler, indexing and developer services.

## Engineering principles

Local-first, model-independent, explicit permissions, bounded resources, recoverable state and reproducible evidence. Keep desktop components in one Rust workspace. Target macOS, Linux and Windows where applicable; platform support must be demonstrated by tests.

## Development roadmap

1. Establish repository documentation (this pass).
2. Define interfaces, architecture, fixtures and minimal buildable scaffolding.
3. Implement and qualify the first milestone with executable positive and negative tests.

## Contributing

Use focused pull requests with tests and documented limitations. Do not claim support without execution evidence. Licensing and contribution policies will be established separately. Public visibility is not a license grant. Report suspected vulnerabilities privately to maintainers; a dedicated disclosure channel is pending. Never commit credentials or private source.
