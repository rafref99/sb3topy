#!/usr/bin/env python3
"""Check that local inline links in tracked Markdown files resolve."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit


LINK_PATTERN = re.compile(r"!?\[[^]]*]\(([^)]+)\)")
REMOTE_SCHEMES = {"http", "https", "mailto", "tel", "data"}


def tracked_markdown_files(root: Path) -> list[Path]:
    """Return Markdown paths tracked by Git."""
    result = subprocess.run(
        [
            "git", "ls-files", "--cached", "--others", "--exclude-standard",
            "--", "*.md", "**/*.md",
        ],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    )
    return [root / name for name in result.stdout.splitlines() if name]


def link_target(raw_target: str) -> str:
    """Remove optional Markdown titles and angle brackets from a target."""
    target = raw_target.strip()
    if target.startswith("<") and ">" in target:
        return target[1:target.index(">")]
    return target.split(maxsplit=1)[0]


def broken_links(markdown_file: Path) -> list[tuple[int, str, Path]]:
    """Return unresolved local links from one Markdown file."""
    broken = []
    text = markdown_file.read_text(encoding="utf-8")
    for line_number, line in enumerate(text.splitlines(), start=1):
        for match in LINK_PATTERN.finditer(line):
            target = link_target(match.group(1))
            parsed = urlsplit(target)
            if not target or target.startswith("#") or parsed.scheme in REMOTE_SCHEMES:
                continue

            local_path = unquote(parsed.path)
            if not local_path:
                continue
            resolved = (markdown_file.parent / local_path).resolve()
            if not resolved.exists():
                broken.append((line_number, target, resolved))
    return broken


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    failures = []
    for markdown_file in tracked_markdown_files(root):
        failures.extend(
            (markdown_file, line_number, target, resolved)
            for line_number, target, resolved in broken_links(markdown_file)
        )

    if failures:
        for markdown_file, line_number, target, resolved in failures:
            relative_file = markdown_file.relative_to(root)
            print(
                f"{relative_file}:{line_number}: broken local link "
                f"'{target}' (resolved to '{resolved}')",
                file=sys.stderr,
            )
        return 1

    print("All local Markdown links resolve.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
