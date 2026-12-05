"""Load style playbooks and optionally bridge brand.json colours."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
STYLES = ROOT / "styles"
BRANDS = ROOT / "brands"


def _parse_simple_yaml(text: str) -> dict[str, Any]:
    """Minimal YAML subset for our playbooks (no PyYAML required)."""
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(text) or {}
        if isinstance(data, dict):
            return data
    except ImportError:
        pass

    # Fallback: only support the keys we need via json if someone converts;
    # for yaml without PyYAML, prefer shipping .json siblings later.
    raise RuntimeError(
        "PyYAML not installed and playbook is YAML. "
        "Install pyyaml or pass a .json playbook."
    )


def load_playbook(
    name_or_path: str | Path,
    *,
    brand_override: str | None = None,
) -> dict[str, Any]:
    path = Path(name_or_path)
    if not path.suffix:
        # Prefer JSON (no PyYAML required)
        for ext in (".json", ".yaml", ".yml"):
            candidate = STYLES / f"{path.name}{ext}"
            if candidate.exists():
                path = candidate
                break
        else:
            path = STYLES / f"{path.name}.json"
    elif not path.is_absolute():
        if not path.exists():
            alt = STYLES / path.name
            if alt.exists():
                path = alt

    if not path.exists():
        raise FileNotFoundError(f"playbook not found: {name_or_path}")

    if path.suffix.lower() == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
    else:
        data = _parse_simple_yaml(path.read_text(encoding="utf-8"))

    brand_name = brand_override or data.get("brand_bridge")
    if brand_name:
        brand_path = BRANDS / brand_name / "brand.json"
        if brand_path.exists():
            brand = json.loads(brand_path.read_text(encoding="utf-8"))
            colors = brand.get("colors") or {}
            palette = data.setdefault("visual_language", {}).setdefault("color_palette", {})
            if colors.get("primary"):
                palette["primary"] = [colors["primary"]]
            if colors.get("accent"):
                palette["accent"] = [colors["accent"]]
            if colors.get("bgLight") or colors.get("cream"):
                palette["background"] = colors.get("bgLight") or colors.get("cream")
            if colors.get("textDark") or colors.get("ink"):
                palette["text"] = colors.get("textDark") or colors.get("ink")
            if colors.get("textLight"):
                palette["muted"] = colors["textLight"]
            data["_brand_bridged"] = brand_name

    data["_path"] = str(path)
    return data


def list_playbooks() -> list[str]:
    if not STYLES.is_dir():
        return []
    names: set[str] = set()
    for p in STYLES.iterdir():
        if p.suffix.lower() in (".yaml", ".yml", ".json"):
            names.add(p.stem)
    return sorted(names)
