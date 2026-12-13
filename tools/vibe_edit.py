#!/usr/bin/env python3
"""Footage-first edit helpers adapted from davidcervinka/vibe-editing (MIT).

Cross-platform (Windows/macOS/Linux) FFmpeg wrappers + EDL render + self-eval.

  uv run tools/vibe_edit.py inventory --project projects/<name>
  uv run tools/vibe_edit.py silence-probe --src raw/a.mp4 [--out artifacts/silences.json]
  uv run tools/vibe_edit.py source-sheet --src raw/a.mp4 --out artifacts/a.sheet.png
  uv run tools/vibe_edit.py extract --src raw/a.mp4 --start 2.5 --dur 3 --out edit/b1.mp4
  uv run tools/vibe_edit.py quad --dur 3 --out edit/quad.mp4 --cells A,2.5 B,2.5 C,4 D,8.5 --sources A=raw/a.mp4 ...
  uv run tools/vibe_edit.py concat --out edit/picture.mp4 edit/b1.mp4 edit/b2.mp4
  uv run tools/vibe_edit.py endcard --out edit/end.mp4 --line1 "Built with" --line2 "Toolkit" [--bg edit/quad.mp4] [--mascot assets/mark.png]
  uv run tools/vibe_edit.py composite --video edit/picture.mp4 --out edit/picture_ov.mp4 --overlays …
  uv run tools/vibe_edit.py mux --video edit/picture.mp4 --music audio/bed.mp3 --out edit/scored.mp4 [--vo audio/vo.mp3]
  uv run tools/vibe_edit.py burn-captions --video edit/scored.mp4 --subs edit/master.srt --out edit/final.mp4
  uv run tools/vibe_edit.py self-eval --video edit/final.mp4 --project projects/<name>
  uv run tools/vibe_edit.py render-edl --edl artifacts/edl.json --project projects/<name>

Keep toolkit voice/music defaults (`voiceover.py` / ACE-Step) unless the user asks
for ElevenLabs Music. Always finish publishes with qc.py --fix.
"""
from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

DEFAULT_W, DEFAULT_H, DEFAULT_FPS = 1920, 1080, 30


def _run(cmd: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, check=check, text=True, capture_output=True)


def _ffprobe_duration(path: Path) -> float:
    out = _run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "csv=p=0",
            str(path),
        ]
    ).stdout.strip()
    return float(out)


def _which_ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if not exe:
        raise SystemExit("ffmpeg not on PATH")
    return exe


def cmd_extract(args: argparse.Namespace) -> int:
    from lib.production.footage_grade import build_extract_vf

    _which_ffmpeg()
    src, out = Path(args.src), Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    w, h, fps = args.width, args.height, args.fps
    grade = getattr(args, "grade", "auto")
    hdr = getattr(args, "hdr", "auto")
    keep_audio = bool(getattr(args, "keep_audio", False))
    vf, warn = build_extract_vf(
        width=w,
        height=h,
        fps=fps,
        pad_color=args.pad_color,
        video=src,
        start=float(args.start),
        duration=float(args.dur),
        grade=grade,
        hdr=hdr,
    )
    for wmsg in warn:
        print(f"warning: {wmsg}", file=sys.stderr)

    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-ss",
        str(args.start),
        "-t",
        str(args.dur),
        "-i",
        str(src),
        "-vf",
        vf,
        "-r",
        str(fps),
        "-pix_fmt",
        "yuv420p",
        "-c:v",
        "libx264",
        "-crf",
        "18",
    ]
    if keep_audio:
        # 30 ms edge fades kill pops at concat (video-use Hard Rule 3)
        fade_d = 0.03
        dur = float(args.dur)
        out_st = max(0.0, dur - fade_d)
        cmd += [
            "-af",
            f"afade=t=in:st=0:d={fade_d},afade=t=out:st={out_st:.3f}:d={fade_d}",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
        ]
    else:
        cmd.append("-an")
    cmd.append(str(out))
    _run(cmd)
    print(f"wrote {out} ({_ffprobe_duration(out):.2f}s) grade={grade} hdr={hdr}")
    return 0


def cmd_quad(args: argparse.Namespace) -> int:
    _which_ffmpeg()
    # cells: four "path,start" or use --sources map with id,start
    cells: list[tuple[Path, float]] = []
    if args.cells and len(args.cells) == 4:
        source_map = {}
        if args.sources:
            for item in args.sources:
                if "=" not in item:
                    raise SystemExit(f"bad --sources entry {item!r}; want id=path")
                sid, path = item.split("=", 1)
                source_map[sid] = Path(path)
        for cell in args.cells:
            if "," not in cell:
                raise SystemExit(f"bad --cells entry {cell!r}; want path,start or id,start")
            left, start_s = cell.rsplit(",", 1)
            start = float(start_s)
            path = source_map.get(left, Path(left))
            cells.append((path, start))
    else:
        raise SystemExit("quad needs exactly four --cells path,start (or id,start with --sources)")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    d = args.dur
    cw, ch = args.width // 2, args.height // 2
    gap = max(2, args.gap)
    inputs: list[str] = []
    for path, start in cells:
        inputs += ["-ss", str(start), "-t", str(d), "-i", str(path)]
    fc = (
        f"[0:v]scale={cw}:{ch},fps={args.fps},setsar=1,setpts=PTS-STARTPTS[a];"
        f"[1:v]scale={cw}:{ch},fps={args.fps},setsar=1,setpts=PTS-STARTPTS[b];"
        f"[2:v]scale={cw}:{ch},fps={args.fps},setsar=1,setpts=PTS-STARTPTS[c];"
        f"[3:v]scale={cw}:{ch},fps={args.fps},setsar=1,setpts=PTS-STARTPTS[d];"
        f"[a][b][c][d]xstack=inputs=4:layout=0_0|w0_0|0_h0|w0_h0[g];"
        f"[g]drawbox=x={cw - gap // 2}:y=0:w={gap}:h={args.height}:color=white:t=fill,"
        f"drawbox=x=0:y={ch - gap // 2}:w={args.width}:h={gap}:color=white:t=fill[out]"
    )
    cmd = [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        *inputs,
        "-filter_complex",
        fc,
        "-map",
        "[out]",
        "-t",
        str(d),
        "-r",
        str(args.fps),
        "-pix_fmt",
        "yuv420p",
        "-c:v",
        "libx264",
        "-crf",
        "18",
        "-an",
        str(out),
    ]
    _run(cmd)
    print(f"wrote {out}")
    return 0


def cmd_concat(args: argparse.Namespace) -> int:
    _which_ffmpeg()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    segs = [Path(p).resolve() for p in args.segments]
    if len(segs) < 2:
        raise SystemExit("concat needs at least two segments")
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as fh:
        list_path = Path(fh.name)
        for seg in segs:
            # concat demuxer wants forward slashes even on Windows
            fh.write(f"file '{seg.as_posix()}'\n")
    try:
        _run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(list_path),
                "-c",
                "copy",
                str(out),
            ]
        )
    finally:
        list_path.unlink(missing_ok=True)
    print(f"wrote {out} ({_ffprobe_duration(out):.2f}s)")
    return 0


def _ease_out_cubic(t: float) -> float:
    return 1 - (1 - t) ** 3


def _ease_in_cubic(t: float) -> float:
    return t**3


def cmd_endcard(args: argparse.Namespace) -> int:
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError as exc:
        raise SystemExit("Pillow required: uv sync") from exc

    _which_ffmpeg()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    w, h, fps = args.width, args.height, args.fps
    n = int(args.dur * fps)
    ink = tuple(int(x) for x in args.ink.split(","))
    accent = tuple(int(x) for x in args.accent.split(","))
    if len(ink) != 3 or len(accent) != 3:
        raise SystemExit("--ink / --accent need R,G,B")

    font_path = args.font
    if not font_path:
        # Windows / cross-platform fallbacks
        candidates = [
            Path(r"C:\Windows\Fonts\arialbd.ttf"),
            Path(r"C:\Windows\Fonts\segoeuib.ttf"),
            Path("/System/Library/Fonts/Supplemental/Arial Bold.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ]
        font_path = next((str(p) for p in candidates if p.is_file()), None)
    if not font_path:
        raise SystemExit("pass --font path/to/Bold.ttf (no system bold font found)")
    font = ImageFont.truetype(font_path, args.font_size)

    frames_dir = Path(tempfile.mkdtemp(prefix="endcard_"))
    block = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bd = ImageDraw.Draw(block)
    cy1, cy2 = h // 2 + 70, h // 2 + 205

    def measure(text: str):
        box = bd.textbbox((0, 0), text, font=font)
        return box, box[2] - box[0], box[3] - box[1]

    b1, w1, h1 = measure(args.line1)
    b2, w2, h2 = measure(args.line2)
    bd.text(((w - w1) // 2 - b1[0], cy1 - b1[1] - h1 // 2), args.line1, font=font, fill=ink + (255,))
    x2 = (w - w2) // 2
    ry = cy2 - h2 // 2 - b2[1] + 18
    bd.rounded_rectangle([x2 - 26, ry, x2 + w2 + 26, ry + h2 + 30], radius=20, fill=accent + (255,))
    bd.text((x2 - b2[0], cy2 - b2[1] - h2 // 2), args.line2, font=font, fill=ink + (255,))

    masc = None
    if args.mascot:
        masc = Image.open(args.mascot).convert("RGBA")
        mw = args.mascot_width
        masc = masc.resize((mw, int(masc.height * mw / masc.width)), Image.NEAREST)
    masc_cx, masc_cy = w // 2, h // 2 - 150

    for i in range(n):
        t = i / fps
        if t <= 0.5:
            p = _ease_out_cubic(t / 0.5)
            dy, alpha, bob = int((1 - p) * 170), p, 0
        elif t <= 2.5:
            dy, alpha = 0, 1.0
            bob = int(-abs(math.sin((t - 0.5) * math.pi * 1.1)) * 16)
        elif t <= 3.3:
            q = _ease_in_cubic((t - 2.5) / 0.8)
            dy, alpha, bob = int(-300 * q), 1 - q, 0
        else:
            dy, alpha, bob = -300, 0.0, 0
        fr = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        if alpha > 0:
            lay = block.copy()
            lay.putalpha(lay.getchannel("A").point(lambda v, a=alpha: int(v * a)))
            fr.paste(lay, (0, dy), lay)
            if masc is not None:
                m = masc.copy()
                if alpha < 1:
                    m.putalpha(m.getchannel("A").point(lambda v, a=alpha: int(v * a)))
                fr.paste(
                    m,
                    (masc_cx - masc.width // 2, masc_cy - masc.height // 2 + dy + bob),
                    m,
                )
        fr.save(frames_dir / f"f{i:04d}.png")

    if args.bg:
        bg_args = ["-i", str(args.bg)]
        bgv = (
            f"[0:v]scale={w}:{h},fps={fps},gblur=sigma=24,"
            f"drawbox=x=0:y=0:w={w}:h={h}:color=white@0.42:t=fill[bg]"
        )
        txt_idx = 1
    else:
        bg_args = ["-f", "lavfi", "-i", f"color=c=white:s={w}x{h}:r={fps}"]
        bgv = "[0:v]null[bg]"
        txt_idx = 1

    fade_st = max(0.0, args.dur - 0.3)
    filt = f"{bgv};[bg][{txt_idx}:v]overlay=0:0,fade=t=out:st={fade_st:.2f}:d=0.3:color=white[v]"
    _run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            *bg_args,
            "-framerate",
            str(fps),
            "-i",
            str(frames_dir / "f%04d.png"),
            "-filter_complex",
            filt,
            "-map",
            "[v]",
            "-t",
            str(args.dur),
            "-r",
            str(fps),
            "-pix_fmt",
            "yuv420p",
            "-c:v",
            "libx264",
            "-crf",
            "18",
            "-an",
            str(out),
        ]
    )
    print(f"wrote {out}")
    return 0


def cmd_mux(args: argparse.Namespace) -> int:
    """Music (+ optional VO duck) onto a silent picture; loudnorm to -14 LUFS."""
    _which_ffmpeg()
    video, music, out = Path(args.video), Path(args.music), Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    dur = _ffprobe_duration(video)
    fade_out_start = max(0.0, dur - 2.0)
    vo = Path(args.vo) if args.vo else None

    if vo is None:
        fc = (
            f"[1:a]apad,atrim=0:{dur},asetpts=PTS-STARTPTS,"
            f"afade=t=in:st=0:d=0.3,afade=t=out:st={fade_out_start:.3f}:d=2.0,"
            f"loudnorm=I=-14:TP=-1.5:LRA=11[a]"
        )
        cmd = [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-i",
            str(video),
            "-i",
            str(music),
            "-filter_complex",
            fc,
            "-map",
            "0:v",
            "-map",
            "[a]",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            "-shortest",
            str(out),
        ]
    else:
        # Pad+split VO so sidechaincompress does not truncate music (vibe-editing GOTCHAS)
        delay_ms = int(args.vo_delay_ms)
        fc = (
            f"[1:a]apad,atrim=0:{dur},asetpts=PTS-STARTPTS,"
            f"afade=t=in:st=0:d=0.3,afade=t=out:st={fade_out_start:.3f}:d=2.0,volume=0.30[m];"
            f"[2:a]adelay={delay_ms}|{delay_ms},apad,atrim=0:{dur},asetpts=PTS-STARTPTS,"
            f"volume=1.4,asplit=2[v1][v2];"
            f"[m][v1]sidechaincompress=threshold=0.035:ratio=9:attack=5:release=320[mc];"
            f"[mc][v2]amix=inputs=2:duration=first:normalize=0,"
            f"loudnorm=I=-14:TP=-1.5:LRA=11[a]"
        )
        cmd = [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-i",
            str(video),
            "-i",
            str(music),
            "-i",
            str(vo),
            "-filter_complex",
            fc,
            "-map",
            "0:v",
            "-map",
            "[a]",
            "-c:v",
            "copy",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            "-shortest",
            str(out),
        ]
    _run(cmd)
    print(f"wrote {out}")
    return 0


def cmd_self_eval(args: argparse.Namespace) -> int:
    """Sample frames at cut-ish intervals + loudness; write artifacts/vibe_self_eval.json."""
    _which_ffmpeg()
    video = Path(args.video)
    project = Path(args.project) if args.project else video.parent.parent
    if not project.is_absolute():
        project = (Path.cwd() / project).resolve()
    out_dir = project / "artifacts" / "vibe_self_eval"
    out_dir.mkdir(parents=True, exist_ok=True)
    dur = _ffprobe_duration(video)
    times = [0.0]
    step = max(0.5, args.every)
    t = step
    while t < dur - 0.05:
        times.append(round(t, 3))
        t += step
    times.append(round(max(0.0, dur - 0.05), 3))
    # Deduplicate
    seen: set[float] = set()
    samples: list[dict[str, Any]] = []
    for ts in times:
        if ts in seen:
            continue
        seen.add(ts)
        jpg = out_dir / f"t{str(ts).replace('.', '_')}.jpg"
        _run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                "-ss",
                str(ts),
                "-i",
                str(video),
                "-frames:v",
                "1",
                "-q:v",
                "4",
                "-vf",
                "scale=480:-2",
                str(jpg),
            ]
        )
        samples.append({"t": ts, "path": str(jpg.relative_to(project).as_posix())})

    wave = out_dir / "waveform.png"
    _run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-y",
            "-i",
            str(video),
            "-filter_complex",
            "showwavespic=s=1280x120:colors=0x22c55e",
            "-frames:v",
            "1",
            str(wave),
        ],
        check=False,
    )

    loud = _run(
        [
            "ffmpeg",
            "-v",
            "info",
            "-i",
            str(video),
            "-af",
            "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
            "-f",
            "null",
            "-",
        ],
        check=False,
    )
    # loudnorm json is on stderr
    loud_json = None
    err = loud.stderr or ""
    if "{" in err:
        try:
            start = err.rfind("{")
            end = err.rfind("}") + 1
            loud_json = json.loads(err[start:end])
        except json.JSONDecodeError:
            loud_json = {"raw": err[-500:]}

    report = {
        "version": "1.0",
        "video": str(video.as_posix()),
        "duration_sec": round(dur, 3),
        "samples": samples,
        "waveform": str(wave.relative_to(project).as_posix()) if wave.is_file() else None,
        "loudnorm": loud_json,
        "checklist": [
            "Inspect sample frames for flashes, wrong cut windows, hidden captions",
            "Check waveform for clipping / dead air",
            "Confirm duration matches the confirmed EDL / plan",
            "Then run: uv run tools/qc.py --render <mp4> --fix",
        ],
        "source": "adapted from davidcervinka/vibe-editing WORKFLOW self-eval (MIT)",
    }
    report_path = project / "artifacts" / "vibe_self_eval.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {report_path} ({len(samples)} frames)")
    return 0


def _resolve_source(edl: dict[str, Any], key: str, project: Path) -> Path:
    sources = edl.get("sources") or {}
    raw = sources.get(key, key)
    path = Path(raw)
    if not path.is_absolute():
        path = project / path
    return path


def _ffmpeg_has_filter(name: str) -> bool:
    try:
        out = _run(["ffmpeg", "-hide_banner", "-filters"], check=False)
        text = (out.stdout or "") + (out.stderr or "")
        return name in text
    except OSError:
        return False


def _overlay_window(ov: dict[str, Any]) -> tuple[float, float]:
    """Return (start, end) seconds for an overlay entry."""
    if "start_in_output" in ov:
        start = float(ov["start_in_output"])
        if "duration" in ov:
            return start, start + float(ov["duration"])
        if "end" in ov:
            return start, float(ov["end"])
    start = float(ov.get("start") or 0)
    if "end" in ov:
        return start, float(ov["end"])
    if "duration" in ov:
        return start, start + float(ov["duration"])
    raise SystemExit(f"overlay needs start/end or start_in_output+duration: {ov!r}")


def cmd_silence_probe(args: argparse.Namespace) -> int:
    """List silence / speech-onset candidates for cut planning (TECHNIQUES cut craft)."""
    _which_ffmpeg()
    src = Path(args.src)
    if not src.is_file():
        raise SystemExit(f"missing source: {src}")
    noise = args.noise
    min_d = args.min_duration
    proc = _run(
        [
            "ffmpeg",
            "-hide_banner",
            "-i",
            str(src),
            "-af",
            f"silencedetect=noise={noise}:d={min_d}",
            "-f",
            "null",
            "-",
        ],
        check=False,
    )
    err = proc.stderr or ""
    starts: list[float] = []
    ends: list[float] = []
    for line in err.splitlines():
        if "silence_start:" in line:
            try:
                starts.append(float(line.rsplit("silence_start:", 1)[1].strip().split()[0]))
            except (ValueError, IndexError):
                pass
        if "silence_end:" in line:
            try:
                # silence_end: 12.3 | silence_duration: 0.5
                part = line.rsplit("silence_end:", 1)[1].strip().split("|")[0].strip()
                ends.append(float(part.split()[0]))
            except (ValueError, IndexError):
                pass

    rows = []
    for i, st in enumerate(starts):
        en = ends[i] if i < len(ends) else None
        # Cut just before the next onset (silence_end) leaves breathing room
        rows.append({"silence_start": round(st, 3), "silence_end": round(en, 3) if en is not None else None})

    payload = {
        "src": str(src.as_posix()),
        "noise": noise,
        "min_duration": min_d,
        "silences": rows,
        "hint": (
            "Prefer silences >=0.4s as cut targets. "
            "Snap to word boundaries when a transcript exists. "
            "Pad edges 30-200ms."
        ),
    }
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {out} ({len(rows)} silences)")
    else:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


def cmd_source_sheet(args: argparse.Namespace) -> int:
    """Tile contact sheet for a source (map internal cuts / clean windows)."""
    _which_ffmpeg()
    src, out = Path(args.src), Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    fps = args.fps
    cols, rows = args.cols, args.rows
    scale = args.scale
    vf = f"fps={fps},scale={scale}:-1,tile={cols}x{rows}"
    _run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(src),
            "-vf",
            vf,
            "-frames:v",
            "1",
            str(out),
        ]
    )
    print(f"wrote {out} (fps={fps} tile={cols}x{rows})")
    return 0


def cmd_inventory(args: argparse.Namespace) -> int:
    """ffprobe every source under raw/ (or --dir); sample frames; write artifacts/inventory.md."""
    _which_ffmpeg()
    project = Path(args.project)
    if not project.is_absolute():
        project = (Path.cwd() / project).resolve()
    src_dir = Path(args.dir) if args.dir else project / "raw"
    if not src_dir.is_absolute():
        src_dir = project / src_dir
    if not src_dir.is_dir():
        raise SystemExit(f"inventory source dir missing: {src_dir}")

    exts = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v"}
    files = sorted(p for p in src_dir.rglob("*") if p.suffix.lower() in exts and p.is_file())
    if not files:
        raise SystemExit(f"no video files under {src_dir}")

    frames_dir = project / "artifacts" / "inventory" / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []

    for path in files:
        try:
            rel = path.relative_to(project).as_posix()
        except ValueError:
            rel = path.as_posix()
        probe = _run(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=width,height,r_frame_rate,codec_name,color_transfer,pix_fmt:format=duration,size",
                "-of",
                "json",
                str(path),
            ],
            check=False,
        )
        meta: dict[str, Any] = {}
        try:
            meta = json.loads(probe.stdout or "{}")
        except json.JSONDecodeError:
            meta = {}
        stream = (meta.get("streams") or [{}])[0]
        fmt = meta.get("format") or {}
        dur = float(fmt.get("duration") or 0)
        w = int(stream.get("width") or 0)
        h = int(stream.get("height") or 0)
        fps = str(stream.get("r_frame_rate") or "")
        transfer = str(stream.get("color_transfer") or "unknown")
        codec = str(stream.get("codec_name") or "")
        size_mb = round(int(fmt.get("size") or path.stat().st_size) / (1024 * 1024), 2)

        # Sample 3 frames: 10%, 50%, 90%
        samples: list[str] = []
        for frac, tag in ((0.1, "a"), (0.5, "b"), (0.9, "c")):
            t = max(0.0, dur * frac) if dur > 0 else 0.0
            stem = path.stem.replace(" ", "_")[:40]
            jpg = frames_dir / f"{stem}_{tag}.jpg"
            _run(
                [
                    "ffmpeg",
                    "-y",
                    "-v",
                    "error",
                    "-ss",
                    f"{t:.3f}",
                    "-i",
                    str(path),
                    "-frames:v",
                    "1",
                    "-q:v",
                    "4",
                    "-vf",
                    "scale=320:-2",
                    str(jpg),
                ],
                check=False,
            )
            if jpg.is_file():
                samples.append(jpg.relative_to(project).as_posix())

        rows.append(
            {
                "path": rel,
                "duration_sec": round(dur, 3),
                "width": w,
                "height": h,
                "fps": fps,
                "codec": codec,
                "color_transfer": transfer,
                "size_mb": size_mb,
                "samples": samples,
            }
        )

    lines = [
        f"# Footage inventory",
        "",
        f"Project: `{project.name}`",
        f"Source dir: `{src_dir.as_posix()}`",
        f"Clips: {len(rows)}",
        "",
        "| Clip | Dur | Size | Res | fps | transfer | Samples |",
        "|------|-----|------|-----|-----|----------|---------|",
    ]
    for r in rows:
        samp = " ".join(f"`{s}`" for s in r["samples"][:3]) or "-"
        lines.append(
            f"| `{r['path']}` | {r['duration_sec']}s | {r['size_mb']} MB | "
            f"{r['width']}x{r['height']} | {r['fps']} | {r['color_transfer']} | {samp} |"
        )
    lines += [
        "",
        "## Next",
        "",
        "1. Open sample JPGs at decision points only (do not dump every frame).",
        "2. For talking-head: sibling `video-use` → `pack_transcripts.py` → `takes_packed.md`.",
        "3. Propose a plain-English plan; after confirm, write `artifacts/edl.json`.",
        "4. `uv run tools/vibe_edit.py render-edl --project … --scene-plan`",
        "",
    ]
    out_md = project / "artifacts" / "inventory.md"
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    out_json = project / "artifacts" / "inventory.json"
    out_json.write_text(json.dumps({"clips": rows}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {out_md} ({len(rows)} clips)")
    return 0


def cmd_composite(args: argparse.Namespace) -> int:
    """PTS-shift overlays onto a base picture (captions are a separate last pass)."""
    _which_ffmpeg()
    base, out = Path(args.video), Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    overlays_raw: list[dict[str, Any]] = []
    if args.overlay_json:
        overlays_raw = json.loads(Path(args.overlay_json).read_text(encoding="utf-8"))
    elif args.overlays:
        for item in args.overlays:
            # file,start,end
            parts = item.split(",")
            if len(parts) != 3:
                raise SystemExit(f"bad --overlays entry {item!r}; want file,start,end")
            overlays_raw.append(
                {"file": parts[0], "start": float(parts[1]), "end": float(parts[2])}
            )
    if not overlays_raw:
        shutil.copy2(base, out)
        print(f"wrote {out} (no overlays)")
        return 0

    project = Path(args.project) if args.project else base.parent.parent
    if not project.is_absolute():
        project = (Path.cwd() / project).resolve()

    inputs: list[str] = ["-i", str(base)]
    filter_parts: list[str] = []
    for idx, ov in enumerate(overlays_raw, start=1):
        path = Path(str(ov.get("file") or ""))
        if not path.is_absolute():
            path = project / path
        if not path.is_file():
            raise SystemExit(f"overlay missing: {path}")
        inputs += ["-i", str(path)]
        start, end = _overlay_window(ov)
        filter_parts.append(f"[{idx}:v]setpts=PTS-STARTPTS+{start}/TB[a{idx}]")

    current = "[0:v]"
    for idx, ov in enumerate(overlays_raw, start=1):
        start, end = _overlay_window(ov)
        next_label = f"[v{idx}]"
        filter_parts.append(
            f"{current}[a{idx}]overlay=enable='between(t,{start:.3f},{end:.3f})'{next_label}"
        )
        current = next_label
    filter_parts.append(f"{current}null[outv]")

    has_audio = True
    probe = _run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "a",
            "-show_entries",
            "stream=index",
            "-of",
            "csv=p=0",
            str(base),
        ],
        check=False,
    )
    if not (probe.stdout or "").strip():
        has_audio = False

    cmd = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        *inputs,
        "-filter_complex",
        ";".join(filter_parts),
        "-map",
        "[outv]",
        "-c:v",
        "libx264",
        "-crf",
        "18",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
    ]
    if has_audio:
        cmd += ["-map", "0:a", "-c:a", "copy"]
    else:
        cmd.append("-an")
    cmd.append(str(out))
    _run(cmd)
    print(f"wrote {out} ({len(overlays_raw)} overlays)")
    return 0


def _parse_srt(path: Path) -> list[tuple[float, float, str]]:
    """Minimal SRT → [(start, end, text), ...]."""
    import re

    text = path.read_text(encoding="utf-8", errors="ignore")
    blocks = re.split(r"\n\s*\n", text.strip())
    cues: list[tuple[float, float, str]] = []

    def _ts(s: str) -> float:
        s = s.strip().replace(",", ".")
        parts = s.split(":")
        if len(parts) != 3:
            return 0.0
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])

    for block in blocks:
        lines = [ln for ln in block.splitlines() if ln.strip()]
        if len(lines) < 2:
            continue
        # skip index line if present
        if "-->" not in lines[0] and len(lines) >= 3:
            lines = lines[1:]
        if "-->" not in lines[0]:
            continue
        left, right = lines[0].split("-->")
        body = " ".join(lines[1:]).strip()
        if body:
            cues.append((_ts(left), _ts(right), body))
    return cues


def _burn_captions_pil(
    video: Path,
    out: Path,
    cues: list[tuple[float, float, str]],
    *,
    width: int,
    height: int,
    font_path: str | None,
) -> None:
    from PIL import Image, ImageDraw, ImageFont

    font_candidates = [
        font_path,
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    font_file = next((p for p in font_candidates if p and Path(p).is_file()), None)
    if not font_file:
        raise SystemExit("burn-captions PIL path needs --font (no bold system font found)")
    font = ImageFont.truetype(font_file, max(28, height // 22))
    tmp = Path(tempfile.mkdtemp(prefix="caps_"))
    inputs: list[str] = ["-i", str(video)]
    chain: list[str] = []
    prev = "[0:v]"
    for i, (start, end, text) in enumerate(cues):
        img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        bb = draw.textbbox((0, 0), text.upper(), font=font, stroke_width=6)
        tw, th = bb[2] - bb[0], bb[3] - bb[1]
        x = (width - tw) // 2 - bb[0]
        y = height - max(64, height // 12) - th - bb[1]
        draw.text(
            (x, y),
            text.upper(),
            font=font,
            fill=(23, 24, 31, 255),
            stroke_width=6,
            stroke_fill=(255, 255, 255, 255),
        )
        png = tmp / f"c{i:04d}.png"
        img.save(png)
        inputs += ["-i", str(png)]
        out_lab = f"[v{i}]" if i < len(cues) - 1 else "[vout]"
        chain.append(
            f"{prev}[{i + 1}:v]overlay=0:0:enable='between(t,{start:.3f},{end:.3f})'{out_lab}"
        )
        prev = out_lab
    _run(
        [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            *inputs,
            "-filter_complex",
            ";".join(chain),
            "-map",
            "[vout]",
            "-map",
            "0:a?",
            "-c:v",
            "libx264",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "copy",
            "-shortest",
            str(out),
        ]
    )


def cmd_burn_captions(args: argparse.Namespace) -> int:
    """Burn captions LAST (after overlays). Prefer libass; else PIL PNG overlays."""
    _which_ffmpeg()
    video, subs, out = Path(args.video), Path(args.subs), Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if not video.is_file():
        raise SystemExit(f"missing video: {video}")
    if not subs.is_file():
        raise SystemExit(f"missing captions: {subs}")

    use_libass = _ffmpeg_has_filter("subtitles") and not args.force_pil
    if use_libass and subs.suffix.lower() in (".srt", ".ass", ".vtt"):
        subs_esc = str(subs.resolve()).replace("\\", "/").replace(":", r"\:").replace("'", r"\'")
        style = (
            args.force_style
            or "FontName=Arial,FontSize=22,PrimaryColour=&H00181617&,OutlineColour=&H00FFFFFF&,"
            "BorderStyle=1,Outline=3,Shadow=0,Alignment=2,MarginV=48"
        )
        # Avoid commas in force_style breaking filtergraph: write ASS sidecar when needed
        vf = f"subtitles='{subs_esc}'"
        if args.force_style:
            # User-provided style may contain commas — write a tiny ASS wrap instead if risky
            if "," in style:
                print(
                    "warning: force_style has commas; using bare subtitles= "
                    "(prefer a .ass file)",
                    file=sys.stderr,
                )
            else:
                vf = f"subtitles='{subs_esc}':force_style='{style}'"
        cmd = [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            str(video),
            "-vf",
            vf,
            "-c:a",
            "copy",
            "-c:v",
            "libx264",
            "-crf",
            "18",
            "-pix_fmt",
            "yuv420p",
            str(out),
        ]
        try:
            _run(cmd)
            print(f"wrote {out} (libass subtitles)")
            return 0
        except subprocess.CalledProcessError as exc:
            print(
                f"warning: libass burn failed ({exc.stderr[-200:] if exc.stderr else exc}); "
                "falling back to PIL",
                file=sys.stderr,
            )

    # PIL fallback (dark text + white outline)
    if subs.suffix.lower() == ".srt":
        cues = _parse_srt(subs)
    elif subs.suffix.lower() == ".json":
        data = json.loads(subs.read_text(encoding="utf-8"))
        words = data if isinstance(data, list) else data.get("words") or data.get("captions") or []
        cues = []
        chunk = max(1, int(args.chunk_words))
        buf: list[dict[str, Any]] = []
        for w in words:
            if not isinstance(w, dict):
                continue
            text = str(w.get("text") or w.get("word") or "").strip()
            if not text:
                continue
            buf.append(w)
            if len(buf) >= chunk or text[-1:] in ".?!":
                start = float(buf[0].get("start") or buf[0].get("start_sec") or 0)
                end = float(buf[-1].get("end") or buf[-1].get("end_sec") or start + 1)
                cues.append((start, end, " ".join(str(x.get("text") or x.get("word") or "") for x in buf)))
                buf = []
        if buf:
            start = float(buf[0].get("start") or 0)
            end = float(buf[-1].get("end") or start + 1)
            cues.append((start, end, " ".join(str(x.get("text") or x.get("word") or "") for x in buf)))
    else:
        raise SystemExit("PIL captions need .srt or word-level .json")

    if not cues:
        shutil.copy2(video, out)
        print(f"wrote {out} (no caption cues)")
        return 0

    w = int(args.width or DEFAULT_W)
    h = int(args.height or DEFAULT_H)
    _burn_captions_pil(video, out, cues, width=w, height=h, font_path=args.font)
    print(f"wrote {out} (PIL captions, {len(cues)} cues)")
    return 0


def cmd_render_edl(args: argparse.Namespace) -> int:
    """Render a confirmed EDL into edit/ then optional mux."""
    project = Path(args.project)
    if not project.is_absolute():
        project = (Path.cwd() / project).resolve()
    edl_path = Path(args.edl)
    if not edl_path.is_absolute():
        edl_path = project / edl_path
    edl = json.loads(edl_path.read_text(encoding="utf-8"))
    out_cfg = edl.get("output") or {}
    w = int(out_cfg.get("width") or DEFAULT_W)
    h = int(out_cfg.get("height") or DEFAULT_H)
    fps = int(out_cfg.get("fps") or DEFAULT_FPS)
    edit = project / "edit"
    edit.mkdir(parents=True, exist_ok=True)
    segments: list[Path] = []

    for i, beat in enumerate(edl.get("timeline") or []):
        if not isinstance(beat, dict):
            continue
        btype = beat.get("type")
        name = str(beat.get("beat") or f"b{i:02d}")
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in name)
        out_seg = edit / f"{i:02d}_{safe}.mp4"
        if btype == "clip":
            src = _resolve_source(edl, str(beat.get("source")), project)
            start = float(beat.get("start") or 0)
            end = float(beat.get("end") if beat.get("end") is not None else start + float(beat.get("duration") or 1))
            beat_grade = str(beat.get("grade") or edl.get("grade") or args.grade)
            ns = argparse.Namespace(
                src=str(src),
                start=start,
                dur=max(0.04, end - start),
                out=str(out_seg),
                width=w,
                height=h,
                fps=fps,
                pad_color="white",
                grade=beat_grade,
                hdr=args.hdr,
                keep_audio=bool(args.keep_audio),
            )
            cmd_extract(ns)
            segments.append(out_seg)
        elif btype == "quad":
            cells_raw = beat.get("cells") or []
            if len(cells_raw) != 4:
                raise SystemExit(f"quad beat {name} needs 4 cells")
            cell_args = []
            sources_args = []
            for cell in cells_raw:
                sid, start = cell[0], float(cell[1])
                path = _resolve_source(edl, str(sid), project)
                sources_args.append(f"{sid}={path}")
                cell_args.append(f"{sid},{start}")
            ns = argparse.Namespace(
                dur=float(beat.get("duration") or 3),
                out=str(out_seg),
                cells=cell_args,
                sources=sources_args,
                width=w,
                height=h,
                fps=fps,
                gap=8,
            )
            cmd_quad(ns)
            segments.append(out_seg)
        elif btype == "endcard":
            bg = None
            if beat.get("background") == "blurred_last" and segments:
                bg = str(segments[-1])
            elif beat.get("background") and Path(str(beat["background"])).suffix:
                bg = str(_resolve_source(edl, str(beat["background"]), project))
            mascot = beat.get("mascot")
            if mascot:
                mascot = str(_resolve_source(edl, str(mascot), project))
            ns = argparse.Namespace(
                out=str(out_seg),
                line1=str(beat.get("line1") or "Built with"),
                line2=str(beat.get("line2") or "agent-video-toolkit"),
                bg=bg,
                mascot=mascot,
                font=args.font,
                dur=float(beat.get("duration") or 3.5),
                fps=fps,
                width=w,
                height=h,
                ink="23,24,31",
                accent="245,200,75",
                font_size=120,
                mascot_width=230,
            )
            cmd_endcard(ns)
            segments.append(out_seg)
        else:
            print(f"skip unsupported beat type {btype!r}", file=sys.stderr)

    if not segments:
        raise SystemExit("EDL produced no segments")
    picture = edit / "picture.mp4"
    if len(segments) == 1:
        shutil.copy2(segments[0], picture)
    else:
        cmd_concat(argparse.Namespace(out=str(picture), segments=[str(p) for p in segments]))

    # Overlays (PTS-shifted) before audio / captions
    pictured = picture
    overlays = edl.get("overlays") or []
    if overlays and not args.no_overlays:
        pictured = edit / "picture_ov.mp4"
        ov_path = edit / "_overlays.json"
        ov_path.write_text(json.dumps(overlays, indent=2), encoding="utf-8")
        cmd_composite(
            argparse.Namespace(
                video=str(picture),
                out=str(pictured),
                overlay_json=str(ov_path),
                overlays=None,
                project=str(project),
            )
        )

    audio = edl.get("audio") or {}
    music = audio.get("music")
    scored = edit / "scored.mp4"
    if music:
        music_path = _resolve_source(edl, str(music), project)
        vo = audio.get("voiceover")
        vo_path = str(_resolve_source(edl, str(vo), project)) if vo else None
        cmd_mux(
            argparse.Namespace(
                video=str(pictured),
                music=str(music_path),
                out=str(scored),
                vo=vo_path,
                vo_delay_ms=800,
            )
        )
    else:
        shutil.copy2(pictured, scored)
        print(f"wrote {scored} (no music in EDL — add audio.music or mux later)")

    # Captions LAST
    final = edit / "final.mp4"
    cap = edl.get("captions") or {}
    subs_key = edl.get("subtitles") or cap.get("file") or cap.get("from")
    if subs_key and not args.no_captions:
        subs_path = _resolve_source(edl, str(subs_key), project)
        if not subs_path.is_file():
            # captions.from may be a logical name; also try edit/
            alt = project / "edit" / str(subs_key)
            if alt.is_file():
                subs_path = alt
        if subs_path.is_file():
            cmd_burn_captions(
                argparse.Namespace(
                    video=str(scored),
                    subs=str(subs_path),
                    out=str(final),
                    font=args.font,
                    force_pil=False,
                    force_style=None,
                    chunk_words=int(cap.get("chunk_words") or 3),
                    width=w,
                    height=h,
                )
            )
        else:
            print(f"warning: captions path not found ({subs_key}); skipping burn", file=sys.stderr)
            shutil.copy2(scored, final)
    else:
        shutil.copy2(scored, final)

    # Optional self-eval
    if not args.no_self_eval:
        cmd_self_eval(argparse.Namespace(video=str(final), project=str(project), every=1.0))

    # Bridge stub scene_plan for gated projects
    if args.scene_plan:
        from lib.production.scene_plan_io import write_scene_plan

        t = 0.0
        scenes = []
        for beat in edl.get("timeline") or []:
            if not isinstance(beat, dict):
                continue
            dur = float(beat.get("duration") or 0)
            if beat.get("type") == "clip" and beat.get("start") is not None and beat.get("end") is not None:
                dur = float(beat["end"]) - float(beat["start"])
            scenes.append(
                {
                    "id": str(beat.get("beat") or f"b{len(scenes)+1}"),
                    "type": "footage_beat",
                    "shot_intent": beat.get("reason") or beat.get("beat") or "footage",
                    "visual_mode": "live_action",
                    "engine": "ffmpeg",
                    "start_sec": round(t, 3),
                    "end_sec": round(t + dur, 3),
                    "duration_sec": round(dur, 3),
                    "exclude_from_vo_sync": True,
                }
            )
            t += dur
        write_scene_plan(
            project,
            {
                "version": "1.0",
                "delivery_promise": "motion_led",
                "render_runtime": "ffmpeg",
                "require_visual_mode": True,
                "source": "vibe_edit_edl",
                "scenes": scenes,
                "notes": "From artifacts/edl.json via vibe_edit render-edl",
            },
        )
        # Mark music-only when EDL has no voiceover so qc/complete does not demand VO
        pj_path = project / "project.json"
        if pj_path.is_file():
            pj = json.loads(pj_path.read_text(encoding="utf-8"))
            changed = False
            if not pj.get("brand"):
                pj["brand"] = "video-toolkit"
                changed = True
            if not (edl.get("audio") or {}).get("voiceover"):
                audio = pj.setdefault("audio", {})
                vo = audio.setdefault("voiceover", {})
                if str(vo.get("status") or "").lower() in ("", "deferred"):
                    vo["status"] = "none"
                    changed = True
                    print("project.json audio.voiceover.status=none (music-led / no EDL VO)")
            if changed:
                pj_path.write_text(
                    json.dumps(pj, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8",
                )
    print(f"final → {final}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    e = sub.add_parser("extract", help="Extract + normalize a beat to uniform WxH@fps")
    e.add_argument("--src", required=True)
    e.add_argument("--start", type=float, required=True)
    e.add_argument("--dur", type=float, required=True)
    e.add_argument("--out", required=True)
    e.add_argument("--width", type=int, default=DEFAULT_W)
    e.add_argument("--height", type=int, default=DEFAULT_H)
    e.add_argument("--fps", type=int, default=DEFAULT_FPS)
    e.add_argument("--pad-color", default="white")
    e.add_argument(
        "--grade",
        default="auto",
        help="auto | none | subtle | neutral_punch | warm_cinematic | custom vf",
    )
    e.add_argument(
        "--hdr",
        default="auto",
        choices=("auto", "force", "off"),
        help="HDR→SDR tonemap when color_transfer is PQ/HLG",
    )
    e.add_argument(
        "--keep-audio",
        action="store_true",
        help="Keep source audio with 30ms edge afades (default: strip audio)",
    )
    e.set_defaults(func=cmd_extract)

    q = sub.add_parser("quad", help="2x2 xstack split-screen")
    q.add_argument("--dur", type=float, required=True)
    q.add_argument("--out", required=True)
    q.add_argument("--cells", nargs=4, required=True, help="four path,start or id,start")
    q.add_argument("--sources", nargs="*", help="id=path map when cells use ids")
    q.add_argument("--width", type=int, default=DEFAULT_W)
    q.add_argument("--height", type=int, default=DEFAULT_H)
    q.add_argument("--fps", type=int, default=DEFAULT_FPS)
    q.add_argument("--gap", type=int, default=8)
    q.set_defaults(func=cmd_quad)

    c = sub.add_parser("concat", help="Lossless concat of normalized segments")
    c.add_argument("--out", required=True)
    c.add_argument("segments", nargs="+")
    c.set_defaults(func=cmd_concat)

    ec = sub.add_parser("endcard", help="PIL animated end card over blurred bg")
    ec.add_argument("--out", required=True)
    ec.add_argument("--line1", default="Built with")
    ec.add_argument("--line2", default="agent-video-toolkit")
    ec.add_argument("--bg")
    ec.add_argument("--mascot")
    ec.add_argument("--font")
    ec.add_argument("--dur", type=float, default=3.5)
    ec.add_argument("--fps", type=int, default=DEFAULT_FPS)
    ec.add_argument("--width", type=int, default=DEFAULT_W)
    ec.add_argument("--height", type=int, default=DEFAULT_H)
    ec.add_argument("--ink", default="23,24,31")
    ec.add_argument("--accent", default="245,200,75")
    ec.add_argument("--font-size", type=int, default=120)
    ec.add_argument("--mascot-width", type=int, default=230)
    ec.set_defaults(func=cmd_endcard)

    m = sub.add_parser("mux", help="Music (+ optional VO duck) + loudnorm")
    m.add_argument("--video", required=True)
    m.add_argument("--music", required=True)
    m.add_argument("--out", required=True)
    m.add_argument("--vo")
    m.add_argument("--vo-delay-ms", type=int, default=800)
    m.set_defaults(func=cmd_mux)

    s = sub.add_parser("self-eval", help="Sample frames + waveform + loudnorm report")
    s.add_argument("--video", required=True)
    s.add_argument("--project", help="project root for artifacts/")
    s.add_argument("--every", type=float, default=1.0, help="seconds between samples")
    s.set_defaults(func=cmd_self_eval)

    inv = sub.add_parser("inventory", help="ffprobe raw/ + sample frames → artifacts/inventory.md")
    inv.add_argument("--project", required=True)
    inv.add_argument("--dir", help="source folder (default: <project>/raw)")
    inv.set_defaults(func=cmd_inventory)

    sp = sub.add_parser("silence-probe", help="List silence windows for cut candidates")
    sp.add_argument("--src", required=True)
    sp.add_argument("--noise", default="-30dB", help="silencedetect noise threshold")
    sp.add_argument("--min-duration", type=float, default=0.4, dest="min_duration")
    sp.add_argument("--out", help="write JSON (default: print)")
    sp.set_defaults(func=cmd_silence_probe)

    ss = sub.add_parser("source-sheet", help="Tile contact sheet of a source clip")
    ss.add_argument("--src", required=True)
    ss.add_argument("--out", required=True)
    ss.add_argument("--fps", type=float, default=2.0, help="sample rate into the tile")
    ss.add_argument("--cols", type=int, default=8)
    ss.add_argument("--rows", type=int, default=7)
    ss.add_argument("--scale", type=int, default=240, help="cell width")
    ss.set_defaults(func=cmd_source_sheet)

    r = sub.add_parser("render-edl", help="Render artifacts/edl.json → edit/final.mp4")
    r.add_argument("--project", required=True)
    r.add_argument("--edl", default="artifacts/edl.json")
    r.add_argument("--font")
    r.add_argument("--no-self-eval", action="store_true")
    r.add_argument("--scene-plan", action="store_true", help="also write scene_plan stub for gates")
    r.add_argument(
        "--grade",
        default="auto",
        help="default grade for clip beats (overridden by edl.grade / beat.grade)",
    )
    r.add_argument("--hdr", default="auto", choices=("auto", "force", "off"))
    r.add_argument("--keep-audio", action="store_true")
    r.add_argument("--no-overlays", action="store_true")
    r.add_argument("--no-captions", action="store_true")
    r.set_defaults(func=cmd_render_edl)

    co = sub.add_parser("composite", help="PTS-shift overlays onto a base video")
    co.add_argument("--video", required=True)
    co.add_argument("--out", required=True)
    co.add_argument("--project", help="resolve relative overlay paths")
    co.add_argument("--overlay-json", help="JSON array of {file,start,end} or start_in_output+duration")
    co.add_argument("--overlays", nargs="*", help="file,start,end entries")
    co.set_defaults(func=cmd_composite)

    bc = sub.add_parser("burn-captions", help="Burn captions LAST (libass or PIL)")
    bc.add_argument("--video", required=True)
    bc.add_argument("--subs", required=True, help=".srt / .ass / word-level .json")
    bc.add_argument("--out", required=True)
    bc.add_argument("--font")
    bc.add_argument("--force-pil", action="store_true")
    bc.add_argument("--force-style")
    bc.add_argument("--chunk-words", type=int, default=3)
    bc.add_argument("--width", type=int, default=DEFAULT_W)
    bc.add_argument("--height", type=int, default=DEFAULT_H)
    bc.set_defaults(func=cmd_burn_captions)

    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        return int(args.func(args))
    except subprocess.CalledProcessError as exc:
        print(exc.stderr or exc.stdout or str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
