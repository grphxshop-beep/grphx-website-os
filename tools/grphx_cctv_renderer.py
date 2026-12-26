#!/usr/bin/env python3
"""
GRPHX™ — CCTV // SURVEILLANCE ARCHIVE Post-Production Engine (v2 — Pillow HUD + FFmpeg 9.1 Native)
Turns any raw iPhone clip into an international-grade, leaked security-camera IG Reel (1080x1920).

Zero libfreetype/drawtext dependency — renders razor-sharp Pillow HUD frames (live ticking clock,
blinking circular REC LED, horizontal CRT scanlines, corner brackets) and composites natively via FFmpeg.

Usage:
  python3 tools/grphx_cctv_renderer.py /path/to/raw_clip.mov
  python3 tools/grphx_cctv_renderer.py /path/to/raw_clip.mov --cam "CAM-04 // BASEMENT_B2" --arg-clue
"""

import argparse
import math
import os
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

WORKSPACE = Path("/Users/abhiknandy/Documents/GRPHX-Website")
DEFAULT_OUT_DIR = WORKSPACE / "exports" / "CCTV_Archive"
FONT_MONO = "/System/Library/Fonts/Supplemental/Courier New Bold.ttf"
FONT_FALLBACK = "/System/Library/Fonts/Menlo.ttc"


def load_font(size: int) -> ImageFont.FreeTypeFont:
    for path in (FONT_MONO, FONT_FALLBACK):
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def draw_tracked_text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int],
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int, int],
    tracking: int = 2,
    shadow: bool = True,
    center_x: int | None = None,
):
    """Draw wide-tracked monospace text with subtle dark shadow for readability."""
    widths = [draw.textbbox((0, 0), ch, font=font)[2] for ch in text]
    total_w = sum(widths) + tracking * max(0, len(text) - 1)
    x = (center_x - total_w // 2) if center_x is not None else xy[0]
    y = xy[1]
    for ch, w in zip(text, widths):
        if shadow:
            draw.text((x + 2, y + 2), ch, font=font, fill=(0, 0, 0, 215))
        draw.text((x, y), ch, font=font, fill=fill)
        x += w + tracking


def probe_video(input_path: Path) -> dict:
    cmd = [
        "ffprobe",
        "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height,duration",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1",
        str(input_path),
    ]
    out = subprocess.check_output(cmd, text=True)
    info = {}
    for line in out.strip().splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            info[k.strip()] = v.strip()
    dur = float(info.get("duration") or 10.0)
    has_audio_cmd = [
        "ffprobe", "-v", "error", "-select_streams", "a:0",
        "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(input_path),
    ]
    has_audio = bool(subprocess.check_output(has_audio_cmd, text=True).strip())
    return {"duration": dur, "has_audio": has_audio}


def make_base_scanlines(width: int = 1080, height: int = 1920) -> Image.Image:
    """Base transparent RGBA layer with horizontal CRT scanlines + security corner brackets."""
    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Subtle CRT horizontal scanlines every 4px
    for y in range(0, height, 4):
        draw.line([(0, y), (width, y)], fill=(0, 0, 0, 38), width=1)

    # Crisp corner brackets inside Instagram 9:16 safe area
    pad_x, pad_top, pad_bot = 52, 150, 238
    arm = 46
    col = (222, 238, 228, 175)
    w = 3

    # Top-left
    draw.line([(pad_x, pad_top), (pad_x + arm, pad_top)], fill=col, width=w)
    draw.line([(pad_x, pad_top), (pad_x, pad_top + arm)], fill=col, width=w)
    # Top-right
    draw.line([(width - pad_x - arm, pad_top), (width - pad_x, pad_top)], fill=col, width=w)
    draw.line([(width - pad_x, pad_top), (width - pad_x, pad_top + arm)], fill=col, width=w)
    # Bottom-left
    draw.line([(pad_x, height - pad_bot), (pad_x + arm, height - pad_bot)], fill=col, width=w)
    draw.line([(pad_x, height - pad_bot - arm), (pad_x, height - pad_bot)], fill=col, width=w)
    # Bottom-right
    draw.line([(width - pad_x - arm, height - pad_bot), (width - pad_x, height - pad_bot)], fill=col, width=w)
    draw.line([(width - pad_x, height - pad_bot - arm), (width - pad_x, height - pad_bot)], fill=col, width=w)

    # Subtle center reticle crosshair
    cx, cy = width // 2, height // 2
    cc = (222, 238, 228, 72)
    draw.line([(cx - 18, cy), (cx - 6, cy)], fill=cc, width=2)
    draw.line([(cx + 6, cy), (cx + 18, cy)], fill=cc, width=2)
    draw.line([(cx, cy - 18), (cx, cy - 6)], fill=cc, width=2)
    draw.line([(cx, cy + 6), (cx, cy + 18)], fill=cc, width=2)

    return img


def generate_hud_sequence(
    out_dir: Path,
    duration: float,
    cam_label: str,
    date_label: str,
    base_sec: int,
    cctv_fps: int,
) -> Path:
    """Generate 2fps HUD PNG sequence (live ticking clock every 1s + smooth blinking REC dot)."""
    hud_fps = 2
    total_frames = max(2, int(math.ceil(duration * hud_fps)) + 2)
    base = make_base_scanlines()
    f_cam = load_font(27)
    f_time = load_font(25)
    f_foot = load_font(21)
    f_meta = load_font(19)

    for idx in range(total_frames):
        elapsed_sec = idx // hud_fps
        t_sec = base_sec + elapsed_sec
        hh = (t_sec // 3600) % 24
        mm = (t_sec // 60) % 60
        ss = t_sec % 60
        clock_str = f"{date_label}  {hh:02d}:{mm:02d}:{ss:02d} IST"

        frame = base.copy()
        draw = ImageDraw.Draw(frame)

        # Top-left: Camera label + ticking timestamp
        draw_tracked_text(draw, (82, 182), cam_label, f_cam, (226, 240, 232, 238), tracking=2)
        draw_tracked_text(draw, (82, 220), clock_str, f_time, (215, 232, 222, 226), tracking=1)

        # Top-right: Blinking circular red REC LED + label
        if idx % 2 == 0:
            # Soft glow halo + solid LED dot
            draw.ellipse([(882, 184), (906, 208)], fill=(220, 35, 35, 95))
            draw.ellipse([(886, 188), (902, 204)], fill=(235, 42, 42, 245))
        draw_tracked_text(draw, (918, 182), "REC", f_cam, (226, 240, 232, 238), tracking=3)

        # Bottom-left: Subtle archive line
        draw_tracked_text(draw, (82, 1624), "GRPHX ARCHIVE // 01.01.2027", f_foot, (220, 235, 226, 178), tracking=2)

        # Bottom-right: Technical CCTV bitrate telemetry (right-aligned to corner bracket)
        meta_str = f"{cctv_fps}FPS · CH04 · RAW"
        meta_w = sum(draw.textbbox((0, 0), ch, font=f_meta)[2] for ch in meta_str) + 2 * max(0, len(meta_str) - 1)
        draw_tracked_text(draw, (1080 - 82 - meta_w, 1626), meta_str, f_meta, (210, 226, 218, 158), tracking=2)

        frame.save(out_dir / f"hud_{idx:05d}.png", "PNG")

    return out_dir / "hud_%05d.png"


def make_text_slate_png(
    out_png: Path,
    lines: list[tuple[str, int, tuple[int, int, int, int], int]],
    bg_rgb: tuple[int, int, int] = (6, 7, 7),
    width: int = 1080,
    height: int = 1920,
    add_scanlines: bool = True,
):
    """Render a razor-sharp terminal end slate or subliminal ARG blink frame."""
    img = Image.new("RGBA", (width, height), (*bg_rgb, 255))
    draw = ImageDraw.Draw(img)

    if add_scanlines:
        for y in range(0, height, 4):
            draw.line([(0, y), (width, y)], fill=(0, 0, 0, 55), width=1)

    for text, y_pos, rgba, size in lines:
        f = load_font(size)
        draw_tracked_text(draw, (0, y_pos), text, f, rgba, tracking=3, shadow=False, center_x=width // 2)

    img.convert("RGB").save(out_png, "PNG")


def run_ffmpeg(cmd: list[str]):
    proc = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg failed ({proc.returncode}):\n{proc.stderr[-1200:]}")


def render_cctv(
    input_path: Path,
    output_path: Path,
    cam_label: str = "CAM-04 // BASEMENT_B2",
    date_label: str = "26.12.2026",
    start_hour: int = 2,
    start_min: int = 14,
    start_sec: int = 9,
    max_duration: float | None = None,
    trim_start: float = 0.0,
    cctv_fps: int = 15,
    tint: str = "cold",
    arg_clue: bool = False,
    arg_code: str = "SIGNAL // 404-RESET",
    arg_phone: str = "WA +91 95992 22877",
):
    info = probe_video(input_path)
    src_dur = max(1.0, info["duration"] - trim_start)
    clip_dur = min(src_dur, max_duration) if max_duration else src_dur
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="grphx_cctv_") as tmp:
        tmp_dir = Path(tmp)
        hud_dir = tmp_dir / "hud"
        hud_dir.mkdir(parents=True, exist_ok=True)

        base_sec = start_hour * 3600 + start_min * 60 + start_sec
        hud_pattern = generate_hud_sequence(
            hud_dir, clip_dur, cam_label, date_label, base_sec, cctv_fps
        )

        seg_main = tmp_dir / "01_main.mp4"
        seg_glitch = tmp_dir / "02_glitch.mp4"
        seg_clue = tmp_dir / "03_clue.mp4"
        seg_slate = tmp_dir / "04_slate.mp4"

        if tint == "green":
            ccm = "colorchannelmixer=.26:.50:.10:0:.28:.64:.12:0:.22:.46:.14:0"
        else:
            ccm = "colorchannelmixer=.30:.56:.12:0:.31:.59:.12:0:.31:.58:.15:0"

        v_filter = (
            f"[0:v]fps={cctv_fps},"
            f"scale=1080:1920:force_original_aspect_ratio=increase,"
            f"crop=1080:1920,"
            f"{ccm},"
            f"eq=contrast=1.26:brightness=-0.04:gamma=0.92,"
            f"unsharp=3:3:0.5:3:3:0.0,"
            f"noise=alls=14:allf=t+u,"
            f"vignette=PI/4.2[base];"
            f"[base][1:v]overlay=0:0:shortest=1,fps=30,format=yuv420p[vout]"
        )

        if info["has_audio"]:
            a_filter = (
                f"[0:a]aformat=sample_rates=48000:channel_layouts=stereo,"
                f"highpass=f=260,lowpass=f=3200,volume=0.85[cam_a];"
                f"[2:a]volume=0.032[h50];"
                f"[3:a]volume=0.016[h100];"
                f"[4:a]highpass=f=120,lowpass=f=4500,volume=0.55[hiss];"
                f"[cam_a][h50][h100][hiss]amix=inputs=4:duration=first:normalize=0,"
                f"alimiter=limit=0.92[aout]"
            )
        else:
            a_filter = (
                f"[2:a]volume=0.045[h50];"
                f"[3:a]volume=0.022[h100];"
                f"[4:a]highpass=f=120,lowpass=f=4500,volume=0.65[hiss];"
                f"[h50][h100][hiss]amix=inputs=3:duration=first:normalize=0,"
                f"aformat=sample_rates=48000:channel_layouts=stereo,alimiter=limit=0.92[aout]"
            )

        cmd_main = [
            "ffmpeg", "-y",
            "-ss", f"{trim_start:.3f}", "-t", f"{clip_dur:.3f}", "-i", str(input_path),
            "-framerate", "2", "-i", str(hud_pattern),
            "-f", "lavfi", "-t", f"{clip_dur:.3f}", "-i", "sine=frequency=50:sample_rate=48000",
            "-f", "lavfi", "-t", f"{clip_dur:.3f}", "-i", "sine=frequency=100:sample_rate=48000",
            "-f", "lavfi", "-t", f"{clip_dur:.3f}", "-i", "anoisesrc=color=pink:amplitude=0.012:sample_rate=48000",
            "-filter_complex", f"{v_filter};{a_filter}",
            "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-maxrate", "10M", "-bufsize", "20M", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            str(seg_main),
        ]
        run_ffmpeg(cmd_main)

        # Segment 2: 0.36s analog CCTV static burst
        cmd_glitch = [
            "ffmpeg", "-y",
            "-f", "lavfi", "-t", "0.36", "-i", "color=c=0x111412:s=1080x1920:r=30",
            "-f", "lavfi", "-t", "0.36", "-i", "anoisesrc=color=white:amplitude=0.18:sample_rate=48000",
            "-vf", "noise=alls=85:allf=t+u,eq=contrast=1.8,format=yuv420p",
            "-af", "highpass=f=400,lowpass=f=6000,aformat=sample_rates=48000:channel_layouts=stereo",
            "-c:v", "libx264", "-preset", "fast", "-crf", "22", "-maxrate", "10M", "-bufsize", "20M", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            str(seg_glitch),
        ]
        run_ffmpeg(cmd_glitch)

        segments = [seg_main, seg_glitch]

        # Optional Segment 3: 0.30s subliminal ARG blink frame
        if arg_clue:
            clue_png = tmp_dir / "clue.png"
            make_text_slate_png(
                clue_png,
                lines=[
                    (arg_code, 898, (235, 248, 240, 255), 34),
                    (arg_phone, 958, (158, 186, 168, 240), 25),
                    ("SEND CODE TO UNLOCK EARLY ARCHIVE", 1018, (118, 138, 126, 220), 19),
                ],
                bg_rgb=(10, 14, 12),
            )
            cmd_clue = [
                "ffmpeg", "-y",
                "-loop", "1", "-t", "0.30", "-framerate", "30", "-i", str(clue_png),
                "-f", "lavfi", "-t", "0.30", "-i", "sine=frequency=1040:sample_rate=48000",
                "-vf", "noise=alls=16:allf=t,format=yuv420p",
                "-af", "volume=0.055,aformat=sample_rates=48000:channel_layouts=stereo",
                "-c:v", "libx264", "-preset", "fast", "-crf", "22", "-maxrate", "10M", "-bufsize", "20M", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                str(seg_clue),
            ]
            run_ffmpeg(cmd_clue)
            segments.append(seg_clue)

        # Final Segment: 1.90s [SIGNAL LOST // FRAME 404] slate
        slate_png = tmp_dir / "slate.png"
        make_text_slate_png(
            slate_png,
            lines=[
                ("[SIGNAL LOST // FRAME 404]", 884, (232, 242, 236, 255), 34),
                ("01.01.2027 · THE RESET", 952, (186, 198, 190, 240), 27),
                ("WWW.GRPHX.IN", 1012, (124, 136, 128, 220), 21),
            ],
            bg_rgb=(5, 6, 6),
        )
        cmd_slate = [
            "ffmpeg", "-y",
            "-loop", "1", "-t", "1.90", "-framerate", "30", "-i", str(slate_png),
            "-f", "lavfi", "-t", "1.90", "-i", "sine=frequency=50:sample_rate=48000",
            "-vf", "noise=alls=6:allf=t,fade=t=out:st=1.55:d=0.35,format=yuv420p",
            "-af", "volume=0.025,afade=t=out:st=1.40:d=0.50,aformat=sample_rates=48000:channel_layouts=stereo",
            "-c:v", "libx264", "-preset", "fast", "-crf", "22", "-maxrate", "10M", "-bufsize", "20M", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            str(seg_slate),
        ]
        run_ffmpeg(cmd_slate)
        segments.append(seg_slate)

        concat_txt = tmp_dir / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{p}'" for p in segments), encoding="utf-8")
        cmd_concat = [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
            "-c", "copy", "-movflags", "+faststart", str(output_path),
        ]
        run_ffmpeg(cmd_concat)

    return output_path


def main():
    p = argparse.ArgumentParser(description="GRPHX CCTV // Surveillance Archive Reel Renderer")
    p.add_argument("input", help="Raw iPhone video (.mov / .mp4)")
    p.add_argument("-o", "--output", help="Output MP4 path (default: exports/CCTV_Archive/<name>_CCTV_9x16.mp4)")
    p.add_argument("--cam", default="CAM-04 // BASEMENT_B2", help="Top-left camera ID text")
    p.add_argument("--date", default=datetime.now().strftime("%d.%m.%Y"), help="CCTV date string")
    p.add_argument("--time", default="02:14:09", help="CCTV start clock HH:MM:SS")
    p.add_argument("--trim-start", type=float, default=0.0, help="Start offset in seconds")
    p.add_argument("--max-dur", type=float, default=None, help="Max duration of main clip in seconds")
    p.add_argument("--fps", type=int, default=15, help="Security cam frame cadence (12-15fps feels real)")
    p.add_argument("--tint", choices=["cold", "green"], default="cold", help="Color grade: cold steel B&W or green night-vision")
    p.add_argument("--arg-clue", action="store_true", help="Insert 0.30s subliminal WhatsApp ARG blink frame before end slate")
    p.add_argument("--arg-code", default="SIGNAL // 404-RESET", help="Subliminal ARG code")
    args = p.parse_args()

    inp = Path(args.input).expanduser().resolve()
    if not inp.exists():
        print(f"ERROR: Input file not found: {inp}", file=sys.stderr)
        sys.exit(1)

    if args.output:
        out = Path(args.output).expanduser().resolve()
    else:
        out = DEFAULT_OUT_DIR / f"{inp.stem}_CCTV_9x16.mp4"

    hh, mm, ss = [int(x) for x in args.time.split(":")]
    result = render_cctv(
        input_path=inp,
        output_path=out,
        cam_label=args.cam,
        date_label=args.date,
        start_hour=hh,
        start_min=mm,
        start_sec=ss,
        max_duration=args.max_dur,
        trim_start=args.trim_start,
        cctv_fps=args.fps,
        tint=args.tint,
        arg_clue=args.arg_clue,
        arg_code=args.arg_code,
    )
    print(f"RENDER_OK: {result}")


if __name__ == "__main__":
    main()
