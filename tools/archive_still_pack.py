#!/usr/bin/env python3
"""Turn asset_manifest search terms into archive hunt URLs + a download checklist.

Does not scrape Wikimedia (licence/attribution stay human). Prints URLs and can
write artifacts/archive_hunt.md for the operator.

Usage:
  uv run tools/archive_still_pack.py --project projects/my-doc
  uv run tools/archive_still_pack.py --project projects/my-doc --apply
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _project(path: str) -> Path:
    p = Path(path)
    if not p.is_absolute():
        p = (Path.cwd() / p).resolve()
    return p


def hunt_urls(term: str) -> dict[str, str]:
    q = urllib.parse.quote_plus(term)
    return {
        "wikimedia_commons": f"https://commons.wikimedia.org/w/index.php?search={q}&title=Special:MediaSearch&type=image",
        "internet_archive": f"https://archive.org/search?query={q}&and[]=mediatype%3A%22image%22",
        "europeana": f"https://www.europeana.eu/en/search?query={q}&page=1&view=grid",
        "openverse": f"https://openverse.org/search/image?q={q}&license=commercial",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--apply", action="store_true", help="Write artifacts/archive_hunt.md")
    args = parser.parse_args()
    project = _project(args.project)
    am_path = project / "artifacts" / "asset_manifest.json"
    if not am_path.is_file():
        print(f"error: missing {am_path} — run documentary_pack.py assets first", file=sys.stderr)
        return 1
    manifest = json.loads(am_path.read_text(encoding="utf-8"))
    assets = manifest.get("assets") or []
    lines = [
        "# Archive still hunt",
        "",
        "Download **one image per row**. Save as the exact `filename` under `public/props/`.",
        "Prefer public-domain / CC sources. Record the exact item URL in `source_reference` "
        "and the declared license in `asset_manifest.json`.",
        "Leave `license_status` as `unverified` until checked; set local `status` to `present` after staging.",
        "Set approval to `approved` or `not_required` with a reason before compose. This checklist does not verify rights.",
        "",
    ]
    for a in assets:
        if not isinstance(a, dict):
            continue
        term = a.get("search_terms") or a.get("prompt") or a.get("filename") or a.get("id")
        urls = hunt_urls(str(term))
        fname = a.get("filename") or "?"
        status = a.get("status") or "needed"
        lines.append(f"## `{fname}` ({status})")
        lines.append("")
        lines.append(f"- Search: **{term}**")
        lines.append(f"- Target path: `{a.get('path') or 'public/props/' + fname}`")
        for name, url in urls.items():
            lines.append(f"- [{name}]({url})")
        lines.append("")

    text = "\n".join(lines) + "\n"
    print(text)
    if args.apply:
        dest = project / "artifacts" / "archive_hunt.md"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")
        print(f"wrote {dest}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
