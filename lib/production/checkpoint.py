"""Lightweight stage checkpoints + append-only decision log."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def checkpoint_path(project: Path, stage: str) -> Path:
    return project / "artifacts" / f"checkpoint_{stage}.json"


def decision_log_path(project: Path) -> Path:
    return project / "artifacts" / "decision_log.jsonl"


def write_checkpoint(
    project: Path,
    stage: str,
    status: str,
    *,
    artifacts: dict[str, Any] | None = None,
    notes: str | None = None,
    human_approved: bool | None = None,
    gate_report: dict[str, Any] | None = None,
) -> Path:
    """Write `artifacts/checkpoint_<stage>.json`."""
    dest_dir = project / "artifacts"
    dest_dir.mkdir(parents=True, exist_ok=True)
    path = checkpoint_path(project, stage)
    payload = {
        "stage": stage,
        "status": status,
        "updated": _utc_now(),
        "artifacts": artifacts or {},
        "notes": notes,
        "human_approved": human_approved,
        "gate_report": gate_report,
    }
    # Archive previous
    if path.exists():
        history = dest_dir / "history"
        history.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        archive = history / f"checkpoint_{stage}_{stamp}.json"
        archive.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def read_checkpoint(project: Path, stage: str) -> dict[str, Any] | None:
    path = checkpoint_path(project, stage)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def append_decision(
    project: Path,
    *,
    category: str,
    subject: str,
    choice: str,
    reason: str,
    alternatives: list[str] | None = None,
    confidence: float | None = None,
) -> Path:
    """Append one decision line (OpenMontage-style audit trail)."""
    dest_dir = project / "artifacts"
    dest_dir.mkdir(parents=True, exist_ok=True)
    path = decision_log_path(project)
    entry = {
        "ts": _utc_now(),
        "category": category,
        "subject": subject,
        "choice": choice,
        "reason": reason,
        "alternatives": alternatives or [],
        "confidence": confidence,
    }
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return path
