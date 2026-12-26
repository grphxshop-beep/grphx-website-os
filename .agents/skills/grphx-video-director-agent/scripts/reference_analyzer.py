#!/usr/bin/env python3
"""
GRPHX Video Director — Reference Reel Deconstructor
Extracts:
  1. Clean 44.1kHz stereo WAV soundtrack
  2. Exact video metadata (width, height, fps, duration)
  3. Scene cut timestamps (FFmpeg scene detector)
  4. Musical onset / transient peak timestamps & estimated BPM (pure stdlib + optional librosa)
  5. 20-frame contact sheet for instant visual inspection
"""
import argparse
import json
import math
import struct
import subprocess
import wave
from pathlib import Path
from PIL import Image


def ffprobe_meta(video_path: Path) -> dict:
    cmd = [
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate,duration,nb_frames",
        "-show_entries", "format=duration",
        "-of", "json", str(video_path),
    ]
    data = json.loads(subprocess.check_output(cmd).decode("utf-8"))
    st = (data.get("streams") or [{}])[0]
    fmt = data.get("format") or {}
    rfr = st.get("r_frame_rate", "25/1")
    num, den = (int(x) for x in rfr.split("/")) if "/" in rfr else (int(rfr), 1)
    fps = round(num / max(1, den), 3)
    dur = float(st.get("duration") or fmt.get("duration") or 0.0)
    return {
        "width": int(st.get("width", 0)),
        "height": int(st.get("height", 0)),
        "fps": fps,
        "duration": round(dur, 3),
        "aspect_ratio": f"{st.get('width', 0)}:{st.get('height', 0)}",
    }


def extract_audio(video_path: Path, wav_path: Path) -> bool:
    cmd = [
        "ffmpeg", "-y", "-v", "error", "-i", str(video_path),
        "-vn", "-acodec", "pcm_s16le", "-ar", "44100", "-ac", "2",
        str(wav_path),
    ]
    res = subprocess.run(cmd)
    return res.returncode == 0 and wav_path.exists() and wav_path.stat().st_size > 100


def detect_scene_cuts(video_path: Path, threshold: float = 0.22) -> list[float]:
    cmd = [
        "ffmpeg", "-i", str(video_path),
        "-vf", f"select='gt(scene,{threshold})',showinfo",
        "-f", "null", "-",
    ]
    p = subprocess.run(cmd, stderr=subprocess.PIPE, text=True)
    cuts = []
    for line in p.stderr.splitlines():
        if "pts_time:" in line:
            try:
                t = round(float(line.split("pts_time:")[1].split()[0]), 3)
                if not cuts or (t - cuts[-1]) >= 0.15:
                    cuts.append(t)
            except Exception:
                pass
    return cuts


def analyze_audio_beats(wav_path: Path) -> dict:
    """Detect high-energy transient hits (gunshots, snares, kicks) and approximate BPM."""
    try:
        import librosa
        y, sr = librosa.load(str(wav_path), sr=22050, mono=True)
        tempo, beats = librosa.beat.beat_track(y=y, sr=sr)
        beat_times = [round(float(x), 3) for x in librosa.frames_to_time(beats, sr=sr)]
        onset_env = librosa.onset.onset_strength(y=y, sr=sr)
        peaks = librosa.onset.onset_detect(onset_envelope=onset_env, sr=sr, backtrack=False)
        onset_times = [round(float(x), 3) for x in librosa.frames_to_time(peaks, sr=sr)]
        bpm = round(float(tempo[0] if hasattr(tempo, "__len__") else tempo), 1)
        return {
            "engine": "librosa",
            "bpm": bpm,
            "beat_times": beat_times,
            "strong_transients": onset_times[:60],
        }
    except Exception:
        pass

    # Pure-stdlib energy-flux onset & beat detector (zero external deps!)
    with wave.open(str(wav_path), "rb") as wf:
        sr = wf.getframerate()
        nch = wf.getnchannels()
        raw = wf.readframes(wf.getnframes())
    samples = struct.unpack(f"<{len(raw) // 2}h", raw)
    mono = [abs(samples[i]) / 32768.0 for i in range(0, len(samples), nch)]

    hop = int(sr * 0.02)  # 20ms windows (50 Hz envelope)
    env = []
    for i in range(0, len(mono) - hop, hop):
        seg = mono[i : i + hop]
        rms = math.sqrt(sum(v * v for v in seg) / len(seg))
        env.append(rms)

    # Positive energy flux (catches sharp hits: kicks, snares, gunshots!)
    flux = [0.0] + [max(0.0, env[i] - env[i - 1]) for i in range(1, len(env))]
    avg_flux = sum(flux) / max(1, len(flux))
    std_flux = math.sqrt(sum((x - avg_flux) ** 2 for x in flux) / max(1, len(flux)))
    thresh = avg_flux + 1.65 * std_flux

    transients = []
    last_i = -10
    for i in range(1, len(flux) - 1):
        if flux[i] > thresh and flux[i] >= flux[i - 1] and flux[i] >= flux[i + 1]:
            if i - last_i >= 10:  # min 200ms spacing
                transients.append({"time": round(i * 0.02, 3), "strength": round(flux[i], 4)})
                last_i = i

    # Estimate BPM via median inter-onset interval folded into [70, 160] BPM
    bpm = 0.0
    if len(transients) >= 4:
        iois = [
            transients[i]["time"] - transients[i - 1]["time"]
            for i in range(1, len(transients))
            if 0.25 <= (transients[i]["time"] - transients[i - 1]["time"]) <= 1.2
        ]
        if iois:
            iois.sort()
            med = iois[len(iois) // 2]
            bpm = 60.0 / med
            while bpm < 70.0:
                bpm *= 2.0
            while bpm > 160.0:
                bpm /= 2.0
            bpm = round(bpm, 1)

    return {
        "engine": "stdlib_energy_flux",
        "bpm": bpm,
        "strong_transients": [t["time"] for t in transients],
        "top_impact_hits": sorted(transients, key=lambda x: x["strength"], reverse=True)[:12],
    }


def build_contact_sheet(video_path: Path, duration: float, out_jpg: Path, count: int = 20):
    tmp_dir = out_jpg.parent / "_ref_frames_tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    thumbs = []
    for i in range(count):
        t = min(max(0.05, duration * (i + 0.5) / count), max(0.05, duration - 0.05))
        fp = tmp_dir / f"f_{i:02d}.jpg"
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", str(video_path), "-frames:v", "1", "-q:v", "3", str(fp)],
            check=False,
        )
        if fp.exists():
            im = Image.open(fp).convert("RGB")
            im.thumbnail((360, 360), Image.Resampling.LANCZOS)
            thumbs.append(im)
            fp.unlink(missing_ok=True)
    try:
        tmp_dir.rmdir()
    except OSError:
        pass
    if not thumbs:
        return
    tw, th = thumbs[0].size
    cols = 5
    rows = math.ceil(len(thumbs) / cols)
    sheet = Image.new("RGB", (tw * cols, th * rows), (12, 12, 12))
    for idx, im in enumerate(thumbs):
        sheet.paste(im, ((idx % cols) * tw, (idx // cols) * th))
    sheet.save(out_jpg, quality=92)


def main():
    ap = argparse.ArgumentParser(description="Analyze reference Reel for cuts, beats, and contact sheet")
    ap.add_argument("--video", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--scene-threshold", type=float, default=0.22)
    args = ap.parse_args()

    vid = Path(args.video)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    meta = ffprobe_meta(vid)
    wav_path = out / "ref_soundtrack.wav"
    has_audio = extract_audio(vid, wav_path)
    cuts = detect_scene_cuts(vid, args.scene_threshold)
    audio_info = analyze_audio_beats(wav_path) if has_audio else {"engine": "none", "bpm": 0.0, "strong_transients": []}
    sheet_path = out / "ref_contact_sheet.jpg"
    build_contact_sheet(vid, meta["duration"], sheet_path, count=20)

    blueprint = {
        "source_video": str(vid),
        "video": meta,
        "audio_wav": str(wav_path) if has_audio else None,
        "scene_cuts_sec": cuts,
        "audio_analysis": audio_info,
        "contact_sheet": str(sheet_path),
    }
    bp_path = out / "reference_blueprint.json"
    bp_path.write_text(json.dumps(blueprint, indent=2), encoding="utf-8")
    print(json.dumps(blueprint, indent=2))


if __name__ == "__main__":
    main()
