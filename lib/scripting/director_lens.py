"""Named-director method lenses (DirectorSKILL) for story-film directing.

High-level grammar only — never authorized copies of shots, dialogue, characters, or plots.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
AGENTS_LENS_ROOT = ROOT / ".agents" / "skills" / "cinematic-director" / "references" / "director_styles"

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


def write_director_lens(
    project: Path,
    lens: str,
    *,
    note: str = "high-level method only; original shots for this story",
    styles_root: Path | None = None,
) -> Path:
    """Write artifacts/engines/DIRECTOR_LENS.md for one resolved lens id."""
    lid = resolve_lens_id(lens)
    stem, label = LENS_CATALOG[lid]
    module = lens_module_path(lid, styles_root=styles_root)
    out_dir = project / "artifacts" / "engines"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / "DIRECTOR_LENS.md"
    installed = module.is_file()
    lines = [
        "# Director lens",
        "",
        f"- id: `{lid}`",
        f"- label: {label}",
        f"- source: cinematic-director / references/director_styles/{stem}.md",
        f"- module_present: {'yes' if installed else 'no — install DirectorSKILL → .agents/skills/cinematic-director'}",
        f"- note: {note}",
        "",
        "## Rules",
        "",
        "- One lens at a time for this project pass.",
        "- Methods / grammar only — do not copy real-film shots, dialogue, characters, or plots.",
        "- Apply via `director-lens-bridge` + `shot-director` / `set-shot`, then `sync-scene-plan`.",
        "",
        "## Next",
        "",
        f"1. Read `.agents/skills/cinematic-director/references/director_styles/{stem}.md`.",
        "2. Rewrite stub shots under that grammar (`dramatron_scaffold.py set-shot …`).",
        "3. `uv run tools/dramatron_scaffold.py engines --project <path>` to refresh HANDOFF.",
        "",
    ]
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def load_director_lens(project: Path) -> dict[str, Any] | None:
    """Parse artifacts/engines/DIRECTOR_LENS.md if present."""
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
