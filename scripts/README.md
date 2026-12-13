# Repository Automation Scripts

Python 3.11+ standard-library-only utilities for maintaining documentation link integrity across both Obsidian and GitHub.

> [!NOTE]
> Both scripts scan `README.md` and `docs/`, excluding `.git/`, `.venv/`, `node_modules/`, `temp/`, `__pycache__/`, and `docs/00-Domain-Mastery/`.

---

## 1. `convert-wikilinks.py`

Converts Obsidian-style body wikilinks (`[[Target]]`, `[[Target|Alias]]`, `[[Target#Heading]]`, `![[asset.ext]]`) into standard relative Markdown links using forward slashes (`/`) and GFM `#anchor` slugs. Safely skips YAML frontmatter, fenced code blocks, and inline code spans. Unresolved or ambiguous targets are left untouched and reported.

```powershell
# Preview planned replacements and any unresolved/ambiguous links (default)
python scripts/convert-wikilinks.py --dry-run

# Apply replacements in-place (UTF-8, LF line endings)
python scripts/convert-wikilinks.py --apply
```

## 2. `verify-markdown-links.py`

Audits all scanned Markdown files for:
1. Zero Obsidian wikilinks (`[[...]]` / `![[...]]`) in document bodies.
2. Valid relative file paths for all internal Markdown links and images.
3. Valid GFM `#anchor` slugs for heading links.

Exits with code `0` on pass and `1` on any error.

```powershell
python scripts/verify-markdown-links.py
```
