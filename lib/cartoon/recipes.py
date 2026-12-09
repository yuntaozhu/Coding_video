"""Interaction recipe registry + project overrides."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .compile_timeline import _RECIPES


def default_recipes() -> dict[str, list[dict[str, Any]]]:
    return {k: [dict(a) for a in v] for k, v in _RECIPES.items()}


def load_recipe_overrides(path: Path | None) -> dict[str, list[dict[str, Any]]]:
    recipes = default_recipes()
    if path is None or not path.is_file():
        return recipes
    data = json.loads(path.read_text(encoding="utf-8"))
    overrides = data.get("recipes") if isinstance(data, dict) else data
    if not isinstance(overrides, dict):
        return recipes
    for name, actions in overrides.items():
        if isinstance(actions, list) and actions:
            recipes[str(name)] = actions
    return recipes


def merge_plan_recipes(
    plan: dict[str, Any],
    base: dict[str, list[dict[str, Any]]] | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """beat_plan.recipes can override/extend built-ins."""
    recipes = {k: [dict(a) for a in v] for k, v in (base or default_recipes()).items()}
    custom = plan.get("recipes")
    if isinstance(custom, dict):
        for name, actions in custom.items():
            if isinstance(actions, list) and actions:
                recipes[str(name)] = actions
    return recipes
