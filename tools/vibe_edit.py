#!/usr/bin/env python3
"""Footage-first edit helpers adapted from davidcervinka/vibe-editing (MIT).

Cross-platform (Windows/macOS/Linux) FFmpeg wrappers + EDL render + self-eval.

  uv run tools/vibe_edit.py extract --src raw/a.mp4 --start 2.5 --dur 3 --out edit/b1.mp4
  uv run tools/vibe_edit.py quad --dur 3 --out edit/quad.mp4 --cells A,2.5 B,2.5 C,4 D,8.5 --sources A=raw/a.mp4 ...
  uv run tools/vibe_edit.py concat --out edit/picture.mp4 edit/b1.mp4 edit/b2.mp4
  uv run tools/vibe_edit.py endcard --out edit/end.mp4 --line1 "Built with" --line2 "Toolkit" [--bg edit/quad.mp4] [--mascot assets/mark.png]
  uv run tools/vibe_edit.py mux --video edit/picture.mp4 --music audio/bed.mp3 --out edit/scored.mp4 [--vo audio/vo.mp3]
  uv run tools/vibe_edit.py self-eval --video edit/scored.mp4 --project projects/<name>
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
    _which_ffmpeg()
    src, out = Path(args.src), Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    w, h, fps = args.width, args.height, args.fps
    pad_color = args.pad_color
    norm = (
        f"scale={w}:{h}:force_original_aspect_ratio=decrease,"
        f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2:color={pad_color},"
        f"fps={fps},setsar=1,setpts=PTS-STARTPTS"
    )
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
        norm,
        "-an",
        "-r",
        str(fps),
        "-pix_fmt",
        "yuv420p",
        "-c:v",
        "libx264",
        "-crf",
        "18",
        str(out),
    ]
    _run(cmd)
    print(f"wrote {out} ({_ffprobe_duration(out):.2f}s)")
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
            ns = argparse.Namespace(
                src=str(src),
                start=start,
                dur=max(0.04, end - start),
                out=str(out_seg),
                width=w,
                height=h,
                fps=fps,
                pad_color="white",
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

    audio = edl.get("audio") or {}
    music = audio.get("music")
    final = edit / "final.mp4"
    if music:
        music_path = _resolve_source(edl, str(music), project)
        vo = audio.get("voiceover")
        vo_path = str(_resolve_source(edl, str(vo), project)) if vo else None
        cmd_mux(
            argparse.Namespace(
                video=str(picture),
                music=str(music_path),
                out=str(final),
                vo=vo_path,
                vo_delay_ms=800,
            )
        )
    else:
        shutil.copy2(picture, final)
        print(f"wrote {final} (no music in EDL — add audio.music or mux later)")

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

    r = sub.add_parser("render-edl", help="Render artifacts/edl.json → edit/final.mp4")
    r.add_argument("--project", required=True)
    r.add_argument("--edl", default="artifacts/edl.json")
    r.add_argument("--font")
    r.add_argument("--no-self-eval", action="store_true")
    r.add_argument("--scene-plan", action="store_true", help="also write scene_plan stub for gates")
    r.set_defaults(func=cmd_render_edl)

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
