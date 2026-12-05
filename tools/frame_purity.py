#!/usr/bin/env python3
"""Reject clocks and unseeded random in Remotion picture source.

Picture code must be a pure function of the frame. Remotion renders frames
in parallel, so Date.now(), performance.now(), Math.random(), useFrame(),
random(null), and Babylon runRenderLoop flicker or diverge across workers.

Usage:
    uv run tools/frame_purity.py --project projects/my-video
    uv run tools/frame_purity.py --project projects/my-video --json

Scans remotion/src, src, and lib when those directories exist. Skips
node_modules, playwright, tests, fixtures, and *.test.* / *.spec.* files.
Comments and string literals are ignored. Exit 1 when a call site remains.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOTS = ("remotion/src", "src", "lib")
SKIP_PARTS = frozenset(
    {
        "node_modules",
        "playwright",
        "tests",
        "__tests__",
        "dist",
        "out",
        "coverage",
        ".remotion",
        "fixtures",
    }
)
SOURCE_SUFFIXES = frozenset({".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"})

# (pattern, label). Applied after comments and strings are blanked.
RULES: tuple[tuple[str, str], ...] = (
    (r"\bDate\s*\.\s*now\s*\(", "Date.now()"),
    (r"\bperformance\s*\.\s*now\s*\(", "performance.now()"),
    (r"\bMath\s*\.\s*random\s*\(", "Math.random()"),
    (r"\buseFrame\s*\(", "useFrame("),
    (r"\brandom\s*\(\s*null\s*\)", "random(null)"),
    (r"\brunRenderLoop\s*\(", "runRenderLoop("),
)


def picture_roots(project: Path) -> list[Path]:
    """Directories of picture code for this project. Missing roots are omitted."""
    found: list[Path] = []
    for rel in ROOTS:
        path = project / rel
        if path.is_dir():
            found.append(path)
    return found


def mask_non_code(src: str) -> str:
    """Blank comments and quotes so a mention in prose is not a call site.

    Newlines stay put, so match indexes still map to source lines.
    """
    out = list(src)
    n = len(src)
    i = 0

    def blank(start: int, end: int) -> None:
        for k in range(start, end):
            if out[k] != "\n":
                out[k] = " "

    while i < n:
        if src.startswith("//", i):
            j = src.find("\n", i)
            if j < 0:
                blank(i, n)
                break
            blank(i, j)
            i = j
            continue
        if src.startswith("/*", i):
            j = src.find("*/", i + 2)
            if j < 0:
                blank(i, n)
                break
            blank(i, j + 2)
            i = j + 2
            continue
        if src[i] in "\"'`":
            quote = src[i]
            j = i + 1
            while j < n:
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == quote:
                    j += 1
                    break
                if quote != "`" and src[j] == "\n":
                    break
                j += 1
            blank(i, min(j, n))
            i = j
            continue
        i += 1
    return "".join(out)


def _skip_file(path: Path) -> bool:
    if any(part in SKIP_PARTS for part in path.parts):
        return True
    name = path.name
    if name.startswith("record-interactive"):
        return True
    if ".test." in name or ".spec." in name:
        return True
    return False


def hits_in_text(text: str) -> list[tuple[int, str]]:
    """(1-based line, rule label) for each forbidden call."""
    import re

    masked = mask_non_code(text)
    found: list[tuple[int, str]] = []
    for pattern, label in RULES:
        for match in re.finditer(pattern, masked):
            line = masked.count("\n", 0, match.start()) + 1
            found.append((line, label))
    found.sort()
    return found


def scan_project(project: Path) -> list[str]:
    """Hit strings `rel:line: label`, POSIX relative to the project."""
    hits: list[str] = []
    for root in picture_roots(project):
        for path in root.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in SOURCE_SUFFIXES:
                continue
            if _skip_file(path):
                continue
            try:
                text = path.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            rel = path.relative_to(project).as_posix()
            for line, label in hits_in_text(text):
                hits.append(f"{rel}:{line}: {label}")
    return hits


def scan_report(project: Path) -> dict:
    roots = picture_roots(project)
    if not roots:
        return {
            "ok": True,
            "scanned": False,
            "hits": [],
            "warning": "frame purity: no picture source under remotion/src, src, or lib",
        }
    hits = scan_project(project)
    return {"ok": not hits, "scanned": True, "hits": hits}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, help="Project directory")
    parser.add_argument("--json", action="store_true", help="Print a JSON report")
    args = parser.parse_args(argv)
    project = Path(args.project).resolve()
    if not project.is_dir():
        print(f"not a directory: {project}", file=sys.stderr)
        return 2
    report = scan_report(project)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        if report.get("warning"):
            print(report["warning"], file=sys.stderr)
        for hit in report["hits"]:
            print(hit)
        if report["ok"] and report["scanned"] and not args.json:
            print(f"frame purity ok ({project.name})")
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
