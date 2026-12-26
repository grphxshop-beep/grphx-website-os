#!/usr/bin/env python3
"""
GRPHX™ × PAP Magazine — 25.0s Tight Avant-Garde Cut (9:16 · 1080x1920 · 25fps)
- Exact 25.00s high-retention runtime (seamless beat-matched finale audio edit)
- 8 distinct GRPHX garments — each shown ONLY ONCE in normal color (zero repeated garment frames!)
- 5 high-impact Solarized X-Ray Negative Invert flashes woven throughout the edit
- Heavy 16mm handheld camera shake + micro-roll + 44px cut-entry jolts
- Every-frame circular optical halo glass blur + 16mm rounded film gate
- 100% open flowing hair across all female frames
- Animated Blinking Macro Close-Up + Synchronized 70-Eye Blinking 5x14 Grid
"""

import pathlib
import subprocess
import sys
import tempfile
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, "/Users/abhiknandy/Documents/GRPHX-Website/tools")
import assemble_grphx_pap_film as ap

WORKSPACE = pathlib.Path("/Users/abhiknandy/Documents/GRPHX-Website")
PACK = WORKSPACE / "exports" / "GRPHX_PAP_Editorial_Pack"
CLIPS = PACK / "clips"
BLINK = PACK / "blink_fx"
OUT_MP4 = WORKSPACE / "exports" / "GRPHX_PAP_Editorial_25s_FINAL_IG_Reel_9x16.mp4"


def build_25s_soundtrack(src_wav: pathlib.Path, out_wav: pathlib.Path):
    """Crossfade 0:00..21.35s into the exact PAP finale drop 32.05..35.84s -> exact 25.00s master WAV."""
    ap.run_ff([
        "ffmpeg", "-y",
        "-i", str(src_wav),
        "-filter_complex",
        "[0:a]atrim=0:21.35,asetpts=PTS-STARTPTS[a1];"
        "[0:a]atrim=32.05:35.84,asetpts=PTS-STARTPTS[a2];"
        "[a1][a2]acrossfade=d=0.14:c1=tri:c2=tri,atrim=0:25.00,afade=t=out:st=24.55:d=0.45[aout]",
        "-map", "[aout]",
        "-ar", "44100", "-ac", "2",
        str(out_wav),
    ])


def main():
    s = {
        1: CLIPS / "shot_01_intro_prism.mp4",
        2: CLIPS / "shot_02_drape_utility.mp4",
        3: CLIPS / "shot_03_lowangle_denim.mp4",
        4: CLIPS / "shot_04_macro_gaze.mp4",
        5: CLIPS / "shot_05_offwhite_prism.mp4",
        6: CLIPS / "shot_06_triptych_shadow.mp4",
        7: CLIPS / "shot_07_gloves_doubleexp.mp4",
        8: CLIPS / "shot_08_climax_barrel.mp4",
    }
    blink_macro = BLINK / "blink_macro_seg.mp4"
    blink_grid = BLINK / "blink_eyegrid_seg.mp4"

    with tempfile.TemporaryDirectory(prefix="grphx_pap25_") as tmp:
        td = pathlib.Path(tmp)
        halo_wide = td / "halo_wide.png"
        halo_tight = td / "halo_tight.png"
        gate_png = td / "gate.png"
        burn_png = td / "burn.png"
        intro_logo = td / "intro_logo.png"
        end_slate = td / "end_slate.png"
        audio_25 = td / "soundtrack_25s.wav"

        ap.make_halo_blur_mask(halo_wide, inner_rx=0.31, inner_ry=0.32, cy_ratio=0.38)
        ap.make_halo_blur_mask(halo_tight, inner_rx=0.25, inner_ry=0.25, cy_ratio=0.36)
        ap.make_16mm_gate_png(gate_png)
        ap.make_film_burn_png(burn_png)
        ap.make_logo_overlay_png(intro_logo, subtitle="", solid_black=False)
        ap.make_logo_overlay_png(end_slate, subtitle="01.01.2027 · THE RESET", solid_black=True)
        build_25s_soundtrack(PACK / "ref_soundtrack.wav", audio_25)

        # EXACT 25.00s TIMELINE — ZERO REPEATED NORMAL GARMENT FRAMES + 5 NEGATIVE/SOLARIZE HITS!
        # Tuple: (src_id, dur, start_sec, zoom, mode, tight_halo, blur_sigma)
        timeline = [
            # 00.00 - 02.00: Bomber Shrug + Shades (Intro Warm Amber Burn + Bold GRPHX)
            (1, 2.00, 0.0, 1.04, "burn_intro", True, 26.0),
            # 02.00 - 04.40: 4-Pocket Utility Shirt on Dark Slate Drape (1x normal)
            (2, 2.40, 0.2, 1.03, "halo", False, 24.0),
            # 04.40 - 06.00: Double-Waist Ice Blue Denim Low-Angle (1x normal)
            (3, 1.60, 0.0, 1.03, "whip_in", False, 22.0),
            # 06.00 - 06.72: NEGATIVE SHOCK #1 — Tight Sunglasses Solarized X-Ray Flash
            (1, 0.72, 1.4, 1.18, "solarize", True, 28.0),
            # 06.72 - 08.40: 330 GSM Off-White Trackpant + Shades (1x normal)
            (5, 1.68, 0.2, 1.04, "halo", True, 25.0),
            # 08.40 - 10.40: 3-Panel Vertical Chiaroscuro Triptych — Bomber + Cargo (1x normal)
            (6, 2.00, 0.1, 1.02, "triptych", False, 20.0),
            # 10.40 - 12.60: Double-Exposure Mock-Neck + Opera Gloves, Open Hair (1x normal)
            (7, 2.20, 0.3, 1.06, "double_exp", True, 25.0),
            # 12.60 - 13.48: NEGATIVE SHOCK #2 — Tight Double-Waist Cutout Solarized Flash
            (3, 0.88, 1.4, 1.18, "solarize", True, 28.0),
            # 13.48 - 15.48: Sculptural Barrel Jeans Spotlight, Open Hair (1x normal)
            (8, 2.00, 0.2, 1.04, "halo", False, 22.0),
            # 15.48 - 17.48: BLINKING MACRO GAZE (Open Hair — Open -> Close -> Snap Open)
            ("BLINK_MACRO", 2.00, 0.0, 1.0, "prebaked", False, 0.0),
            # 17.48 - 18.36: NEGATIVE SHOCK #3 — Tight Off-White Trackpant Solarized Flash
            (5, 0.88, 1.5, 1.18, "solarize", True, 28.0),
            # 18.36 - 19.16: Warm Amber Film-Burn Hit on Utility Shirt
            (2, 0.80, 1.5, 1.16, "burn_climax", True, 28.0),
            # 19.16 - 20.24: BLINKING 70-EYE 5x14 GRID (All 70 Eyes Blinking in Unison!)
            ("BLINK_GRID", 1.08, 0.0, 1.0, "prebaked", False, 0.0),
            # 20.24 - 21.64: NEGATIVE CLIMAX #4 — Open-Hair Opera Gloves Solarized X-Ray
            (7, 1.40, 1.3, 1.14, "solarize", True, 28.0),
            # 21.64 - 23.08: NEGATIVE CLIMAX #5 — Sculptural Barrel Jeans Solarized Eclipse
            (8, 1.44, 1.3, 1.16, "solarize", True, 30.0),
            # 23.08 - 25.00: Pitch-Black GRPHX / 01.01.2027 THE RESET End Slate
            ("END_SLATE", 1.92, 0.0, 1.0, "slate", False, 0.0),
        ]

        total_dur = sum(x[1] for x in timeline)
        assert abs(total_dur - 25.00) < 0.01, f"Expected 25.00s, got {total_dur}"

        # Strict anti-repeat check: no shot ID may repeat within any 2-cut window (no A->A or A->B->A)
        recent = []
        for idx, item in enumerate(timeline, 1):
            cid = item[0]
            assert cid not in recent[-2:], f"Repeat violation at seg {idx}: {cid}"
            recent.append(cid)
        print(f"TIMELINE_25S_VERIFIED: {len(timeline)} cuts | total={total_dur:.2f}s | 5 negative FX hits | zero repeats", flush=True)

        seg_paths = []
        for idx, (src_id, dur, st, zm, mode, tight, sigma) in enumerate(timeline, 1):
            seg_out = td / f"seg_{idx:02d}.mp4"
            msk = halo_tight if tight else halo_wide
            if src_id == "BLINK_MACRO":
                ap.run_ff(["ffmpeg", "-y", "-i", str(blink_macro), "-t", f"{dur:.3f}", "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", "-an", str(seg_out)])
            elif src_id == "BLINK_GRID":
                ap.run_ff(["ffmpeg", "-y", "-i", str(blink_grid), "-t", f"{dur:.3f}", "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", "-an", str(seg_out)])
            elif src_id == "END_SLATE":
                ap.render_static_fx_segment(end_slate, seg_out, dur, halo_wide, gate_png, apply_halo=False, fade_out=True)
            else:
                ap.render_beat_segment(
                    src_mp4=s[src_id],
                    out_mp4=seg_out,
                    dur=dur,
                    halo_mask_png=msk,
                    gate_png=gate_png,
                    start_sec=st,
                    zoom_scale=zm,
                    mode=mode,
                    burn_png=burn_png,
                    logo_png=intro_logo,
                    blur_sigma=sigma,
                )
            seg_paths.append(seg_out)
            print(f"  [25s SEG {idx:02d}/{len(timeline)}] {src_id} ({dur:.2f}s · {mode}) OK", flush=True)

        concat_txt = td / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{p}'" for p in seg_paths), encoding="utf-8")
        vid_only = td / "vid25.mp4"
        ap.run_ff(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(vid_only)])

        ap.run_ff([
            "ffmpeg", "-y",
            "-i", str(vid_only),
            "-i", str(audio_25),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-maxrate", "12M", "-bufsize", "24M", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
            "-shortest", "-movflags", "+faststart",
            str(OUT_MP4),
        ])

    # Build 9-frame QA showcase grid for the 25s Negative Cut
    qa = PACK / "final_qa"
    qa.mkdir(parents=True, exist_ok=True)
    stamps = [
        (0.9, "01 // INTRO BURN + GRPHX"),
        (3.2, "02 // 4-POCKET UTILITY"),
        (6.3, "03 // NEGATIVE #1 SHADES"),
        (9.4, "04 // 3-PANEL TRIPTYCH"),
        (13.0, "05 // NEGATIVE #2 DENIM"),
        (16.4, "06 // OPEN-HAIR BLINK"),
        (19.6, "07 // 70-EYE BLINK GRID"),
        (21.0, "08 // NEGATIVE #4 GLOVES"),
        (24.0, "09 // END SLATE (25s)"),
    ]
    tw, th, pad = 360, 640, 16
    sheet = Image.new("RGB", (3 * tw + 4 * pad, 3 * th + 4 * pad), (8, 9, 10))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Courier New Bold.ttf", 17)
    for i, (t, lbl) in enumerate(stamps):
        fp = qa / f"f25_{i:02d}.png"
        subprocess.run(["ffmpeg", "-y", "-ss", str(t), "-i", str(OUT_MP4), "-frames:v", "1", str(fp)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        im = Image.open(fp).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        r, c = divmod(i, 3)
        x, y = pad + c * (tw + pad), pad + r * (th + pad)
        sheet.paste(im, (x, y))
        draw.rectangle([(x, y + th - 30), (x + tw, y + th)], fill=(6, 7, 8))
        draw.text((x + 10, y + th - 24), lbl, fill=(230, 240, 236), font=font)
    sheet.save(qa / "FINAL_25S_NEGATIVE_QA_GRID.jpg", "JPEG", quality=90)
    print(f"FINAL_25S_OK: {OUT_MP4}")


if __name__ == "__main__":
    main()
