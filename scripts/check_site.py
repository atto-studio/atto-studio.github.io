#!/usr/bin/env python3
"""Standard-library link, claim, accessibility and security checker for the
Atto Studio static documentation site.

Checks performed without third-party dependencies or network access (unless
--check-external is passed explicitly):

* HTML parses with the standard library parser and declares a language/title.
* Exactly one h1 per page and every internal link/anchor resolves.
* Every external link is HTTPS, allowlisted to the atto-studio/atto-lang GitHub
  organizations, and carries rel="noopener".
* No scripts, inline event handlers, inline styles, forms or javascript: URLs.
* A restrictive Content-Security-Policy meta tag is present on every page.
* Images have alt text; CSS has no external imports/URLs.
* Repository data contains exactly 24 unique entries and every repository is
  rendered on the status page.
* Explicit forbidden release/marketing claims are absent from page text and
  status labels VERIFIED LOCALLY, ROADMAP and NOT_EXECUTED are present.
"""

from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["index.html", "architecture.html", "status.html", "contributing.html"]
ALLOWED_EXTERNAL_HOSTS = {"github.com"}
ALLOWED_EXTERNAL_PREFIXES = ("/atto-studio", "/atto-lang")
FORBIDDEN_CLAIMS = [
    "production-ready",
    "production ready",
    "generally available",
    "download the installer",
    "cargo install",
    "brew install",
    "npm install",
    "99.9%",
    "guaranteed uptime",
]
REQUIRED_LABELS = ["VERIFIED LOCALLY", "ROADMAP", "NOT_EXECUTED"]
MAX_EXTERNAL_CHECKS = 64


class PageParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.lang = None
        self.title = ""
        self.meta = {}
        self.ids: set[str] = set()
        self.links: list[dict[str, str]] = []
        self.scripts: list[str] = []
        self.images: list[dict[str, str]] = []
        self.forms: list[str] = []
        self.event_attrs: list[str] = []
        self.style_attrs: list[str] = []
        self.style_blocks = 0
        self.h1_count = 0
        self.in_title = False
        self.text_parts: list[str] = []
        self._link_stack: list[dict[str, str]] = []
        self.headings: list[int] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {key.lower(): (value or "") for key, value in attrs}
        if tag == "html":
            self.lang = attr.get("lang")
        if tag == "title":
            self.in_title = True
        if tag == "meta":
            key = attr.get("name") or attr.get("http-equiv")
            if key:
                self.meta[key.lower()] = attr.get("content", "")
        if "id" in attr:
            self.ids.add(attr["id"])
        for key in attr:
            if key.startswith("on"):
                self.event_attrs.append(key)
        if "style" in attr:
            self.style_attrs.append(tag)
        if tag == "script":
            self.scripts.append(attr.get("src", "inline"))
        if tag == "style":
            self.style_blocks += 1
        if tag == "form":
            self.forms.append(attr.get("action", ""))
        if tag == "img":
            self.images.append(attr)
        if tag == "a":
            self._link_stack.append(attr)
            self.links.append(attr)
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.headings.append(int(tag[1]))
        if tag == "h1":
            self.h1_count += 1
        if "href" in attr and attr["href"].lower().startswith("javascript:"):
            self.links.append(attr)

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self.in_title = False
        if tag == "a" and self._link_stack:
            self._link_stack.pop()

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title += data
        self.text_parts.append(data)


def check_page(path: Path, all_ids: dict[Path, set[str]], errors: list[str]) -> list[dict[str, str]]:
    rel = path.relative_to(ROOT).as_posix()
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        errors.append(f"{rel}: cannot read ({exc})")
        return []
    parser = PageParser()
    try:
        parser.feed(text)
        parser.close()
    except Exception as exc:  # noqa: BLE001 - report parser failure as checker error
        errors.append(f"{rel}: HTML parse failed ({exc})")
        return []
    if parser.lang != "en":
        errors.append(f"{rel}: html lang must be 'en'")
    if not parser.title.strip():
        errors.append(f"{rel}: missing <title>")
    if parser.h1_count != 1:
        errors.append(f"{rel}: expected exactly one h1, found {parser.h1_count}")
    for required_meta in ("viewport", "content-security-policy", "description"):
        if required_meta not in parser.meta:
            errors.append(f"{rel}: missing meta {required_meta}")
    csp = parser.meta.get("content-security-policy", "")
    if "default-src 'none'" not in csp or "style-src 'self'" not in csp:
        errors.append(f"{rel}: CSP must restrict default-src and allow only self styles")
    if parser.scripts:
        errors.append(f"{rel}: scripts are forbidden: {parser.scripts}")
    if parser.style_blocks:
        errors.append(f"{rel}: inline style blocks are forbidden")
    if parser.forms:
        errors.append(f"{rel}: forms are forbidden")
    if parser.event_attrs:
        errors.append(f"{rel}: inline event handlers forbidden: {parser.event_attrs}")
    if parser.style_attrs:
        errors.append(f"{rel}: inline style attributes forbidden: {parser.style_attrs}")
    for image in parser.images:
        if not image.get("alt"):
            errors.append(f"{rel}: image missing alt text")
        src = image.get("src", "")
        if src.startswith("http") or src.startswith("//"):
            errors.append(f"{rel}: remote images are forbidden")
    for heading in parser.headings:
        if heading > 3:
            errors.append(f"{rel}: heading levels deeper than h3 are not used by this site")
            break

    externals: list[dict[str, str]] = []
    for link in parser.links:
        href = link.get("href", "")
        if not href:
            errors.append(f"{rel}: anchor with empty href")
            continue
        if href.lower().startswith("javascript:"):
            errors.append(f"{rel}: javascript: link forbidden")
            continue
        if href.startswith("#"):
            target = href[1:]
            if target and target not in parser.ids:
                errors.append(f"{rel}: missing anchor target #{target}")
            continue
        parts = urlsplit(href)
        if parts.scheme in ("http", "https"):
            externals.append(link)
            if parts.scheme != "https":
                errors.append(f"{rel}: external link must be https: {href}")
            if parts.hostname not in ALLOWED_EXTERNAL_HOSTS:
                errors.append(f"{rel}: external host not allowlisted: {href}")
            if not any(parts.path.startswith(prefix) for prefix in ALLOWED_EXTERNAL_PREFIXES):
                errors.append(f"{rel}: external path not in atto-studio/atto-lang orgs: {href}")
            rel_tokens = set(link.get("rel", "").split())
            if "noopener" not in rel_tokens:
                errors.append(f"{rel}: external link missing rel=noopener: {href}")
            if link.get("target") == "_blank" and "noreferrer" not in rel_tokens:
                errors.append(f"{rel}: target=_blank link missing rel=noreferrer: {href}")
            continue
        if parts.scheme:
            errors.append(f"{rel}: unsupported URL scheme in {href}")
            continue
        # Internal relative link, optionally with fragment.
        target_path = (path.parent / parts.path).resolve() if parts.path else path.resolve()
        try:
            target_path.relative_to(ROOT)
        except ValueError:
            errors.append(f"{rel}: internal link escapes site root: {href}")
            continue
        if parts.path:
            if not target_path.is_file():
                errors.append(f"{rel}: broken internal link: {href}")
                continue
        if parts.fragment:
            ids = all_ids.get(target_path, set())
            if target_path == path:
                ids = parser.ids
            if parts.fragment not in ids:
                errors.append(f"{rel}: broken anchor link: {href}")
    visible_text = " ".join(parser.text_parts).lower()
    flat_text = re.sub(r"\s+", " ", visible_text)
    for claim in FORBIDDEN_CLAIMS:
        if claim in flat_text:
            errors.append(f"{rel}: forbidden marketing/release claim '{claim}'")
    return externals


def check_css(errors: list[str]) -> None:
    path = ROOT / "assets/site.css"
    if not path.is_file():
        errors.append("assets/site.css missing")
        return
    css = path.read_text(encoding="utf-8")
    if css.count("{") != css.count("}"):
        errors.append("assets/site.css: unbalanced braces")
    lowered = css.lower()
    for forbidden in ("@import", "javascript:", "http://", "https://"):
        if forbidden in lowered:
            errors.append(f"assets/site.css: forbidden external reference '{forbidden}'")
    if "url(" in lowered:
        errors.append("assets/site.css: url() references are not allowed in the static preview")
    if "prefers-color-scheme" not in lowered:
        errors.append("assets/site.css: missing dark-mode support")
    if "focus-visible" not in lowered:
        errors.append("assets/site.css: missing visible focus styles")


def check_data(all_text: str, errors: list[str]) -> None:
    path = ROOT / "data/repositories.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"data/repositories.json: {exc}")
        return
    repos = data.get("repositories")
    if not isinstance(repos, list) or len(repos) != 24:
        errors.append("data/repositories.json: expected exactly 24 repositories")
        return
    names = [repo.get("name") for repo in repos]
    if len(set(names)) != 24:
        errors.append("data/repositories.json: duplicate repository names")
    allowed_status = {"verified-local"}
    allowed_groups = {"core", "services", "security", "tooling", "content", "governance"}
    for repo in repos:
        for key in ("name", "summary", "group", "status", "evidence"):
            value = repo.get(key)
            if not isinstance(value, str) or not value.strip():
                errors.append(f"data/repositories.json: missing {key} for {repo.get('name')}")
        if repo.get("status") not in allowed_status:
            errors.append(f"data/repositories.json: unexpected status for {repo.get('name')}")
        if repo.get("group") not in allowed_groups:
            errors.append(f"data/repositories.json: unexpected group for {repo.get('name')}")
        if repo.get("name") and repo["name"] not in all_text:
            errors.append(f"data/repositories.json: repository not rendered in site: {repo['name']}")
    for label in REQUIRED_LABELS:
        if label not in all_text:
            errors.append(f"site text missing required status label '{label}'")


def check_external_links(externals: set[str], errors: list[str]) -> None:
    for url in sorted(externals)[:MAX_EXTERNAL_CHECKS]:
        request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "atto-site-check/1"})
        try:
            with urllib.request.urlopen(request, timeout=8) as response:
                if response.status >= 400:
                    errors.append(f"external link returned {response.status}: {url}")
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            errors.append(f"external link check failed for {url}: {exc}")


def main(argv: list[str]) -> int:
    errors: list[str] = []
    check_external = "--check-external" in argv[1:]
    pages = [ROOT / page for page in PAGES]
    for page in pages:
        if not page.is_file():
            errors.append(f"missing page {page.name}")
    all_ids: dict[Path, set[str]] = {}
    for page in pages:
        if page.is_file():
            parser = PageParser()
            parser.feed(page.read_text(encoding="utf-8"))
            all_ids[page.resolve()] = parser.ids
    externals: set[str] = set()
    html_text_parts: list[str] = []
    for page in pages:
        if page.is_file():
            html_text_parts.append(page.read_text(encoding="utf-8"))
            for link in check_page(page.resolve(), all_ids, errors):
                externals.add(link.get("href", ""))
    all_text = "\n".join(html_text_parts)
    check_css(errors)
    check_data(all_text, errors)
    if check_external:
        check_external_links(externals, errors)
    if errors:
        for error in errors:
            print(f"FAIL: {error}", file=sys.stderr)
        print(f"FAILED: {len(errors)} site check(s)", file=sys.stderr)
        return 1
    print(
        f"PASS: {len(pages)} pages, {len(externals)} external links, "
        f"24 repositories, 0 errors"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
