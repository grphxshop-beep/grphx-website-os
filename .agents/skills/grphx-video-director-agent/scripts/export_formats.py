#!/usr/bin/env python3
"""
GRPHX Video Director — Dual Format Reel Exporter (Native 4:3 + Letterboxed 9:16 1080x1920)
Produces crisp Instagram-ready H.264 High@L4.1 yuv420p +faststart encodes from any master MP4.
"""
import argparse
import subprocess
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description="Export IG-ready 4:3 and letterboxed 9:16 Reels")
    ap.add_argument("--master", required=True)
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--exports-dir", default="exports")
    args = ap.parse_args()

    master = Path(args.master)
    out_dir = Path(args.exports_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    out_4x3 = out_dir / f"{args.prefix}_IG_Reel_4x3.mp4"
    out_9x16 = out_dir / f"{args.prefix}_IG_Reel_9x16.mp4"

    subprocess.check_call([
        "ffmpeg", "-y", "-v", "error", "-i", str(master),
        "-c:v", "libx264", "-preset", "medium", "-crf", "19",
        "-maxrate", "9M", "-bufsize", "18M", "-pix_fmt", "yuv420p",
        "-c:a", "copy", "-movflags", "+faststart", str(out_4x3),
    ])
    subprocess.check_call([
        "ffmpeg", "-y", "-v", "error", "-i", str(master),
        "-vf", "scale=1080:810:flags=lanczos,pad=1080:1920:0:555:color=black",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-maxrate", "9M", "-bufsize", "18M", "-pix_fmt", "yuv420p",
        "-c:a", "copy", "-movflags", "+faststart", str(out_9x16),
    ])
    print(f"Exported:\n  4:3  -> {out_4x3}\n  9:16 -> {out_9x16}")


if __name__ == "__main__":
    main()
