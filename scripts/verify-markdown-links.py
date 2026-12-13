#!/usr/bin/env python3
"""
verify-markdown-links.py - Docs-as-Code Link & Anchor Verification Tool

Audits README.md and docs/ (excluding .git/, .venv/, node_modules/, temp/,
__pycache__/, and docs/00-Domain-Mastery/) to guarantee:
1. Zero Body Wikilinks: Obsidian wikilinks (`[[...]]` or `![[...]]`) are
   prohibited in document bodies (frontmatter and code blocks/spans are skipped).
2. Universal Relative Links: All internal Markdown links and images resolve to
   existing files on disk.
3. Section Anchor Integrity: All '#anchor' fragments resolve to valid GFM
   heading slugs.

Usage:
    python scripts/verify-markdown-links.py [--root PATH] [-v|--verbose]
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from urllib.parse import unquote

IGNORED_DIRS = {".git", ".venv", "node_modules", "temp", "__pycache__"}
EXCLUDED_SUBPATHS: set[tuple[str, ...]] = set()


def gfm_slug(text: str) -> str:
    """Generate a GitHub Flavored Markdown (GFM) anchor slug from heading text."""
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", text)
    code_spans: list[str] = []

    def _save_code(match: re.Match[str]) -> str:
        code_spans.append(match.group(1))
        return f"__CODE_SPAN_{len(code_spans) - 1}__"

    text = re.sub(r"`([^`]+)`", _save_code, text)
    text = re.sub(r"<[^>]+>", "", text)
    for idx, val in enumerate(code_spans):
        text = text.replace(f"__CODE_SPAN_{idx}__", val)
    text = re.sub(r"\*{1,3}([^*]+)\*{1,3}", r"\1", text)
    text = re.sub(r"~~([^~]+)~~", r"\1", text)
    text = text.strip().lower()
    text = re.sub(r"[^\w\s-]", "", text).strip()
    text = re.sub(r"[\s]+", "-", text)
    return text


def extract_headings(file_path: Path) -> set[str]:
    """Extract all GFM heading slugs from a markdown file, accounting for duplicates."""
    try:
        content = file_path.read_text(encoding="utf-8")
    except Exception as e:
        print(f"Warning: Unable to read headings from {file_path}: {e}", file=sys.stderr)
        return set()

    if content.startswith("---"):
        parts = content.split("---", 2)
        if len(parts) >= 3:
            content = parts[2]

    content = re.sub(r"```.*?```", "", content, flags=re.DOTALL)

    anchors: set[str] = set()
    slug_counts: dict[str, int] = {}
    for line in content.splitlines():
        m = re.match(r"^(#{1,6})\s+(.*)$", line.strip())
        if m:
            slug = gfm_slug(m.group(2).strip())
            if slug:
                if slug in slug_counts:
                    slug_counts[slug] += 1
                    anchors.add(f"{slug}-{slug_counts[slug]}")
                else:
                    slug_counts[slug] = 0
                    anchors.add(slug)
    return anchors


def is_excluded(path: Path, root: Path) -> bool:
    """Return True if path is inside an ignored directory or excluded subpath."""
    rel_parts = path.relative_to(root).parts
    if any(part in IGNORED_DIRS or part.startswith(".") for part in rel_parts):
        return True
    for prefix in EXCLUDED_SUBPATHS:
        if len(rel_parts) >= len(prefix) and rel_parts[: len(prefix)] == prefix:
            return True
    return False


def find_markdown_files(root: Path) -> list[Path]:
    """Discover README.md and all non-excluded Markdown files under docs/."""
    md_files: list[Path] = []
    readme = root / "README.md"
    if readme.is_file():
        md_files.append(readme.resolve())
    docs_dir = root / "docs"
    if docs_dir.is_dir():
        for p in docs_dir.rglob("*.md"):
            if not is_excluded(p, root):
                md_files.append(p.resolve())
    return sorted(set(md_files))


def audit_repository(root: Path, verbose: bool = False) -> bool:
    """Run full link, anchor, and wikilink audit across the repository."""
    md_files = find_markdown_files(root)
    print(f"Discovered {len(md_files)} Markdown files under {root}")

    file_anchors: dict[Path, set[str]] = {}
    body_wikilinks: list[tuple[Path, int, str]] = []
    broken_links: list[tuple[Path, str, str]] = []
    broken_anchors: list[tuple[Path, str, str, Path]] = []
    total_links = 0

    wikilink_pattern = re.compile(r"(!?\[\[.*?\]\])")
    md_link_pattern = re.compile(r"!?\[([^\]]*)\]\(([^)]+)\)")

    for file_path in md_files:
        rel_src = file_path.relative_to(root)
        content = file_path.read_text(encoding="utf-8")

        body = content
        if content.startswith("---"):
            parts = content.split("---", 2)
            if len(parts) >= 3:
                body = parts[2]

        clean_body = re.sub(r"```.*?```", "", body, flags=re.DOTALL)
        clean_body = re.sub(r"`[^`\n]+`", "", clean_body)

        for wm in wikilink_pattern.finditer(clean_body):
            line_no = clean_body[: wm.start()].count("\n") + 1
            body_wikilinks.append((rel_src, line_no, wm.group(1)))

        for lm in md_link_pattern.finditer(clean_body):
            total_links += 1
            url = lm.group(2).strip()

            if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", url) or url.startswith(("mailto:", "tel:")):
                continue

            if "#" in url:
                target_url_path, anchor = url.split("#", 1)
            else:
                target_url_path, anchor = url, None

            target_url_path = unquote(target_url_path)
            resolved_file = file_path if not target_url_path else (file_path.parent / target_url_path).resolve()

            if not resolved_file.exists():
                broken_links.append((rel_src, url, "Target file does not exist"))
                continue

            if anchor and resolved_file.suffix.lower() == ".md":
                if resolved_file not in file_anchors:
                    file_anchors[resolved_file] = extract_headings(resolved_file)
                if anchor not in file_anchors[resolved_file]:
                    broken_anchors.append((rel_src, url, anchor, resolved_file.relative_to(root)))

    print(f"Audited {total_links} Markdown links.")

    has_errors = False
    if body_wikilinks:
        has_errors = True
        print(f"\nERROR: Found {len(body_wikilinks)} Obsidian wikilink(s) in document bodies:")
        for src, line_no, wl in body_wikilinks:
            print(f"  - {src.as_posix()}:{line_no} -> {wl}")

    if broken_links:
        has_errors = True
        print(f"\nERROR: Found {len(broken_links)} broken relative link(s):")
        for src, url, reason in broken_links:
            print(f"  - {src.as_posix()} -> ({url}) [{reason}]")

    if broken_anchors:
        has_errors = True
        print(f"\nERROR: Found {len(broken_anchors)} broken heading anchor(s):")
        for src, url, anchor, tgt in broken_anchors:
            print(f"  - {src.as_posix()} -> ({url}) [Anchor '#{anchor}' not found in {tgt.as_posix()}]")

    if not has_errors:
        print("\nPASS: 0 body wikilinks, 0 broken relative links, 0 broken anchors.")
    elif verbose:
        print("\nAudit failed. Fix the reported links/anchors and re-run.")

    return not has_errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify Markdown links, anchors, and absence of body wikilinks.")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent, help="Repository root.")
    parser.add_argument("-v", "--verbose", action="store_true", help="Print additional guidance on failure.")
    args = parser.parse_args()

    ok = audit_repository(args.root.resolve(), verbose=args.verbose)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
