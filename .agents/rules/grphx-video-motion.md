---
description: Permanent GRPHX PDP & lookbook video motion rules — natural model posture, no shoulder lifting, camera-driven editorial movement, and mandatory 1-product pilot QA before batch renders.
trigger: model_decision
---

# GRPHX — Video & Lookbook Motion Rules (Permanent)

Apply these rules for EVERY product video, PDP lookbook film, and motion prompt in `GRPHX-Website`:

## 1. Model Movement Rules (Non-Negotiable)
- **NEVER lift, shrug, bob, rotate, or hike the model's shoulders** (`shoulders raising`, `shoulder shrug`, `shrugging`, `hunched shoulders`, `shoulder rotation`, `arms snapping up` must ALWAYS be in negative prompts and avoided in positive prompts). Always run a zoomed shoulder-reference-line check across every beat and **drop any beat where the shoulders visibly shift, bob, or rotate** before showing or shipping!
- **NEVER animate rigid symmetrical 360° turntable A-poses** with large body movements. Stiff A-poses cause robotic statue-freeze, sudden arms snapping to hips, or unnatural sideways leg kicks.
- **Keep model movement minimal, grounded, and natural:**
  - Model stays calm and poised with only **slight, organic human micro-movement** (relaxed breathing, gentle natural hair drift, calm soft eye contact / tiny chin settle, natural fabric drape).
  - Arms and hands must stay naturally relaxed and grounded — **never abruptly jumping to hips**, never waving or fidgeting.
  - Legs/feet stay grounded (or complete a single calm stride ONLY if the starting keyframe is already mid-step) — **never kicking sideways or hopping**.
  - On close-up detail shots (`Cut 02`), never cause ping-pong / back-and-forth rubber turning.

## 2. Camera-Driven Editorial Motion (Preferred)
- **Drive visual energy through smooth cinema camera movement rather than forcing big AI body gymnastics:**
  - Slow, steady dolly push-in or subtle pull-back.
  - Smooth vertical pedestal glide / tilt across key garment details (waistband → pleats → cargo pockets → hem; or collar → straps/rib → cropped hem).
  - Gentle orbital studio arc around a calm, poised model.
- Always match exact camera & pacing choreography to the user's approved brand video references *(to be updated as new references are added below)*.

## 3. Mandatory Pilot-First & Explicit Approval Gate (Non-Negotiable)
- **NEVER add, wire, or push ANY video to the live Shopify website without explicit user approval on the rendered video first.** Always share the local MP4 / preview with the user and wait for explicit approval before editing theme templates or pushing to Shopify.
- **Never batch-render an entire collection (e.g., 8 colourways / 32 clips) before validating motion quality on 1 pilot product first.**
- Always extract a **6-frame temporal motion strip (`0% → 20% → 40% → 60% → 80% → 100%`)** of the rendered pilot clips — never rely solely on static start/end frames, which can hide mid-clip rubber bounces, leg kicks, or shoulder shrugs.
- Get explicit user approval on the pilot MP4 before batch-rendering the rest.

## 4. Approved Brand Video References (Trained Cinematography Spec)

All three approved references share **relaxed dropped shoulders, zero frantic body gymnastics, grounded contrapposto poses, soft high-key studio lighting, and framing/camera-driven visual energy**:

1. **Ref #1 — Editorial Studio Test Shoot (`https://in.pinterest.com/pin/1137933030870672879/`, 7s):**
   - Relaxed held poses with **completely dropped shoulders** (hands casually at waistband / tucked behind back / calm over-shoulder glance).
   - Rhythmic hard cuts (`~0.8–1.3s`) with **stepped tighter framing** (3/4 body → chest/shoulder close-up) rather than continuous big body morphs.
2. **Ref #2 — Bershka `4:5` E-Commerce Lookbook (`https://in.pinterest.com/pin/954059502312157339/`, 9s, `842×1080`):**
   - **Core GRPHX PDP Template:** ~8 crisp **`0.9–1.3s` micro-motion beats** on a bright neutral cyclorama.
   - **0:00–0:05 (Full Silhouette Arc):** Front contrapposto (relaxed hand in pocket / loose arms) → Back-left 3/4 → Pure Back → Back 3/4 → Side Over-Shoulder Look-Back → Front.
   - **0:06–0:09 (Progressive Axial Punch-In):** Camera steps progressively closer (**Full Body → Ankle-Up → Mid-Thigh → Hips-to-Collarbone/Waist Detail**) while the model stays poised with minimal natural breathing & gaze.
3. **Ref #3 — Clean Studio Contrapposto Walk (`https://in.pinterest.com/pin/954059502311957955/`, 8s, `842×1080`):**
   - Relaxed **contrapposto weight-shift stance** (one foot slightly forward/angled out, one hand casually at pocket, shoulders 100% dropped) before a smooth, unhurried forward walk with minimal arm swing.

## 5. Mandatory GRPHX PDP Video Execution Formula (Enforced)
- **Clip Length Limit (Prevents AI Drift):** Keep each Wan 2.2 I2V beat short (**33–41 frames / `1.0–1.5s` final trim**) instead of long `65–81` frame clips where models invent robotic arm snaps, shoulder shrugs, or leg kicks.
- **Starting Keyframe Rule:** Always start from **relaxed contrapposto / natural editorial poses** (hands casually near pockets/waistband or relaxed asymmetrically, shoulders dropped) — NEVER stiff symmetrical 360° A-poses.
- **Camera-Driven Motion:** Combine **minimal poised model micro-motion** (breathing, soft hair sway, subtle gaze/weight settle, dropped shoulders) with **progressive punch-in cuts & smooth cinema dolly/pedestal glides** (via subtle FFmpeg/camera motion + calm I2V).
- **Mandatory Negative Prompt Tokens (Always Include):**
  `raised shoulders, shrugging shoulders, shoulder lift, hunched shoulders, arms jumping to hips, robotic hands on hips, sideways leg kick, hopping, ping-pong bouncing turn, fidgeting, stiff mannequin, morphing garment, invented logo`

