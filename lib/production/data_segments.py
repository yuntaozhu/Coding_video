"""Recurring review metrics: JSON per metric, narration number check, re-voice list.

Used for quarterly townhalls / monthly KPI films. Agents refresh metric JSON from
a script, then `check` refuses a render when spoken numbers disagree with the data.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

VERSION = "1.0"

# Spoken forms we accept for a numeric value (extend carefully).
_WORD_NUMBERS = {
    "zero": 0,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "eleven": 11,
    "twelve": 12,
    "thirteen": 13,
    "fourteen": 14,
    "fifteen": 15,
    "sixteen": 16,
    "seventeen": 17,
    "eighteen": 18,
    "nineteen": 19,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
    "hundred": 100,
    "thousand": 1000,
    "million": 1_000_000,
}


def metric_stub(
    metric_id: str,
    *,
    label: str,
    value: float | int | str,
    unit: str = "",
    period: str = "monthly",
    spoken: str | None = None,
) -> dict[str, Any]:
    """One metric file shape (artifacts/metrics/<id>.json)."""
    return {
        "version": VERSION,
        "id": metric_id,
        "label": label,
        "value": value,
        "unit": unit,
        "period": period,  # monthly | quarterly | weekly
        "checked": None,  # ISO date when a human/script last verified
        "source": "",
        "spoken": spoken or _default_spoken(value, unit),
        "narration_files": [],  # relative paths that must contain spoken / digits
        "zoom": {"monthly": True, "quarterly": True},
    }


def _default_spoken(value: float | int | str, unit: str) -> str:
    if isinstance(value, float) and value == int(value):
        value = int(value)
    text = str(value)
    if unit:
        text = f"{text} {unit}".strip()
    return text


def load_metric(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: metric must be an object")
    if data.get("version") != VERSION:
        raise ValueError(f"{path}: unsupported version {data.get('version')!r}")
    for key in ("id", "value", "spoken"):
        if key not in data:
            raise ValueError(f"{path}: missing {key}")
    return data


def load_metrics_dir(folder: Path) -> list[dict[str, Any]]:
    if not folder.is_dir():
        return []
    out = []
    for path in sorted(folder.glob("*.json")):
        if path.name.startswith("_"):
            continue
        out.append(load_metric(path))
    return out


def _normalize_number_token(raw: str) -> str:
    return raw.replace(",", "").replace(" ", "").rstrip("%").lower()


def value_as_float(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        t = _normalize_number_token(value)
        try:
            return float(t)
        except ValueError:
            return None
    return None


def digits_in_text(text: str) -> list[str]:
    """Numeric tokens as they appear (commas allowed)."""
    return re.findall(r"\d[\d,]*(?:\.\d+)?%?", text)


def spoken_forms_match(text: str, metric: dict[str, Any]) -> bool:
    """True if narration contains the metric's spoken form or a digit equal to value."""
    spoken = str(metric.get("spoken") or "").strip()
    if spoken and spoken.lower() in text.lower():
        return True
    target = value_as_float(metric.get("value"))
    if target is None:
        return bool(spoken) and spoken.lower() in text.lower()
    for tok in digits_in_text(text):
        try:
            got = float(_normalize_number_token(tok))
        except ValueError:
            continue
        if abs(got - target) < 1e-9:
            return True
        # 12% vs 12
        if tok.endswith("%") and abs(got - target) < 1e-9:
            return True
    # Simple word numbers for small ints
    if target == int(target) and 0 <= int(target) <= 20:
        words = [k for k, v in _WORD_NUMBERS.items() if v == int(target)]
        for w in words:
            if re.search(rf"\b{re.escape(w)}\b", text.lower()):
                return True
    return False


def check_metric_against_files(
    metric: dict[str, Any],
    *,
    project: Path,
) -> list[dict[str, str]]:
    """Return findings when a listed narration file lacks the metric's number."""
    findings: list[dict[str, str]] = []
    files = metric.get("narration_files") or []
    if not files:
        findings.append(
            {
                "level": "warn",
                "metric": str(metric.get("id")),
                "message": "no narration_files listed; check skipped for this metric",
            }
        )
        return findings
    for rel in files:
        path = (project / rel).resolve()
        if not path.is_file():
            findings.append(
                {
                    "level": "error",
                    "metric": str(metric.get("id")),
                    "file": str(rel),
                    "message": f"narration file missing: {rel}",
                }
            )
            continue
        text = path.read_text(encoding="utf-8")
        if not spoken_forms_match(text, metric):
            findings.append(
                {
                    "level": "error",
                    "metric": str(metric.get("id")),
                    "file": str(rel),
                    "message": (
                        f"narration does not contain value {metric.get('value')!r} "
                        f"(spoken {metric.get('spoken')!r})"
                    ),
                }
            )
    return findings


def check_all(project: Path, metrics_dir: Path | None = None) -> dict[str, Any]:
    folder = metrics_dir or (project / "artifacts" / "metrics")
    metrics = load_metrics_dir(folder)
    findings: list[dict[str, str]] = []
    for m in metrics:
        findings.extend(check_metric_against_files(m, project=project))
    errors = [f for f in findings if f.get("level") == "error"]
    return {
        "ok": not errors,
        "metrics": len(metrics),
        "findings": findings,
        "metrics_dir": str(folder),
    }


def lines_needing_revoice(
    project: Path,
    metrics_dir: Path | None = None,
) -> list[dict[str, Any]]:
    """Narration files that fail the number check (only those with numbers to update)."""
    report = check_all(project, metrics_dir)
    out = []
    seen: set[str] = set()
    for f in report["findings"]:
        if f.get("level") != "error" or not f.get("file"):
            continue
        key = f"{f['metric']}:{f['file']}"
        if key in seen:
            continue
        seen.add(key)
        out.append({"metric": f["metric"], "file": f["file"], "message": f["message"]})
    return out


def apply_value(metric: dict[str, Any], value: float | int | str, *, spoken: str | None = None) -> dict[str, Any]:
    metric = dict(metric)
    metric["value"] = value
    metric["spoken"] = spoken or _default_spoken(value, str(metric.get("unit") or ""))
    return metric


def metrics_for_zoom(metrics: list[dict[str, Any]], zoom: str) -> list[dict[str, Any]]:
    """Filter metrics enabled for monthly | quarterly (see metric['zoom'])."""
    if zoom not in ("monthly", "quarterly"):
        raise ValueError(f"zoom must be monthly|quarterly, got {zoom!r}")
    out = []
    for m in metrics:
        z = m.get("zoom") or {}
        if isinstance(z, dict):
            if z.get(zoom, True):
                out.append(m)
        elif z is True or z == zoom:
            out.append(m)
    return out


def index_payload(metrics: list[dict[str, Any]], *, zoom: str | None = None) -> dict[str, Any]:
    """Remotion-friendly index: id, label, value, unit, spoken, period."""
    rows = metrics_for_zoom(metrics, zoom) if zoom else metrics
    return {
        "version": VERSION,
        "zoom": zoom,
        "metrics": [
            {
                "id": m.get("id"),
                "label": m.get("label"),
                "value": m.get("value"),
                "unit": m.get("unit") or "",
                "spoken": m.get("spoken"),
                "period": m.get("period"),
            }
            for m in rows
        ],
    }


def refresh_from_values(
    metrics_dir: Path,
    values: dict[str, Any],
    *,
    checked: str | None = None,
) -> list[str]:
    """Update metric files whose id appears in values. Returns updated ids."""
    updated: list[str] = []
    for path in sorted(metrics_dir.glob("*.json")):
        if path.name.startswith("_"):
            continue
        metric = load_metric(path)
        mid = str(metric["id"])
        if mid not in values:
            # also allow filename stem
            if path.stem not in values:
                continue
            mid_key = path.stem
        else:
            mid_key = mid
        raw = values[mid_key]
        spoken = None
        if isinstance(raw, dict):
            value = raw.get("value", raw.get("v"))
            spoken = raw.get("spoken")
            if raw.get("checked"):
                metric["checked"] = raw["checked"]
            if raw.get("source"):
                metric["source"] = raw["source"]
        else:
            value = raw
        if value is None:
            continue
        metric = apply_value(metric, value, spoken=spoken)
        if checked:
            metric["checked"] = checked
        path.write_text(json.dumps(metric, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        updated.append(mid)
    return updated


def parse_refresh_payload(raw: str | dict[str, Any]) -> dict[str, Any]:
    """Accept {\"nps\": 72} or {\"metrics\": {\"nps\": 72}} or list of {id,value}."""
    if isinstance(raw, str):
        data = json.loads(raw)
    else:
        data = raw
    if not isinstance(data, dict):
        raise ValueError("refresh payload must be a JSON object")
    if "metrics" in data and isinstance(data["metrics"], dict):
        return dict(data["metrics"])
    if "metrics" in data and isinstance(data["metrics"], list):
        out: dict[str, Any] = {}
        for row in data["metrics"]:
            if isinstance(row, dict) and "id" in row:
                out[str(row["id"])] = row
        return out
    # flat map of id -> value
    skip = {"version", "checked", "source", "zoom"}
    return {k: v for k, v in data.items() if k not in skip}
