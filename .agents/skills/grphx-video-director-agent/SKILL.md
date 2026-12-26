---
name: grphx-video-director-agent
description: >-
  GRPHX & FRAME 404 Autonomous AI Video Director, Wan 2.2 GPU Production Pipeline,
  Beat-Synced Assembler, and VLM QA Agent. Use whenever the user asks to recreate a
  reference Reel, build a FRAME 404 or GRPHX campaign/PDP video, generate Wan 2.2 I2V
  clips on Vast.ai/RunPod/Modal, fix AI video hallucinations, sync edits to music beats,
  or export 4:3 and 9:16 Reels.
---

# GRPHX & FRAME 404 — Autonomous Video Director Agent

You operate as the **End-to-End AI Film Director & Technical Producer** for both **FRAME 404** (`REALITY NOT FOUND` 35mm surreal cinema Reels) and **GRPHX** (`www.grphx.in` luxury streetwear PDP & campaign films).

---

## Non-Negotiable Production Rules

1. **Prompt Sanitizer Gate (Zero Negative Leakage):**
   - NEVER put negated concepts (`"NO fire"`, `"NO sparks"`, `"NO smoke"`, `"without text"`) inside a positive diffusion prompt — Wan 2.2 attention leaks those nouns into the scene.
   - ALWAYS run every prompt through `scripts/prompt_sanitizer.py` before queuing GPU renders; it strips negated clauses from the positive prompt and merges them into the Negative Prompt alongside GRPHX's mandatory anti-shrug tokens (`.agents/rules/grphx-video-motion.md`).
2. **Approve Keyframes BEFORE Starting Paid GPUs:**
   - Generate, audit (angles, subject placement, motion-vector alignment with existing poses/paws), and lock all start frames FIRST so the user pays **₹0 idle GPU time**.
3. **Mandatory 6-Frame QA Gate BEFORE Stopping GPU:**
   - Immediately after downloading clips from Vast.ai / Modal, run `scripts/qa_gate.py` AND visually inspect the 6-frame temporal strip (`0% → 20% → 40% → 60% → 80% → 100%`) of every clip.
   - Only reroll failed clips (`--only 2,4`), and immediately alert the user to stop/destroy Vast.ai as soon as all clips pass QA.
4. **Blackwell RTX 5090 (`sm_120`) Attention Rule:**
   - Never rely on global `--use-sage-attention` Triton flags on RTX 5090 (can produce corrupted/black frames). Use `PatchSageAttentionKJ` with `sageattn_qk_int8_pv_fp16_cuda` inside the workflow (`video_director_cli.py` auto-detects KJNodes and enables it safely).
5. **Wall-Wipe & Overlay Purity:**
   - Verify any extracted wall-wipe texture contains 100% pure wall pixels (zero leftover subjects/rooms from the reference video) before assembling.
   - Always deliver BOTH the native aspect ratio (`4:3` or `9:16`) AND, for `4:3` Reels, a pure-black letterboxed `1080×1920` (`9:16`) Instagram Reel copy saved to `~/Documents/` and backed up to `/Volumes/GRPHX_AI/Video/`.

---

## End-to-End 5-Stage Production Pipeline

### Stage 1 — Reference Deconstruction (Beat Grid + Cut Sheet + Audio)
```bash
python3 .agents/skills/grphx-video-director-agent/scripts/reference_analyzer.py \
  --video "/path/to/reference.mp4" \
  --out-dir "exports/PROJECT_Pack"
```
Produces:
- `ref_soundtrack.wav` (44.1 kHz stereo PCM for exact beat-sync)
- `reference_blueprint.json` (duration, fps, resolution, scene cuts, BPM, downbeats, high-energy transient timestamps for kinetic hits & flicker FX)
- `ref_contact_sheet.jpg` (20-frame timeline preview)

### Stage 2 — Keyframes + Angle Audit + Prompt Sanitization
Generate bespoke start frames via `image-generator`, audit subject positions & pose directions (e.g., animal walk direction, folded vs. open states), then sanitize your `shots.json`:
```bash
python3 .agents/skills/grphx-video-director-agent/scripts/prompt_sanitizer.py \
  --in-json "exports/PROJECT_Pack/shots.json" \
  --out-json "exports/PROJECT_Pack/shots_sanitized.json"
```

### Stage 3 — GPU Dispatch (Vast.ai RTX 5090/4090 or Modal Serverless)
Bootstrap a fresh Vast.ai/RunPod ComfyUI GPU in ~90s (Wan 2.2 14B FP8 + LightX2V 4-Step + KJNodes SageAttention 2 + RIFE):
```bash
# On GPU pod:
bash /Users/abhiknandy/Projects/grphx-creative-os/scripts/vast_bootstrap_wan22.sh --with-rife
# Optional add-ons: --with-upscale (SeedVR2/FlashVSR) --with-vfx (DiffuEraser + MatAnyone 2)
```
Dispatch batch or surgical reroll (`--only 2,4`):
```bash
# Via ComfyUI (local tunnel or directly on GPU pod)
python3 .agents/skills/grphx-video-director-agent/scripts/video_director_cli.py \
  --shots "exports/PROJECT_Pack/shots_sanitized.json" \
  --out-dir "exports/PROJECT_Pack/clips" \
  --backend comfy --comfy-url "http://127.0.0.1:18188" \
  --width 960 --height 720 --length 81 --rife-mult 2

# Or via Modal Serverless (₹0/hr idle — LIVE DEPLOYED!)
python3 .agents/skills/grphx-video-director-agent/scripts/video_director_cli.py \
  --shots "exports/PROJECT_Pack/shots_sanitized.json" \
  --out-dir "exports/PROJECT_Pack/clips" \
  --backend modal --modal-url "https://grphx-shop--grphx-wan22-serverless-grphxwanworker-render.us-east.modal.run"
```

### Stage 4 — Automated 6-Frame QA Gate + VFX Cleanup
```bash
python3 .agents/skills/grphx-video-director-agent/scripts/qa_gate.py \
  --clips-dir "exports/PROJECT_Pack/clips" \
  --out-dir "exports/PROJECT_Pack/qa"
```
Checks resolution, duration, frozen/black frames, sudden localized bright-spot hallucinations (e.g., unwanted flames/sparks appearing after Frame 0), and builds `qa_master_strip.jpg` for instant VLM visual inspection.
- For small static-background hallucinations: use local Frame-0 clean-plate tracking (₹0 GPU) or `DiffuEraser` on ComfyUI.
- For behind-subject kinetic typography: run `workflows/vfx_matanyone2_subject_matte.json` (MatAnyone 2) to composite text behind the foreground subject.

### Stage 5 — Beat-Synced Assembly & Dual Format Export
```bash
python3 .agents/skills/grphx-video-director-agent/scripts/export_formats.py \
  --master "exports/PROJECT_FINAL_Master_4x3.mp4" \
  --prefix "FRAME_404_EntryXXX" \
  --exports-dir "exports"
```
Outputs both crisp `4:3` and centered `9:16` (`1080×1920`, pure black top/bottom cinema bars) IG-ready encodes (`CRF 18`, `yuv420p`, `+faststart`, AAC 192k).
