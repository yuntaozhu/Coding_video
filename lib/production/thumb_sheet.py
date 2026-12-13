"""Mock YouTube search row: candidates at 320px beside neighbour thumbs, light and dark.

Measures mean relative luminance of each candidate against the page ground (same WCAG
formula as mark_sheet) so a dark card on a dark page is caught before publish.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

THUMB_W = 320
THUMB_H = 180  # 16:9
MIN_PAGE_CONTRAST = 1.35  # mean thumb luminance vs page; under this, it sinks into the ground
PAGE_LIGHT = "#f1f1f1"
PAGE_DARK = "#0f0f0f"
CARD_LIGHT = "#ffffff"
CARD_DARK = "#212121"
INK_LIGHT = "#0f0f0f"
INK_DARK = "#f1f1f1"
MUTED_LIGHT = "#606060"
MUTED_DARK = "#aaaaaa"


def rgb(hexc: str) -> tuple[int, int, int]:
    h = hexc.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def relative_luminance(hexc: str) -> float:
    lin = [
        (c / 255 / 12.92) if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4
        for c in rgb(hexc)
    ]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast_ratio(a: str, b: str) -> float:
    la, lb = sorted((relative_luminance(a), relative_luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def mean_luminance(image) -> float:
    """Relative luminance of the average RGB of an opaque image."""
    from PIL import Image

    im = image.convert("RGB")
    small = im.resize((32, 18), Image.Resampling.BOX)
    pixels = list(small.getdata())
    r = sum(p[0] for p in pixels) / len(pixels)
    g = sum(p[1] for p in pixels) / len(pixels)
    b = sum(p[2] for p in pixels) / len(pixels)
    return relative_luminance(
        f"#{int(r):02x}{int(g):02x}{int(b):02x}"
    )


def load_thumb(path: Path, *, width: int = THUMB_W, height: int = THUMB_H):
    from PIL import Image

    im = Image.open(path).convert("RGB")
    # Cover-fit into 16:9 cell
    scale = max(width / im.width, height / im.height)
    nw, nh = int(im.width * scale), int(im.height * scale)
    im = im.resize((nw, nh), Image.Resampling.LANCZOS)
    left = (nw - width) // 2
    top = (nh - height) // 2
    return im.crop((left, top, left + width, top + height))


def list_neighbour_images(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    out: list[Path] = []
    for p in sorted(folder.iterdir()):
        if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"} and p.is_file():
            out.append(p)
    return out


def measure_candidate(path: Path, *, page_hex: str) -> dict[str, Any]:
    im = load_thumb(path)
    mean_l = mean_luminance(im)
    page_l = relative_luminance(page_hex)
    # Contrast of mean thumb colour vs page (not WCAG text; a sink check)
    hi, lo = sorted((mean_l, page_l), reverse=True)
    ratio = (hi + 0.05) / (lo + 0.05)
    return {
        "path": str(path),
        "mean_luminance": round(mean_l, 4),
        "page_luminance": round(page_l, 4),
        "page_contrast": round(ratio, 2),
        "sinks": ratio < MIN_PAGE_CONTRAST,
    }


def build_sheet(
    candidates: list[tuple[str, Path]],
    neighbours: list[Path],
    *,
    title: str,
    query: str = "",
    out: Path | None = None,
) -> dict[str, Any]:
    """Draw light + dark mock search pages. Returns measurements + sheet path."""
    from PIL import Image, ImageDraw, ImageFont

    warnings: list[str] = []
    report: dict[str, Any] = {
        "title": title,
        "query": query,
        "thumb_w": THUMB_W,
        "candidates": {},
        "neighbours": [str(p) for p in neighbours],
        "warnings": warnings,
    }

    try:
        font = ImageFont.truetype("arial.ttf", 18)
        font_sm = ImageFont.truetype("arial.ttf", 14)
        font_lg = ImageFont.truetype("arial.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
        font_sm = font
        font_lg = font

    pages: list[Image.Image] = []
    for theme, page_hex, card_hex, ink, muted in (
        ("light", PAGE_LIGHT, CARD_LIGHT, INK_LIGHT, MUTED_LIGHT),
        ("dark", PAGE_DARK, CARD_DARK, INK_DARK, MUTED_DARK),
    ):
        theme_rows: list[dict[str, Any]] = []
        for label, path in candidates:
            m = measure_candidate(path, page_hex=page_hex)
            m["label"] = label
            theme_rows.append(m)
            if m["sinks"]:
                warnings.append(
                    f"{label} on {theme} page: mean luminance contrast {m['page_contrast']}:1 "
                    f"(under {MIN_PAGE_CONTRAST:g}:1); change lightness, not hue"
                )
        report["candidates"][theme] = theme_rows

        # Layout: title bar + query + our candidates row + neighbours grid
        pad = 24
        gap = 16
        cols = 3
        n_cand = max(1, len(candidates))
        n_nb = len(neighbours)
        rows_nb = (n_nb + cols - 1) // cols if n_nb else 0
        header = 110
        cand_block = 40 + THUMB_H + 48
        nb_block = rows_nb * (THUMB_H + 56) + (40 if rows_nb else 0)
        width = pad * 2 + cols * THUMB_W + (cols - 1) * gap
        height = pad * 2 + header + cand_block + nb_block + 40
        page = Image.new("RGB", (width, height), rgb(page_hex))
        d = ImageDraw.Draw(page)
        d.text((pad, pad), "Search (mock)", fill=rgb(ink), font=font_lg)
        qline = query or "(neighbours from folder)"
        d.text((pad, pad + 32), qline[:80], fill=rgb(muted), font=font_sm)
        d.text((pad, pad + 60), "Your candidates @ 320px", fill=rgb(ink), font=font)

        x = pad
        y = pad + header
        for i, (label, path) in enumerate(candidates):
            thumb = load_thumb(path)
            # card
            d.rectangle(
                [x - 4, y - 4, x + THUMB_W + 4, y + THUMB_H + 36],
                fill=rgb(card_hex),
            )
            page.paste(thumb, (x, y))
            d.text((x, y + THUMB_H + 8), f"{label}: {title[:42]}", fill=rgb(ink), font=font_sm)
            x += THUMB_W + gap
            if (i + 1) % cols == 0:
                x = pad
                y += THUMB_H + 56

        y = pad + header + cand_block
        if neighbours:
            d.text((pad, y - 28), "Neighbours on this search", fill=rgb(ink), font=font)
            x = pad
            for i, path in enumerate(neighbours):
                thumb = load_thumb(path)
                d.rectangle(
                    [x - 4, y - 4, x + THUMB_W + 4, y + THUMB_H + 28],
                    fill=rgb(card_hex),
                )
                page.paste(thumb, (x, y))
                d.text((x, y + THUMB_H + 6), path.stem[:40], fill=rgb(muted), font=font_sm)
                x += THUMB_W + gap
                if (i + 1) % cols == 0:
                    x = pad
                    y += THUMB_H + 56
        pages.append(page)

    # Stack light over dark
    total_h = sum(p.height for p in pages) + 16
    total_w = max(p.width for p in pages)
    sheet = Image.new("RGB", (total_w, total_h), rgb("#888888"))
    y = 0
    for p in pages:
        sheet.paste(p, (0, y))
        y += p.height + 16

    sheet_path = out
    if sheet_path is None:
        sheet_path = Path("out") / "thumb-sheet.png"
    sheet_path = Path(sheet_path)
    sheet_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = sheet_path.with_name(sheet_path.name + ".tmp.png")
    sheet.save(tmp)
    tmp.replace(sheet_path)
    report["sheet"] = str(sheet_path)
    report["warnings"] = warnings
    return report


def fetch_youtube_thumbnails(
    query: str,
    *,
    account: str = "default",
    max_results: int = 9,
    dest: Path,
) -> list[Path]:
    """Download high thumbs for a search query into dest. Needs youtube extra + cached token."""
    import sys
    import urllib.request

    dest.mkdir(parents=True, exist_ok=True)
    # Late import so offline --neighbours works without the youtube extra
    sys_path_tools = Path(__file__).resolve().parents[2] / "tools"
    if str(sys_path_tools) not in sys.path:
        sys.path.insert(0, str(sys_path_tools))
    import youtube_upload as yu  # noqa: WPS433

    creds = yu.get_credentials(account, None, allow_interactive=False)
    yt = yu.build_service(creds)
    resp = (
        yt.search()
        .list(q=query, part="snippet", type="video", maxResults=max_results)
        .execute()
    )
    paths: list[Path] = []
    for i, item in enumerate(resp.get("items") or []):
        sn = item.get("snippet") or {}
        thumbs = (sn.get("thumbnails") or {})
        url = None
        for key in ("maxres", "high", "medium", "default"):
            if key in thumbs and thumbs[key].get("url"):
                url = thumbs[key]["url"]
                break
        if not url:
            continue
        vid = (item.get("id") or {}).get("videoId") or f"{i:02d}"
        out = dest / f"{i:02d}-{vid}.jpg"
        urllib.request.urlretrieve(url, out)
        paths.append(out)
        meta = {
            "videoId": vid,
            "title": sn.get("title"),
            "channel": sn.get("channelTitle"),
        }
        out.with_suffix(".json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return paths
