"""Heuristic still-gate checks before spending on I2V."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from PIL import Image, ImageStat


@dataclass
class StillFinding:
    level: str  # error | warn | info
    rule: str
    message: str


@dataclass
class StillReport:
    path: str
    ok: bool
    width: int
    height: int
    mean_luma: float
    findings: list[StillFinding]

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        return d


def check_still(
    path: Path,
    *,
    min_side: int = 512,
    prefer_multiple_of: int = 64,
    overexpose_mean: float = 245.0,
    underexpose_mean: float = 18.0,
    max_aspect: float = 3.5,
) -> StillReport:
    findings: list[StillFinding] = []
    if not path.exists():
        return StillReport(
            path=str(path),
            ok=False,
            width=0,
            height=0,
            mean_luma=0.0,
            findings=[StillFinding("error", "missing", f"file not found: {path}")],
        )

    try:
        with Image.open(path) as im:
            rgb = im.convert("RGB")
            w, h = rgb.size
            gray = rgb.convert("L")
            stats = ImageStat.Stat(gray)
            mean = float(stats.mean[0])
            hist = gray.histogram()
    except OSError as exc:
        return StillReport(
            path=str(path),
            ok=False,
            width=0,
            height=0,
            mean_luma=0.0,
            findings=[StillFinding("error", "unreadable", str(exc))],
        )

    if min(w, h) < min_side:
        findings.append(
            StillFinding(
                "error",
                "resolution",
                f"{w}x{h} shorter side < {min_side} — upscale or regenerate still",
            )
        )
    if w % prefer_multiple_of or h % prefer_multiple_of:
        findings.append(
            StillFinding(
                "warn",
                "align_64",
                f"{w}x{h} not divisible by {prefer_multiple_of}; ltx2 will pad/crop",
            )
        )
    aspect = max(w, h) / max(min(w, h), 1)
    if aspect > max_aspect:
        findings.append(
            StillFinding(
                "warn",
                "aspect",
                f"extreme aspect {aspect:.2f}:1 — LTX may stretch or letterbox poorly",
            )
        )
    if mean >= overexpose_mean:
        findings.append(
            StillFinding(
                "error",
                "overexpose",
                f"mean luma {mean:.1f} ≥ {overexpose_mean} — likely clipped highlights / white plate",
            )
        )
    elif mean <= underexpose_mean:
        findings.append(
            StillFinding(
                "error",
                "underexpose",
                f"mean luma {mean:.1f} ≤ {underexpose_mean} — nearly black still",
            )
        )
    elif mean > 220:
        findings.append(StillFinding("warn", "bright", f"mean luma {mean:.1f} is very bright"))
    elif mean < 35:
        findings.append(StillFinding("warn", "dark", f"mean luma {mean:.1f} is very dark"))

    # Cheap text-pollution heuristic: extremes with scarce midtones → blank/UI plate risk
    total = sum(hist) or 1
    extremes = (sum(hist[:8]) + sum(hist[-8:])) / total
    mid = sum(hist[40:216]) / total
    if extremes > 0.55 and mid < 0.25:
        findings.append(
            StillFinding(
                "warn",
                "flat_or_ui",
                "high extreme-pixel share — check for blank plates or burned UI text",
            )
        )

    ok = not any(f.level == "error" for f in findings)
    return StillReport(
        path=str(path),
        ok=ok,
        width=w,
        height=h,
        mean_luma=round(mean, 2),
        findings=findings,
    )


def check_stills(paths: list[Path], **kwargs: Any) -> list[StillReport]:
    return [check_still(p, **kwargs) for p in paths]
