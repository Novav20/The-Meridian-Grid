#!/usr/bin/env python3
"""
convert-wikilinks.py - Convert Obsidian wikilinks to standard relative Markdown links.

Scans README.md and docs/ (excluding .git/, .venv/, node_modules/, temp/,
__pycache__/, and docs/00-Domain-Mastery/) and converts body wikilinks:
  - [[Target]]
  - [[Target|Alias]]
  - [[Target#Heading]]
  - [[Target#Heading|Alias]]
  - [[#Heading]] / [[#Heading|Alias]]
  - ![[asset.ext]] / ![[asset.ext|Alt]]

Safely skips YAML frontmatter, fenced code blocks (```), and inline code spans (`...`).
Never overwrites a link if its target is unresolved or ambiguous.

Usage:
    python scripts/convert-wikilinks.py [--dry-run | --apply] [--root PATH]
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

IGNORED_DIRS = {".git", ".venv", "node_modules", "temp", "__pycache__"}
EXCLUDED_SUBPATHS: set[tuple[str, ...]] = {("docs", "00-Domain-Mastery", "site")}
WIKILINK_RE = re.compile(r"(!?)\[\[([^\[\]\n]+?)\]\]")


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


def is_excluded(path: Path, root: Path) -> bool:
    """Return True if path is inside an ignored directory or excluded subpath."""
    rel_parts = path.relative_to(root).parts
    if any(part in IGNORED_DIRS or part.startswith(".") for part in rel_parts):
        return True
    for prefix in EXCLUDED_SUBPATHS:
        if len(rel_parts) >= len(prefix) and rel_parts[: len(prefix)] == prefix:
            return True
    return False


def find_target_markdown_files(root: Path) -> list[Path]:
    """Find README.md and all non-excluded Markdown files under docs/."""
    files: list[Path] = []
    readme = root / "README.md"
    if readme.is_file():
        files.append(readme.resolve())
    docs_dir = root / "docs"
    if docs_dir.is_dir():
        for p in docs_dir.rglob("*.md"):
            if not is_excluded(p, root):
                files.append(p.resolve())
    return sorted(set(files))


def build_file_index(root: Path) -> tuple[dict[str, list[Path]], dict[str, list[Path]]]:
    """Index all non-ignored repo files by filename and by stem (for .md)."""
    by_name: dict[str, list[Path]] = {}
    by_stem: dict[str, list[Path]] = {}

    def _add(p: Path) -> None:
        resolved = p.resolve()
        by_name.setdefault(resolved.name, []).append(resolved)
        if resolved.suffix.lower() == ".md":
            by_stem.setdefault(resolved.stem, []).append(resolved)

    for item in root.iterdir():
        if item.name in IGNORED_DIRS or item.name.startswith("."):
            continue
        if item.is_file():
            _add(item)
        elif item.is_dir():
            for p in item.rglob("*"):
                if not p.is_file() or is_excluded(p, root):
                    continue
                _add(p)

    return by_name, by_stem


def resolve_target(
    target_raw: str,
    source_file: Path,
    root: Path,
    by_name: dict[str, list[Path]],
    by_stem: dict[str, list[Path]],
) -> tuple[Path | None, str | None]:
    """Resolve a wikilink target to a concrete file path, or return an error reason."""
    target_clean = target_raw.strip().replace("\\", "/")
    if not target_clean:
        return source_file, None

    # Direct relative path from source_file or repo root
    for base in (source_file.parent, root):
        candidate = (base / target_clean).resolve()
        if candidate.is_file():
            return candidate, None
        if not Path(target_clean).suffix:
            candidate_md = (base / f"{target_clean}.md").resolve()
            if candidate_md.is_file():
                return candidate_md, None

    # Lookup by filename or stem
    name_key = Path(target_clean).name
    matches = by_name.get(name_key, [])
    if not matches and not Path(name_key).suffix:
        matches = by_stem.get(name_key, [])

    if len(matches) == 1:
        return matches[0], None
    if len(matches) > 1:
        # Prefer match in the same docs/XX-* subtree if unique
        src_parts = source_file.relative_to(root).parts
        if len(src_parts) >= 2:
            same_tree = [m for m in matches if m.relative_to(root).parts[:2] == src_parts[:2]]
            if len(same_tree) == 1:
                return same_tree[0], None
        rels = ", ".join(m.relative_to(root).as_posix() for m in matches)
        return None, f"ambiguous ({rels})"
    return None, "unresolved"


def convert_body(
    body: str,
    source_file: Path,
    root: Path,
    by_name: dict[str, list[Path]],
    by_stem: dict[str, list[Path]],
) -> tuple[str, list[tuple[str, str]], list[tuple[str, str]]]:
    """Convert wikilinks in a markdown body while skipping code blocks and inline code."""
    changes: list[tuple[str, str]] = []
    errors: list[tuple[str, str]] = []

    # Split out fenced code blocks and inline code spans so they are untouched
    token_re = re.compile(r"(```[\s\S]*?```|`[^`\n]+`)")
    parts = token_re.split(body)

    for idx in range(0, len(parts), 2):
        segment = parts[idx]

        def _replace(match: re.Match[str]) -> str:
            bang, inner = match.group(1), match.group(2)
            raw_full = match.group(0)

            if "|" in inner:
                target_part, alias = inner.split("|", 1)
                alias = alias.strip()
            else:
                target_part, alias = inner, None

            if "#" in target_part:
                file_part, heading = target_part.split("#", 1)
                heading = heading.strip()
            else:
                file_part, heading = target_part, None

            file_part = file_part.strip()
            resolved, err = resolve_target(file_part, source_file, root, by_name, by_stem)
            if err or resolved is None:
                errors.append((raw_full, err or "unresolved"))
                return raw_full

            if resolved == source_file and not file_part and heading:
                rel_url = ""
            else:
                rel_url = os.path.relpath(resolved, source_file.parent).replace("\\", "/")

            if heading:
                slug = gfm_slug(heading)
                url = f"{rel_url}#{slug}" if rel_url else f"#{slug}"
            else:
                url = rel_url

            if bang == "!":
                alt = alias if alias is not None else resolved.stem
                replacement = f"![{alt}]({url})"
            else:
                if alias is not None:
                    label = alias
                elif heading and not file_part:
                    label = heading
                elif heading:
                    label = f"{resolved.stem} § {heading}"
                else:
                    label = resolved.stem
                replacement = f"[{label}]({url})"

            changes.append((raw_full, replacement))
            return replacement

        parts[idx] = WIKILINK_RE.sub(_replace, segment)

    return "".join(parts), changes, errors


def split_frontmatter(content: str) -> tuple[str, str]:
    """Split YAML frontmatter from body if present."""
    if content.startswith("---"):
        m = re.match(r"^---\r?\n[\s\S]*?\r?\n---\r?\n?", content)
        if m:
            return content[: m.end()], content[m.end() :]
    return "", content


def main() -> int:
    parser = argparse.ArgumentParser(description="Convert Obsidian wikilinks to standard Markdown links.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Preview changes without writing files (default).")
    mode.add_argument("--apply", action="store_true", help="Apply changes to disk (UTF-8, LF).")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent, help="Repository root.")
    args = parser.parse_args()

    root = args.root.resolve()
    apply_changes = args.apply

    md_files = find_target_markdown_files(root)
    by_name, by_stem = build_file_index(root)

    total_changes = 0
    total_errors = 0
    files_changed = 0

    for file_path in md_files:
        raw_content = file_path.read_text(encoding="utf-8")
        fm, body = split_frontmatter(raw_content)
        new_body, changes, errors = convert_body(body, file_path, root, by_name, by_stem)
        rel = file_path.relative_to(root).as_posix()

        if changes or errors:
            print(f"\n[{rel}]")
            for old, new in changes:
                print(f"  {old}  ->  {new}")
            for old, reason in errors:
                print(f"  SKIP ({reason}): {old}")

        total_changes += len(changes)
        total_errors += len(errors)

        if changes and apply_changes:
            updated = (fm + new_body).replace("\r\n", "\n")
            with open(file_path, "w", encoding="utf-8", newline="\n") as f:
                f.write(updated)
            files_changed += 1

    mode_label = "APPLIED" if apply_changes else "DRY-RUN"
    print(f"\n=== {mode_label} SUMMARY ===")
    print(f"Scanned files:      {len(md_files)}")
    print(f"Files with changes: {files_changed if apply_changes else 'previewed above'}")
    print(f"Total replacements: {total_changes}")
    print(f"Unresolved/ambig.:  {total_errors}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
