#!/usr/bin/env python3
"""
GRPHX™ × PAP Magazine — 9:16 Avant-Garde Optical Prism Editorial Film Assembler (1080x1920, 25fps)

Signature Visual Effects (matched to PAP Magazine 'Sass n Class' reference):
  1. EVERY SINGLE FRAME has authentic optical circular halo / split-diopter glass blur & subtle
     refracted perimeter zoom (user's explicit brief: "keep the blur effect in every frame").
  2. Rounded 16mm analog film gate + subtle Kodak grain + cool desaturated slate-teal grade.
  3. Warm amber-orange 16mm film-burn light-leak streaks (intro & climax drop).
  4. Beat-synced rapid editorial cuts locked to reference_blueprint.json (157.9 BPM / ref_soundtrack.wav).
  5. 3-panel vertical chiaroscuro triptych split-screen (0:18.6 - 0:21.5).
  6. Translucent drifting double-exposure prism ghost (0:17.5 - 0:18.6 & 0:21.5 - 0:24.6).
  7. 5x5 hypnotic eye grid cropped from Shot 04 (0:30.6 - 0:31.7).
  8. Solarized X-Ray negative invert flash (0:31.7 - 0:32.8).
  9. Crisp centered GRPHX intro title & pitch-black GRPHX / 01.01.2027 THE RESET end slate.
"""

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

WORKSPACE = Path("/Users/abhiknandy/Documents/GRPHX-Website")
PACK_DIR = WORKSPACE / "exports" / "GRPHX_PAP_Editorial_Pack"
W, H = 1080, 1920
FPS = 25


def load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    candidates = [
        "/System/Library/Fonts/Supplemental/Arial Black.ttf",
        "/System/Library/Fonts/Supplemental/Impact.ttf",
        "/System/Library/Fonts/Supplemental/Courier New Bold.ttf",
        "/System/Library/Fonts/Menlo.ttc",
    ] if bold else [
        "/System/Library/Fonts/Supplemental/Courier New Bold.ttf",
        "/System/Library/Fonts/Menlo.ttc",
    ]
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                continue
    return ImageFont.load_default()


def run_ff(cmd: list[str]):
    proc = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg error:\n{proc.stderr[-1400:]}")


def make_halo_blur_mask(out_png: Path, inner_rx: float = 0.30, inner_ry: float = 0.30, cy_ratio: float = 0.37):
    """
    Create a grayscale optical halo mask (0=sharp center around face & core silhouette, 255=heavy
    refracted optical halo blur perimeter). Guarantees sharp eyes/garment with dreamy blur on EVERY frame.
    """
    img = Image.new("L", (W, H), 255)
    draw = ImageDraw.Draw(img)
    cx, cy = W // 2, int(H * cy_ratio)
    rx, ry = int(W * inner_rx), int(H * inner_ry)
    draw.ellipse([(cx - rx, cy - ry), (cx + rx, cy + ry)], fill=0)
    img = img.filter(ImageFilter.GaussianBlur(radius=110))
    img.save(out_png, "PNG")


def make_16mm_gate_png(out_png: Path):
    """Rounded 16mm analog film gate border with subtle organic corner vignette."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    mask = Image.new("L", (W, H), 255)
    draw = ImageDraw.Draw(mask)
    pad_x, pad_y = 18, 22
    draw.rounded_rectangle([(pad_x, pad_y), (W - pad_x, H - pad_y)], radius=64, fill=0)
    mask = mask.filter(ImageFilter.GaussianBlur(radius=4))
    img.putalpha(mask)
    img.save(out_png, "PNG")


def make_film_burn_png(out_png: Path):
    """Warm amber-orange 16mm film-burn light-leak overlay for intro & climax flashes."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    # Diagonal warm orange/red organic burn bloom
    draw.ellipse([(int(W * 0.12), int(H * 0.18)), (int(W * 1.15), int(H * 0.88))], fill=(255, 92, 18, 175))
    draw.ellipse([(int(W * 0.28), int(H * 0.28)), (int(W * 0.96), int(H * 0.72))], fill=(255, 148, 36, 155))
    img = img.filter(ImageFilter.GaussianBlur(radius=110))
    img.save(out_png, "PNG")


def make_logo_overlay_png(out_png: Path, subtitle: str = "", solid_black: bool = False):
    """Crisp editorial centered GRPHX wordmark overlay (transparent or solid black end slate)."""
    bg = (0, 0, 0, 255) if solid_black else (0, 0, 0, 0)
    img = Image.new("RGBA", (W, H), bg)
    draw = ImageDraw.Draw(img)

    f_main = load_font(104, bold=True)
    text = "GRPHX"
    tracking = 14
    widths = [draw.textbbox((0, 0), ch, font=f_main)[2] for ch in text]
    total_w = sum(widths) + tracking * (len(text) - 1)
    x = (W - total_w) // 2
    y = (H // 2) - 68

    for ch, w in zip(text, widths):
        if not solid_black:
            draw.text((x + 3, y + 3), ch, font=f_main, fill=(0, 0, 0, 140))
        draw.text((x, y), ch, font=f_main, fill=(248, 250, 250, 255))
        x += w + tracking

    if subtitle:
        f_sub = load_font(24, bold=False)
        sw = [draw.textbbox((0, 0), ch, font=f_sub)[2] for ch in subtitle]
        st = 5
        tw = sum(sw) + st * (len(subtitle) - 1)
        sx = (W - tw) // 2
        sy = y + 138
        for ch, w in zip(subtitle, sw):
            draw.text((sx, sy), ch, font=f_sub, fill=(195, 205, 202, 235))
            sx += w + st

    img.save(out_png, "PNG")


def make_eye_grid_png(shot04_path: Path, out_png: Path):
    """Crop ONLY the razor-sharp horizontal eye & brow from open-hair Shot 04 for a true PAP-style 5x14 hypnotic eye mosaic."""
    im = Image.open(shot04_path).convert("RGB")
    iw, ih = im.size
    # Open-hair Shot 04 eye sits cleanly at x=0.28..0.48, y=0.285..0.355
    crop = im.crop((int(iw * 0.28), int(ih * 0.285), int(iw * 0.48), int(ih * 0.355)))
    cols, rows = 5, 14
    cw, ch = W // cols, H // rows
    tile = crop.resize((cw, ch), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (W, H), (0, 0, 0))
    for r in range(rows):
        for c in range(cols):
            canvas.paste(tile, (c * cw, r * ch))
    canvas.save(out_png, "PNG")


def render_beat_segment(
    src_mp4: Path,
    out_mp4: Path,
    dur: float,
    halo_mask_png: Path,
    gate_png: Path,
    start_sec: float = 0.0,
    speed: float = 1.0,
    zoom_scale: float = 1.0,
    mode: str = "halo",  # halo | double_exp | triptych | solarize | burn_intro | burn_climax | whip_in
    burn_png: Path | None = None,
    logo_png: Path | None = None,
    blur_sigma: float = 22.0,
):
    """
    Render a beat-synced editorial segment with guaranteed Optical Halo Glass Blur on EVERY frame
    + rounded 16mm film gate + cool desaturated slate-teal grade + optional signature PAP FX.
    """
    # Generous overscale buffer (+14%) so heavy 16mm handheld shake + micro-roll never exposes black edges
    eff_zoom = zoom_scale + 0.14
    sw = int(round(W * eff_zoom / 2.0) * 2)
    sh = int(round(H * eff_zoom / 2.0) * 2)
    # Slightly enlarged refracted halo copy (creates real split-diopter prism glass stretch around border!)
    hw = int(round(W * 1.10 / 2.0) * 2)
    hh = int(round(H * 1.10 / 2.0) * 2)

    # Strong, visceral 16mm handheld camera shake (micro-roll + multi-frequency X/Y shake + hard cut-entry jolt)
    jolt = "44*if(lt(t,0.22),1-t/0.22,0)" if mode in ("whip_in", "burn_climax", "solarize") else "22*if(lt(t,0.16),1-t/0.16,0)"
    shake_crop = (
        f"rotate='0.022*sin(t*6.4)+0.011*cos(t*15.1)':ow=iw:oh=ih:fillcolor=black,"
        f"crop={W}:{H}:"
        f"x='clip((iw-{W})/2 + 28*sin(t*8.7) + 16*cos(t*16.3) + 10*sin(t*29.1) + ({jolt})*sin(t*62), 0, iw-{W})':"
        f"y='clip((ih-{H})/2 + 24*cos(t*7.2) + 14*sin(t*14.5) + 9*cos(t*25.3) + ({jolt})*cos(t*56), 0, ih-{H})'"
    )

    pts_expr = f"setpts=PTS/{speed:.3f}" if speed != 1.0 else "setpts=PTS-STARTPTS"
    # Unified raw cool slate-teal PAP Magazine 16mm cinema grade (slightly grittier & rawer contrast)
    grade = "eq=contrast=1.18:saturation=0.70:brightness=-0.02:gamma=0.95,colorbalance=rs=-0.04:gs=0.01:bs=0.06:rm=-0.03:bm=0.04"

    inputs = [
        "-stream_loop", "-1", "-ss", f"{start_sec:.3f}", "-i", str(src_mp4),
        "-loop", "1", "-i", str(halo_mask_png),
        "-loop", "1", "-i", str(gate_png),
    ]
    next_idx = 3
    burn_idx = None
    logo_idx = None
    if burn_png and mode in ("burn_intro", "burn_climax"):
        inputs += ["-loop", "1", "-i", str(burn_png)]
        burn_idx = next_idx
        next_idx += 1
    if logo_png and mode == "burn_intro":
        inputs += ["-loop", "1", "-i", str(logo_png)]
        logo_idx = next_idx
        next_idx += 1

    if mode == "triptych":
        # 3-panel vertical chiaroscuro split-screen: LEFT & RIGHT panels in Solarized X-Ray Negative,
        # CENTER panel in crisp normal chiaroscuro + handheld shake + optical halo blur!
        fc = (
            f"[0:v]{pts_expr},fps={FPS},scale={sw}:{sh}:force_original_aspect_ratio=increase,{shake_crop},"
            f"split=3[t1][t2][t3];"
            f"[t1]crop={W//3}:{H}:{(W-W//3)//2}:0,negate,eq=contrast=1.35:saturation=0.85,colorbalance=rs=-0.05:gs=0.02:bs=0.14[c1];"
            f"[t2]trim=start=0.28,setpts=PTS-STARTPTS,crop={W//3}:{H}:{(W-W//3)//2}:0,eq=contrast=1.45:brightness=-0.10:saturation=0.55,colorbalance=rs=-0.05:bs=0.07[c2];"
            f"[t3]trim=start=0.56,setpts=PTS-STARTPTS,crop={W//3}:{H}:{(W-W//3)//2}:0,negate,eq=contrast=1.35:saturation=0.85,colorbalance=rs=-0.05:gs=0.02:bs=0.14[c3];"
            f"[c1][c2][c3]hstack=inputs=3,split=2[sharp][rawb];"
            f"[rawb]scale={hw}:{hh},crop={W}:{H},gblur=sigma={blur_sigma:.1f}[blur];"
            f"[1:v]format=gray[msk];"
            f"[blur][msk]alphamerge[balpha];"
            f"[sharp][balpha]overlay=0:0,noise=alls=9:allf=t[graded];"
            f"[graded][2:v]overlay=0:0,trim=duration={dur:.3f},setpts=PTS-STARTPTS,format=yuv420p[vout]"
        )
    elif mode == "double_exp":
        # Translucent offset prism double-exposure ghost + universal halo blur + handheld shake
        fc = (
            f"[0:v]{pts_expr},fps={FPS},scale={sw}:{sh}:force_original_aspect_ratio=increase,{shake_crop},{grade},split=2[main][ghsrc];"
            f"[ghsrc]scale=1134:2016,crop={W}:{H},gblur=sigma=4,format=rgba,colorchannelmixer=aa=0.42[ghost];"
            f"[main][ghost]overlay=x='26*sin(t*3.6)':y='-12*cos(t*2.8)',split=2[sharp][rawb];"
            f"[rawb]scale={hw}:{hh},crop={W}:{H},gblur=sigma={blur_sigma:.1f}[blur];"
            f"[1:v]format=gray[msk];"
            f"[blur][msk]alphamerge[balpha];"
            f"[sharp][balpha]overlay=0:0,noise=alls=9:allf=t[graded];"
            f"[graded][2:v]overlay=0:0,trim=duration={dur:.3f},setpts=PTS-STARTPTS,format=yuv420p[vout]"
        )
    elif mode == "solarize":
        # X-Ray Solarized Negative Invert flash + heavy optical halo swirl + handheld shake (matching PAP 0:32)
        fc = (
            f"[0:v]{pts_expr},fps={FPS},scale={sw}:{sh}:force_original_aspect_ratio=increase,{shake_crop},"
            f"negate,eq=contrast=1.35:saturation=0.85,colorbalance=rs=-0.05:gs=0.02:bs=0.14,split=2[sharp][rawb];"
            f"[rawb]scale={hw}:{hh},crop={W}:{H},gblur=sigma={blur_sigma+8:.1f}[blur];"
            f"[1:v]format=gray[msk];"
            f"[blur][msk]alphamerge[balpha];"
            f"[sharp][balpha]overlay=0:0,noise=alls=11:allf=t[graded];"
            f"[graded][2:v]overlay=0:0,trim=duration={dur:.3f},setpts=PTS-STARTPTS,format=yuv420p[vout]"
        )
    else:
        # Standard optical halo glass lens blur (on EVERY frame) + handheld 16mm shake + optional whip-in blur
        whip = ",gblur=sigma=14:enable='lt(t,0.12)'" if mode == "whip_in" else ""
        fc_parts = [
            f"[0:v]{pts_expr},fps={FPS},scale={sw}:{sh}:force_original_aspect_ratio=increase,{shake_crop},{grade}{whip},split=2[sharp][rawb]",
            f"[rawb]scale={hw}:{hh},crop={W}:{H},gblur=sigma={blur_sigma:.1f}[blur]",
            f"[1:v]format=gray[msk]",
            f"[blur][msk]alphamerge[balpha]",
            f"[sharp][balpha]overlay=0:0,noise=alls=9:allf=t[base]",
        ]
        cur = "[base]"
        if burn_idx is not None:
            fc_parts.append(f"{cur}[{burn_idx}:v]overlay=0:0[burned]")
            cur = "[burned]"
        if logo_idx is not None:
            fc_parts.append(f"{cur}[{logo_idx}:v]overlay=0:0[titled]")
            cur = "[titled]"
        fc_parts.append(f"{cur}[2:v]overlay=0:0,trim=duration={dur:.3f},setpts=PTS-STARTPTS,format=yuv420p[vout]")
        fc = ";".join(fc_parts)

    cmd = [
        "ffmpeg", "-y",
        *inputs,
        "-filter_complex", fc,
        "-map", "[vout]",
        "-t", f"{dur:.3f}",
        "-r", str(FPS),
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        "-an",
        str(out_mp4),
    ]
    run_ff(cmd)


def render_static_fx_segment(
    src_png: Path,
    out_mp4: Path,
    dur: float,
    halo_mask_png: Path,
    gate_png: Path,
    apply_halo: bool = True,
    fade_out: bool = False,
):
    """Render eye-grid or end-slate segment at exact 25fps H.264."""
    if apply_halo:
        fc = (
            f"[0:v]fps={FPS},scale={W}:{H},split=2[sharp][rawb];"
            f"[rawb]scale=1160:2062,crop={W}:{H},gblur=sigma=18[blur];"
            f"[1:v]format=gray[msk];"
            f"[blur][msk]alphamerge[balpha];"
            f"[sharp][balpha]overlay=0:0,noise=alls=8:allf=t[g];"
            f"[g][2:v]overlay=0:0,format=yuv420p[vout]"
        )
        cmd = [
            "ffmpeg", "-y",
            "-loop", "1", "-t", f"{dur:.3f}", "-i", str(src_png),
            "-loop", "1", "-t", f"{dur:.3f}", "-i", str(halo_mask_png),
            "-loop", "1", "-t", f"{dur:.3f}", "-i", str(gate_png),
            "-filter_complex", fc,
            "-map", "[vout]",
            "-r", str(FPS),
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-an", str(out_mp4),
        ]
    else:
        fade = f",fade=t=out:st={max(0.1, dur-0.45):.2f}:d=0.45" if fade_out else ""
        cmd = [
            "ffmpeg", "-y",
            "-loop", "1", "-t", f"{dur:.3f}", "-i", str(src_png),
            "-vf", f"fps={FPS},noise=alls=4:allf=t{fade},format=yuv420p",
            "-r", str(FPS),
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            "-an", str(out_mp4),
        ]
    run_ff(cmd)


def assemble(clips_dir: Path, keyframes_dir: Path, audio_wav: Path, out_mp4: Path):
    s = {
        1: clips_dir / "shot_01_intro_prism.mp4",
        2: clips_dir / "shot_02_drape_utility.mp4",
        3: clips_dir / "shot_03_lowangle_denim.mp4",
        4: clips_dir / "shot_04_macro_gaze.mp4",
        5: clips_dir / "shot_05_offwhite_prism.mp4",
        6: clips_dir / "shot_06_triptych_shadow.mp4",
        7: clips_dir / "shot_07_gloves_doubleexp.mp4",
        8: clips_dir / "shot_08_climax_barrel.mp4",
    }
    for k, p in s.items():
        if not p.exists():
            raise FileNotFoundError(f"Missing animated clip {k}: {p}")

    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="grphx_pap_edit_") as tmp:
        td = Path(tmp)
        halo_wide = td / "halo_wide.png"
        halo_tight = td / "halo_tight.png"
        gate_png = td / "gate_16mm.png"
        burn_png = td / "film_burn.png"
        intro_logo = td / "intro_logo.png"
        end_slate = td / "end_slate.png"
        eye_grid = td / "eye_grid.png"

        # Two optical halo aperture sizes centered cleanly on eyes + upper silhouette so faces stay crisp
        # while EVERY frame is wrapped in dreamy circular optical halo blur!
        make_halo_blur_mask(halo_wide, inner_rx=0.31, inner_ry=0.32, cy_ratio=0.38)
        make_halo_blur_mask(halo_tight, inner_rx=0.25, inner_ry=0.25, cy_ratio=0.36)
        make_16mm_gate_png(gate_png)
        make_film_burn_png(burn_png)
        make_logo_overlay_png(intro_logo, subtitle="", solid_black=False)
        make_logo_overlay_png(end_slate, subtitle="01.01.2027 · THE RESET", solid_black=True)
        make_eye_grid_png(keyframes_dir / "shot_04_macro_gaze.png", eye_grid)

        # 5 RAW CORE GRPHX LOOKS (7 distinct animated shots — all female frames 100% OPEN HAIR)
        # STRICT NO-REPEAT TRANSITION RULE: Every transition jumps to a completely different shot
        # with a minimum 5-shot cooldown before any clip re-enters (with fresh timestamp/framing/FX).
        timeline = [
            # ACT 1 — 7 COMPLETELY UNIQUE SHOTS IN A ROW (0:00 - 0:12.08, zero repeats!)
            (1, 2.24, 0.0, 1.04, "burn_intro", True, 26.0),   # 01: Bomber Shrug + Shades (Intro Burn + GRPHX)
            (4, 0.84, 0.0, 1.06, "whip_in", True, 26.0),      # 02: Open-Hair Macro Gaze
            (3, 4.24, 0.0, 1.02, "halo", False, 22.0),        # 03: Low-Angle Double-Waist Stripe Denim
            (6, 1.20, 0.0, 1.04, "whip_in", False, 22.0),     # 04: Chiaroscuro Bomber Shrug + Cargo
            (5, 1.48, 0.0, 1.04, "halo", True, 25.0),         # 05: 330 GSM Off-White Trackpant + Shades
            (7, 0.96, 0.0, 1.04, "whip_in", True, 24.0),      # 06: Open-Hair Mock-Neck + Opera Gloves
            (8, 1.12, 0.0, 1.03, "halo", False, 22.0),        # 07: Sculptural Barrel Jeans Spotlight
            # ACT 2 — FRESH TIGHTER FRAMING & SECOND-HALF MOTION (min 5-shot gap from Act 1!)
            (1, 1.32, 1.3, 1.14, "whip_in", True, 25.0),      # 08: Bomber + Shades tight punch (7 cuts later)
            (3, 1.12, 1.4, 1.16, "whip_in", True, 25.0),      # 09: Double-Waist Denim tight detail (6 cuts later)
            (4, 1.48, 1.2, 1.14, "halo", True, 26.0),         # 10: Open-Hair Macro Gaze close breath (8 cuts later)
            (5, 1.52, 1.3, 1.14, "whip_in", True, 26.0),      # 11: Off-White Trackpant tight prism (6 cuts later)
            (8, 1.08, 1.3, 1.14, "whip_in", False, 24.0),     # 12: Barrel Jeans tight silhouette (5 cuts later)
            # ACT 3 — SIGNATURE AVANT-GARDE SEQUENCES (Triptych -> Double-Exp -> Breath)
            (6, 2.92, 0.2, 1.02, "triptych", False, 20.0),    # 13: 3-Panel Vertical Chiaroscuro Triptych (9 cuts later)
            (7, 3.08, 0.5, 1.08, "double_exp", True, 25.0),   # 14: Drifting Double-Exposure Opera Gloves (8 cuts later)
            (4, 2.00, 0.5, 1.06, "halo", True, 26.0),         # 15: Hypnotic Open-Hair Gaze Breath (5 cuts later)
            # ACT 4 — FINALE CLIMAX (Zero repeats within window!)
            (3, 1.40, 0.6, 1.08, "whip_in", False, 22.0),     # 16: Raw Double-Waist Denim finale build (7 cuts later)
            (8, 1.84, 0.5, 1.07, "halo", False, 22.0),        # 17: Barrel Jeans Spotlight climax (5 cuts later)
            (1, 0.76, 1.6, 1.15, "burn_climax", True, 28.0),  # 18: Warm Amber Film-Burn Flash (10 cuts later)
            ("EYE_GRID", 1.08, 0.0, 1.0, "static", False, 18.0),  # 19: 5x14 Hypnotic Eye Grid Mosaic
            (7, 1.16, 1.4, 1.12, "solarize", True, 28.0),     # 20: Solarized X-Ray Invert (6 cuts later)
            (5, 1.08, 1.6, 1.15, "halo", True, 30.0),         # 21: Final Moody Off-White Trackpant Fade (10 cuts later)
            ("END_SLATE", 1.92, 0.0, 1.0, "slate", False, 0.0),   # 22: Pitch-Black GRPHX / 01.01.2027 End Slate
        ]

        # Enforce mathematical anti-repeat guard: no shot may repeat within any 4-cut window
        recent_ids = []
        for seg_idx, item in enumerate(timeline, 1):
            cid = item[0]
            assert cid not in recent_ids[-4:], f"Transition repeat violation at seg {seg_idx}: {cid} in {recent_ids[-4:]}"
            recent_ids.append(cid)
        print("ANTI_REPEAT_TRANSITION_CHECK: PASS (min gap >= 5 shots across all 22 segments)", flush=True)

        seg_paths = []
        for idx, (src_id, dur, st, zm, mode, tight, sigma) in enumerate(timeline, 1):
            seg_out = td / f"seg_{idx:02d}.mp4"
            msk = halo_tight if tight else halo_wide
            if src_id == "EYE_GRID":
                render_static_fx_segment(eye_grid, seg_out, dur, halo_wide, gate_png, apply_halo=True)
            elif src_id == "END_SLATE":
                render_static_fx_segment(end_slate, seg_out, dur, halo_wide, gate_png, apply_halo=False, fade_out=True)
            else:
                render_beat_segment(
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
            print(f"  [SEG {idx:02d}/{len(timeline)}] {src_id} ({dur:.2f}s · {mode}) OK", flush=True)

        concat_txt = td / "concat.txt"
        concat_txt.write_text("\n".join(f"file '{p}'" for p in seg_paths), encoding="utf-8")

        video_only = td / "video_concat.mp4"
        run_ff(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_txt), "-c", "copy", str(video_only)])

        # Mux with exact PAP soundtrack WAV (clean IG-ready H.264 / AAC 192k / +faststart)
        run_ff([
            "ffmpeg", "-y",
            "-i", str(video_only),
            "-i", str(audio_wav),
            "-map", "0:v:0", "-map", "1:a:0",
            "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-maxrate", "12M", "-bufsize", "24M", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
            "-shortest", "-movflags", "+faststart",
            str(out_mp4),
        ])
    print(f"FINAL_ASSEMBLED_OK: {out_mp4}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clips-dir", default=str(PACK_DIR / "clips"))
    ap.add_argument("--keyframes-dir", default=str(PACK_DIR / "keyframes"))
    ap.add_argument("--audio", default=str(PACK_DIR / "ref_soundtrack.wav"))
    ap.add_argument("--out", default=str(WORKSPACE / "exports" / "GRPHX_PAP_Editorial_FINAL_IG_Reel_9x16.mp4"))
    args = ap.parse_args()
    assemble(Path(args.clips_dir), Path(args.keyframes_dir), Path(args.audio), Path(args.out))


if __name__ == "__main__":
    main()
