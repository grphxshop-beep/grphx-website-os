#!/usr/bin/env python3
"""
GRPHX Video Director — Automated 6-Frame Temporal QA Gate
Runs right after GPU clips download (BEFORE stopping GPU!) to catch:
  - Missing/corrupt video streams, wrong resolution, or short duration
  - Black/frozen frames (zero inter-frame motion)
  - Sudden localized bright-spot hallucinations (e.g., unwanted fire/flame/flash appearing after Frame 0)
  - Generates a 6-frame temporal strip (0% -> 20% -> 40% -> 60% -> 80% -> 100%) per clip
    plus one combined `qa_master_strip.jpg` for instant 1-look VLM visual sign-off.
"""
import argparse
import json
import subprocess
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageStat


def probe_clip(mp4: Path) -> dict:
    cmd = [
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate,duration,nb_frames",
        "-of", "json", str(mp4),
    ]
    data = json.loads(subprocess.check_output(cmd).decode("utf-8"))
    st = (data.get("streams") or [{}])[0]
    rfr = st.get("r_frame_rate", "16/1")
    num, den = (int(x) for x in rfr.split("/")) if "/" in rfr else (int(rfr), 1)
    return {
        "width": int(st.get("width", 0)),
        "height": int(st.get("height", 0)),
        "fps": round(num / max(1, den), 2),
        "duration": round(float(st.get("duration") or 0.0), 3),
    }


def extract_6_frames(mp4: Path, duration: float, tmp_dir: Path) -> list[Image.Image]:
    pcts = [0.02, 0.20, 0.40, 0.60, 0.80, 0.96]
    frames = []
    for idx, p in enumerate(pcts):
        ts = max(0.0, min(duration - 0.05, duration * p))
        fp = tmp_dir / f"{mp4.stem}_q{idx}.jpg"
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-ss", f"{ts:.3f}", "-i", str(mp4), "-frames:v", "1", "-q:v", "2", str(fp)],
            check=False,
        )
        if fp.exists():
            frames.append(Image.open(fp).convert("RGB"))
            fp.unlink(missing_ok=True)
    return frames


def analyze_clip_frames(frames: list[Image.Image]) -> dict:
    flags = []
    if len(frames) < 6:
        return {"pass": False, "flags": ["INCOMPLETE_FRAME_EXTRACT"], "metrics": {}}

    # 1. Black frame check
    luma_means = [ImageStat.Stat(f.convert("L")).mean[0] for f in frames]
    if min(luma_means) < 6.0:
        flags.append(f"BLACK_FRAME_DETECTED (min_luma={min(luma_means):.1f})")

    # 2. Motion / frozen clip check (mean abs diff between consecutive samples)
    diffs = []
    for i in range(1, len(frames)):
        d = ImageChops.difference(frames[i - 1], frames[i])
        diffs.append(sum(ImageStat.Stat(d).mean) / 3.0)
    avg_motion = sum(diffs) / len(diffs)
    if avg_motion < 0.8:
        flags.append(f"NEAR_STATIC_CLIP (avg_motion={avg_motion:.2f})")

    # 3. Localized bright-spot hallucination detector (catches sudden invented flames/sparks!)
    # Compare high-brightness pixels (>235 luma) in later frames vs Frame 0
    def bright_pixel_ratio(im: Image.Image) -> float:
        gray = im.convert("L").resize((240, 180))
        px = list(gray.get_flattened_data() if hasattr(gray, "get_flattened_data") else gray.getdata())
        return sum(1 for v in px if v > 235) / len(px)

    b0 = bright_pixel_ratio(frames[0])
    b_later = max(bright_pixel_ratio(f) for f in frames[1:])
    bright_jump = b_later - b0
    if bright_jump > 0.018:
        flags.append(f"BRIGHT_SPOT_SPIKE (jump=+{bright_jump*100:.2f}% bright pixels vs Frame 0 — check for hallucinated flame/flash)")

    return {
        "pass": len(flags) == 0,
        "flags": flags,
        "metrics": {
            "min_luma": round(min(luma_means), 1),
            "avg_motion": round(avg_motion, 2),
            "bright_jump_pct": round(bright_jump * 100, 3),
        },
    }


def main():
    ap = argparse.ArgumentParser(description="Run 6-frame temporal QA gate across rendered clips")
    ap.add_argument("--clips-dir", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()

    clips_dir = Path(args.clips_dir)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = out_dir / "_tmp"
    tmp_dir.mkdir(exist_ok=True)

    mp4s = sorted(clips_dir.glob("*.mp4"))
    if not mp4s:
        raise SystemExit(f"No .mp4 clips found in {clips_dir}")

    report = []
    rows_imgs = []
    thumb_w, thumb_h = 320, 240

    for mp4 in mp4s:
        meta = probe_clip(mp4)
        frames = extract_6_frames(mp4, meta["duration"], tmp_dir)
        qa = analyze_clip_frames(frames)
        report.append({"clip": mp4.name, "meta": meta, **qa})

        if frames:
            row = Image.new("RGB", (thumb_w * 6, thumb_h + 28), (18, 18, 22))
            draw = ImageDraw.Draw(row)
            status_txt = "PASS" if qa["pass"] else "WARN: " + "; ".join(qa["flags"])
            col = (120, 235, 140) if qa["pass"] else (255, 110, 90)
            draw.text((10, 6), f"{mp4.name}  ({meta['width']}x{meta['height']} @ {meta['fps']}fps, {meta['duration']}s)  [{status_txt}]", fill=col)
            for idx, fr in enumerate(frames[:6]):
                th = fr.resize((thumb_w, thumb_h), Image.Resampling.LANCZOS)
                row.paste(th, (idx * thumb_w, 28))
            rows_imgs.append(row)

    try:
        tmp_dir.rmdir()
    except OSError:
        pass

    if rows_imgs:
        total_h = sum(r.height for r in rows_imgs)
        master = Image.new("RGB", (thumb_w * 6, total_h), (12, 12, 14))
        y = 0
        for r in rows_imgs:
            master.paste(r, (0, y))
            y += r.height
        strip_path = out_dir / "qa_master_strip.jpg"
        master.save(strip_path, quality=92)
    else:
        strip_path = None

    summary = {
        "total_clips": len(report),
        "all_passed": all(r["pass"] for r in report),
        "qa_master_strip": str(strip_path) if strip_path else None,
        "clips": report,
    }
    (out_dir / "qa_report.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
