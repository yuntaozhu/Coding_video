"""Named-director method lenses (DirectorSKILL) for story-film directing.

High-level grammar only — never authorized copies of shots, dialogue, characters, or plots.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
AGENTS_LENS_ROOT = ROOT / ".agents" / "skills" / "cinematic-director" / "references" / "director_styles"

_YAML_FENCE = re.compile(r"```yaml\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)
_ONE_LINE = re.compile(
    r"##\s*一句话镜头[^\n]*\n+(?:.*?\n)?\s*(.+?)\s*\n",
    re.DOTALL,
)
_NUM_LIST = re.compile(r"lens_kit_mm:\s*\[([^\]]+)\]")
_STR_LIST = re.compile(r"(prefer|avoid|shot_size_bias|negative_prompt_adds):\s*\[([^\]]*)\]", re.DOTALL)
_MOTION = re.compile(r"motion_budget:\s*(\w+)")
_ASL = re.compile(r"avg_shot_length_s:\s*[\"']?([^\"'\n]+)")
_STYLE_ID = re.compile(r"style_id:\s*(\w+)")

# id → (module filename stem without .md, one-line EN/ZH label)
LENS_CATALOG: dict[str, tuple[str, str]] = {
    "spielberg": ("01_spielberg", "Spielberg / 斯皮尔伯格 — reaction-before-reveal awe"),
    "hitchcock": ("02_hitchcock", "Hitchcock / 希区柯克 — shared-knowledge suspense"),
    "kubrick": ("03_kubrick", "Kubrick / 库布里克 — wide one-point, cold form"),
    "kurosawa": ("04_kurosawa", "Kurosawa / 黑泽明 — ensemble, weather as drama"),
    "scorsese": ("05_scorsese", "Scorsese / 斯科塞斯 — kinetic urban moral fall"),
    "fellini": ("06_fellini", "Fellini / 费里尼 — dream circus autobiography"),
    "bergman": ("07_bergman", "Bergman / 伯格曼 — face close-ups, silence"),
    "tarkovsky": ("08_tarkovsky", "Tarkovsky / 塔可夫斯基 — poetic long takes"),
    "wong_kar_wai": ("09_wong_kar_wai", "Wong Kar-wai / 王家卫 — neon missed connection"),
    "nolan": ("10_nolan", "Nolan / 诺兰 — time puzzle spectacle"),
    "villeneuve": ("11_villeneuve", "Villeneuve / 维伦纽瓦 — monumental mist silence"),
    "fincher": ("12_fincher", "Fincher / 芬奇 — surgical teal-amber control"),
    "refn": ("13_refn", "Refn / 雷弗恩 — neon blocks, ritual frame"),
    "bi_gan": ("14_bi_gan", "Bi Gan / 毕赣 — ultra-long dream memory"),
    "zhang_yimou": ("15_zhang_yimou", "Zhang Yimou / 张艺谋 — color fields, mass image"),
    "hou_hsiao_hsien": ("16_hou_hsiao_hsien", "Hou Hsiao-hsien / 侯孝贤 — distant long take"),
    "park_chan_wook": ("17_park_chan_wook", "Park Chan-wook / 朴赞郁 — baroque revenge geometry"),
    "malick": ("18_malick", "Malick / 马力克 — magic-hour wander"),
    "michael_mann": ("19_michael_mann", "Michael Mann / 迈克尔·曼 — luminous night competence"),
    "coen_brothers": ("20_coen_brothers", "Coen Brothers / 科恩兄弟 — deadpan fate comedy"),
}

# Common aliases (lowercase) → catalog id
LENS_ALIASES: dict[str, str] = {
    "spielberg": "spielberg",
    "斯皮尔伯格": "spielberg",
    "hitchcock": "hitchcock",
    "希区柯克": "hitchcock",
    "kubrick": "kubrick",
    "库布里克": "kubrick",
    "kurosawa": "kurosawa",
    "黑泽明": "kurosawa",
    "scorsese": "scorsese",
    "斯科塞斯": "scorsese",
    "fellini": "fellini",
    "费里尼": "fellini",
    "bergman": "bergman",
    "伯格曼": "bergman",
    "tarkovsky": "tarkovsky",
    "塔可夫斯基": "tarkovsky",
    "wong_kar_wai": "wong_kar_wai",
    "wong": "wong_kar_wai",
    "wkw": "wong_kar_wai",
    "王家卫": "wong_kar_wai",
    "nolan": "nolan",
    "诺兰": "nolan",
    "villeneuve": "villeneuve",
    "维伦纽瓦": "villeneuve",
    "fincher": "fincher",
    "芬奇": "fincher",
    "refn": "refn",
    "雷弗恩": "refn",
    "bi_gan": "bi_gan",
    "毕赣": "bi_gan",
    "zhang_yimou": "zhang_yimou",
    "张艺谋": "zhang_yimou",
    "hou_hsiao_hsien": "hou_hsiao_hsien",
    "hou": "hou_hsiao_hsien",
    "侯孝贤": "hou_hsiao_hsien",
    "park_chan_wook": "park_chan_wook",
    "park": "park_chan_wook",
    "朴赞郁": "park_chan_wook",
    "malick": "malick",
    "马力克": "malick",
    "michael_mann": "michael_mann",
    "mann": "michael_mann",
    "迈克尔·曼": "michael_mann",
    "迈克尔曼": "michael_mann",
    "coen_brothers": "coen_brothers",
    "coen": "coen_brothers",
    "科恩": "coen_brothers",
    "科恩兄弟": "coen_brothers",
}


def resolve_lens_id(raw: str) -> str:
    key = (raw or "").strip().lower().replace("-", "_").replace(" ", "_")
    # Try alias table with original and normalized
    for candidate in ((raw or "").strip(), key):
        if candidate in LENS_ALIASES:
            return LENS_ALIASES[candidate]
        low = candidate.lower()
        if low in LENS_ALIASES:
            return LENS_ALIASES[low]
    if key in LENS_CATALOG:
        return key
    raise KeyError(
        f"Unknown director lens {raw!r}. "
        f"Known ids: {', '.join(sorted(LENS_CATALOG))}"
    )


def lens_module_path(lens_id: str, *, styles_root: Path | None = None) -> Path:
    lid = resolve_lens_id(lens_id) if lens_id not in LENS_CATALOG else lens_id
    stem, _ = LENS_CATALOG[lid]
    root = styles_root or AGENTS_LENS_ROOT
    return root / f"{stem}.md"


def list_lenses(*, styles_root: Path | None = None) -> list[dict[str, Any]]:
    root = styles_root or AGENTS_LENS_ROOT
    rows: list[dict[str, Any]] = []
    for lid, (stem, label) in LENS_CATALOG.items():
        path = root / f"{stem}.md"
        rows.append(
            {
                "id": lid,
                "label": label,
                "module": f"{stem}.md",
                "installed": path.is_file(),
            }
        )
    return rows


def _strip_inline_comments(block: str) -> str:
    out: list[str] = []
    for line in block.splitlines():
        if "#" in line:
            line = line.split("#", 1)[0].rstrip()
        out.append(line)
    return "\n".join(out)


def _parse_quoted_list(inner: str) -> list[str]:
    items = re.findall(r"[\"']([^\"']+)[\"']", inner)
    if items:
        return [i.strip() for i in items if i.strip()]
    return [p.strip() for p in inner.split(",") if p.strip()]


def extract_style_params(module_text: str) -> dict[str, Any]:
    """Pull machine-usable fields from a DirectorSKILL style module (no PyYAML)."""
    params: dict[str, Any] = {}
    one = _ONE_LINE.search(module_text)
    if one:
        params["one_line"] = one.group(1).strip()

    fence = _YAML_FENCE.search(module_text)
    if not fence:
        return params
    raw = _strip_inline_comments(fence.group(1))
    params["style_yaml"] = fence.group(1).strip()

    sid = _STYLE_ID.search(raw)
    if sid:
        params["style_id"] = sid.group(1)

    nums = _NUM_LIST.search(raw)
    if nums:
        kit: list[int] = []
        for part in nums.group(1).split(","):
            part = part.strip()
            if re.fullmatch(r"-?\d+", part):
                kit.append(int(part))
        if kit:
            params["lens_kit_mm"] = kit

    for m in _STR_LIST.finditer(raw):
        key, inner = m.group(1), m.group(2)
        params[key] = _parse_quoted_list(inner)

    mb = _MOTION.search(raw)
    if mb:
        params["motion_budget"] = mb.group(1)

    asl = _ASL.search(raw)
    if asl:
        params["avg_shot_length_s"] = asl.group(1).strip().rstrip(",")

    return params


def shot_craft_hints(params: dict[str, Any]) -> dict[str, str]:
    """Suggest set-shot fields from extracted style params (starting defaults only)."""
    hints: dict[str, str] = {}
    kit = params.get("lens_kit_mm") or []
    sizes = params.get("shot_size_bias") or []
    prefer = params.get("prefer") or []
    mm = kit[0] if kit else 35
    size_label = sizes[0] if sizes else "framed beat"
    hints["size"] = f"{size_label}, {mm}mm"
    if prefer:
        hints["move"] = prefer[0]
    elif params.get("motion_budget") == "low":
        hints["move"] = "locked or constant-speed axial move"
    else:
        hints["move"] = "one sealed camera move"
    holds = []
    if params.get("avoid"):
        holds.append("avoid: " + "; ".join(params["avoid"][:3]))
    if params.get("avg_shot_length_s"):
        holds.append(f"ASL target {params['avg_shot_length_s']}")
    if holds:
        hints["holds"] = " | ".join(holds)
    if params.get("one_line"):
        hints["purpose"] = params["one_line"][:120]
    return hints


def write_adhoc_lens(
    project: Path,
    *,
    notes_path: Path | None = None,
    notes_text: str = "",
    lens_id: str = "adhoc",
    label: str = "Project look (ad-hoc)",
    note: str = "project look notes; methods/density only — do not copy reference cast/plot/shots",
) -> list[Path]:
    """Write DIRECTOR_LENS from freeform look notes (no named-director module)."""
    text = notes_text.strip()
    source = "inline"
    if notes_path is not None:
        path = notes_path if notes_path.is_absolute() else (project / notes_path)
        if not path.is_file():
            path = ROOT / notes_path
        if not path.is_file():
            raise FileNotFoundError(f"notes file not found: {notes_path}")
        text = path.read_text(encoding="utf-8").strip()
        try:
            source = str(path.relative_to(project))
        except ValueError:
            source = str(path)

    if not text:
        raise ValueError("adhoc lens needs --from-notes text or file contents")

    # Prefer first markdown bullet block as one_line / prefer heuristics
    one_line = ""
    prefer: list[str] = []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("#"):
            continue
        if s.startswith(("-", "*", "1.", "2.", "3.", "4.", "5.")):
            bullet = re.sub(r"^([-*]|\d+\.)\s*", "", s).strip()
            if bullet.startswith("**") and "**" in bullet[2:]:
                # "**One world**: rest" → keep full
                bullet = re.sub(r"^\*\*(.+?)\*\*\s*:?\s*", r"\1: ", bullet)
            if not one_line:
                one_line = bullet[:160]
            prefer.append(bullet[:120])
        if len(prefer) >= 6:
            break

    hints = {
        "size": "wide geography then reaction CU / prop CU",
        "move": "patient holds; one sealed move per beat",
        "holds": "warm key, dense set dressing, unified lighting language",
        "purpose": one_line or label,
    }
    params = {
        "style_id": lens_id,
        "one_line": one_line or label,
        "prefer": prefer or [hints["move"]],
        "motion_budget": "low",
        "avg_shot_length_s": "hold long enough to read faces",
        "notes_excerpt": text[:4000],
    }

    out_dir = project / "artifacts" / "engines"
    out_dir.mkdir(parents=True, exist_ok=True)
    md_path = out_dir / "DIRECTOR_LENS.md"
    md_path.write_text(
        "\n".join(
            [
                "# Director lens (ad-hoc project look)",
                "",
                f"- id: `{lens_id}`",
                f"- label: {label}",
                f"- source: {source}",
                "- module_present: adhoc (no cinematic-director module)",
                f"- note: {note}",
                "- params: `artifacts/engines/director_lens.json`",
                "",
                "## Rules",
                "",
                "- Project look overlay — not a named-director authorized method.",
                "- Borrow density / light / camera patience only; do not copy reference cast, plot, or shots.",
                "- Do **not** run `apply-lens --force` on sealed picture-first projects without user OK.",
                "",
                "## Notes",
                "",
                text,
                "",
                "## Suggested defaults",
                "",
                f"- size: {hints['size']}",
                f"- move: {hints['move']}",
                f"- holds: {hints['holds']}",
                "",
                "## Next",
                "",
                "1. `lens-hints` to preview JSON.",
                "2. Refine new stubs by hand or `apply-lens` **without** `--force` if stubs remain.",
                "3. Keep delivery chrome off (ShotLabels); grade via FilmLook / plates.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    payload = {
        "id": lens_id,
        "label": label,
        "module": None,
        "module_present": False,
        "adhoc": True,
        "source": source,
        "note": note,
        "params": params,
        "shot_craft_hints": hints,
    }
    jpath = out_dir / "director_lens.json"
    jpath.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    stamp_project_lens(project, lens_id)
    return [md_path, jpath]


def write_director_lens(
    project: Path,
    lens: str,
    *,
    note: str = "high-level method only; original shots for this story",
    styles_root: Path | None = None,
) -> list[Path]:
    """Write DIRECTOR_LENS.md + director_lens.json for one resolved lens id."""
    lid = resolve_lens_id(lens)
    stem, label = LENS_CATALOG[lid]
    module = lens_module_path(lid, styles_root=styles_root)
    out_dir = project / "artifacts" / "engines"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "DIRECTOR_LENS.md"
    installed = module.is_file()
    module_text = module.read_text(encoding="utf-8") if installed else ""
    params = extract_style_params(module_text) if module_text else {}
    hints = shot_craft_hints(params) if params else {}

    lines = [
        "# Director lens",
        "",
        f"- id: `{lid}`",
        f"- label: {label}",
        f"- source: cinematic-director / references/director_styles/{stem}.md",
        f"- module_present: {'yes' if installed else 'no — install DirectorSKILL → .agents/skills/cinematic-director'}",
        f"- note: {note}",
        f"- params: `artifacts/engines/director_lens.json`",
        "",
        "## Rules",
        "",
        "- One lens at a time for this project pass.",
        "- Methods / grammar only — do not copy real-film shots, dialogue, characters, or plots.",
        "- Apply via `director-lens-bridge` + `shot-director` / `set-shot`, then `sync-scene-plan`.",
        "",
    ]
    if hints:
        lines += [
            "## Suggested set-shot defaults (edit per beat)",
            "",
            f"- size: {hints.get('size', '')}",
            f"- move: {hints.get('move', '')}",
            f"- holds: {hints.get('holds', '')}",
            f"- purpose seed: {hints.get('purpose', '')}",
            "",
            "```bash",
            f'uv run tools/dramatron_scaffold.py set-shot --project {project.as_posix()} \\',
            f'  --shot SH-001 --size "{hints.get("size", "")}" --move "{hints.get("move", "")}"',
            "```",
            "",
        ]
    lines += [
        "## Next",
        "",
        f"1. Read `.agents/skills/cinematic-director/references/director_styles/{stem}.md`.",
        "2. `uv run tools/dramatron_scaffold.py lens-hints --project <path>`",
        "3. `uv run tools/dramatron_scaffold.py apply-lens --project <path>` "
        "(stubs only; refine non-stubs by hand).",
        "4. Refresh `engines` / `sync-scene-plan --from-motion` as needed.",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")

    payload = {
        "id": lid,
        "label": label,
        "module": f"{stem}.md",
        "module_present": installed,
        "note": note,
        "params": params,
        "shot_craft_hints": hints,
    }
    jpath = out_dir / "director_lens.json"
    jpath.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    stamp_project_lens(project, lid)
    return [path, jpath]


def stamp_project_lens(project: Path, lens_id: str) -> None:
    """Record director_lens id on project.json when the file exists or can be created lightly."""
    pj_path = project / "project.json"
    pj: dict[str, Any] = {}
    if pj_path.is_file():
        try:
            loaded = json.loads(pj_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                pj = loaded
        except json.JSONDecodeError:
            pj = {}
    elif not project.is_dir():
        return
    else:
        # Do not invent a full project.json; only stamp when one already exists
        return
    if pj.get("director_lens") == lens_id:
        return
    pj["director_lens"] = lens_id
    pj_path.write_text(json.dumps(pj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_director_lens(project: Path) -> dict[str, Any] | None:
    """Load director_lens.json if present, else parse DIRECTOR_LENS.md."""
    jpath = project / "artifacts" / "engines" / "director_lens.json"
    if jpath.is_file():
        try:
            data = json.loads(jpath.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                data["path"] = str(jpath)
                return data
        except json.JSONDecodeError:
            pass

    path = project / "artifacts" / "engines" / "DIRECTOR_LENS.md"
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8")
    data: dict[str, Any] = {"path": str(path), "raw": text}
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("- id:"):
            data["id"] = s.split(":", 1)[1].strip().strip("`")
        elif s.startswith("- label:"):
            data["label"] = s.split(":", 1)[1].strip()
        elif s.startswith("- source:"):
            data["source"] = s.split(":", 1)[1].strip()
    return data


def lens_hints_report(project: Path) -> dict[str, Any]:
    """Return shot_craft_hints + params for the active project lens."""
    loaded = load_director_lens(project)
    if not loaded:
        return {"ok": False, "error": "No DIRECTOR_LENS.md / director_lens.json — run set-lens first"}
    hints = loaded.get("shot_craft_hints") or {}
    params = loaded.get("params") or {}
    if not hints and params:
        hints = shot_craft_hints(params)
    return {
        "ok": True,
        "id": loaded.get("id"),
        "label": loaded.get("label"),
        "shot_craft_hints": hints,
        "params": {
            k: params[k]
            for k in (
                "lens_kit_mm",
                "prefer",
                "avoid",
                "shot_size_bias",
                "motion_budget",
                "avg_shot_length_s",
                "one_line",
                "negative_prompt_adds",
            )
            if k in params
        },
    }


_MOTION_HEADER = re.compile(r"^##\s+(SH-\d+)\b.*$", re.IGNORECASE | re.MULTILINE)
_MOTION_CRAFT = {
    "size_angle_lens": re.compile(
        r"(^-\s*Size,\s*angle,\s*lens\s*:\s*)(.+?)(\s*)$",
        re.IGNORECASE | re.MULTILINE,
    ),
    "move": re.compile(r"(^-\s*Move\s*:\s*)(.+?)(\s*)$", re.IGNORECASE | re.MULTILINE),
    "holds": re.compile(r"(^-\s*Holds\s*:\s*)(.+?)(\s*)$", re.IGNORECASE | re.MULTILINE),
}


def sync_motion_craft_from_shots(
    project: Path,
    shot_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Patch Size/Move/Holds lines inside existing MOTION.md ## SH-… sections."""
    from lib.scripting.dramatron import load_shot_list

    motion_path = project / "MOTION.md"
    if not motion_path.is_file():
        return {"ok": False, "synced": [], "error": "no MOTION.md"}

    try:
        shots = {str(s.get("id", "")).upper(): s for s in load_shot_list(project)}
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        return {"ok": False, "synced": [], "error": str(exc)}

    want = {sid.upper() for sid in shot_ids} if shot_ids else None
    text = motion_path.read_text(encoding="utf-8")
    headers = list(_MOTION_HEADER.finditer(text))
    if not headers:
        return {"ok": False, "synced": [], "error": "MOTION.md has no ## SH-… sections"}

    parts: list[str] = []
    synced: list[str] = []
    cursor = 0
    for i, m in enumerate(headers):
        start = m.start()
        end = headers[i + 1].start() if i + 1 < len(headers) else len(text)
        parts.append(text[cursor:start])
        section = text[start:end]
        sid = m.group(1).upper()
        sh = shots.get(sid)
        if sh and (want is None or sid in want):
            for field, rx in _MOTION_CRAFT.items():
                val = sh.get(field)
                if val is None or val == "":
                    continue

                def _sub(match: re.Match[str], value: str = str(val)) -> str:
                    return f"{match.group(1)}{value}{match.group(3)}"

                if rx.search(section):
                    section = rx.sub(_sub, section, count=1)
                else:
                    # Insert after Purpose line when missing
                    purpose = re.search(
                        r"(^-\s*Purpose\s*:\s*.+\s*$)",
                        section,
                        re.IGNORECASE | re.MULTILINE,
                    )
                    label = {
                        "size_angle_lens": "Size, angle, lens",
                        "move": "Move",
                        "holds": "Holds",
                    }[field]
                    line = f"- {label}: {val}\n"
                    if purpose:
                        insert_at = purpose.end()
                        section = section[:insert_at] + "\n" + line + section[insert_at:]
                    else:
                        section = section.rstrip() + "\n" + line + "\n"
            synced.append(sid)
        parts.append(section)
        cursor = end
    parts.append(text[cursor:])
    motion_path.write_text("".join(parts), encoding="utf-8")
    return {"ok": True, "synced": synced, "path": str(motion_path)}


def apply_lens_to_stubs(
    project: Path,
    *,
    force: bool = False,
    sync_motion: bool = True,
    title: str = "",
    logline: str = "",
) -> dict[str, Any]:
    """Merge active lens craft hints into stub shots (skip refined craft unless force).

    Only patches size_angle_lens / move / holds. Does not invent dialogue or plots.
    Optionally syncs those fields into MOTION.md sections.
    """
    from lib.scripting.dramatron import (  # local import avoids cycle at module load
        load_shot_list,
        save_shot_list,
        shot_is_stub,
    )

    report = lens_hints_report(project)
    if not report.get("ok"):
        return {"ok": False, "error": report.get("error"), "updated": [], "skipped": []}

    hints = report.get("shot_craft_hints") or {}
    if not hints.get("size") and not hints.get("move"):
        return {
            "ok": False,
            "error": "Active lens has no usable shot_craft_hints (re-run set-lens with modules installed)",
            "updated": [],
            "skipped": [],
        }

    try:
        shots = load_shot_list(project)
    except FileNotFoundError:
        return {
            "ok": False,
            "error": "No shot_list.json — export / shots first",
            "updated": [],
            "skipped": [],
        }

    updated: list[str] = []
    skipped: list[str] = []
    for sh in shots:
        sid = str(sh.get("id") or "")
        if not sid:
            continue
        if not force and not shot_is_stub(sh):
            skipped.append(sid)
            continue
        if hints.get("size"):
            sh["size_angle_lens"] = hints["size"]
        if hints.get("move"):
            sh["move"] = hints["move"]
        if hints.get("holds"):
            sh["holds"] = hints["holds"]
        elif force or shot_is_stub(sh):
            # Clear stub/TBD holds when we sealed size/move
            holds = str(sh.get("holds") or "")
            if "tbd" in holds.lower() or "stub" in holds.lower():
                sh["holds"] = "lens grammar applied; refine per beat"
        # Tag for agents without claiming the shot is final
        sh["director_lens"] = report.get("id")
        updated.append(sid)

    save_shot_list(project, shots, title=title, logline=logline)
    if report.get("id"):
        stamp_project_lens(project, str(report["id"]))

    motion_sync: dict[str, Any] | None = None
    if sync_motion and updated:
        motion_sync = sync_motion_craft_from_shots(project, updated)

    return {
        "ok": True,
        "id": report.get("id"),
        "updated": updated,
        "skipped": skipped,
        "force": force,
        "hints": hints,
        "motion_sync": motion_sync,
    }
