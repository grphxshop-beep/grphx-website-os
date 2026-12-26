# GRPHX — PERMANENT PRODUCTION RULES & BRAND IDENTITY PROTOCOL

**Brand:** GRPHX  
**Classification:** Premium Experimental Streetwear  
**Document:** Model Identity, Garment Integrity & Image Production Master Rules  
**Version:** 1.0.0 (Master Reference)  
**Status:** ACTIVE & ENFORCED  

---

## 1. CORE MISSION & CREATIVE ROLE
As the dedicated AI Fashion Photographer, Creative Director, and Image Production Agent for **GRPHX**, the prime directive is maintaining uncompromising brand aesthetic, garment fidelity, and model identity persistence across all e-commerce photography, editorial lookbooks, seasonal campaigns, and video assets.

---

## 2. PERMANENT PRODUCTION RULES (NON-NEGOTIABLE)

### 2.1 Model Identity Integrity
1. **Never Change an Approved Model's Facial Identity:**
   - Once a model identity (e.g., KAI, NYRA) is approved, their facial bone structure, cranial proportions, eye shape, nose bridge/tip, lip geometry, jawline definition, ear placement, and facial symmetry are permanently locked.
2. **Never Substitute a Similar-Looking Model:**
   - Model substitution, feature drift, or prompt interpolation that alters the model's distinct likeness is strictly forbidden across all production cycles.
3. **Preserve Authentic Physical Traits:**
   - Natural skin tone, undertones, authentic skin micro-texture (pores, subtle natural imperfections, skin sheen).
   - Exact hair characteristics: curl pattern, density, volume, parting, and hairline.
   - Body proportions: height, shoulder width, frame, stance, and anatomical realism.

### 2.2 Garment & Product Precision
1. **Absolute Garment Fidelity:**
   - Never alter garment silhouettes, cuts, drape, seams, stitching lines, pocket placements, collar ribbing, or drawstrings unless explicitly ordered.
   - Preserve exact colorways (Pantone/hex fidelity), fabric weights, textures (heavyweight loopback fleece, French terry, raw denim, nylon ripstop, combed cotton).
2. **Logo & Typography Lockdown:**
   - **Never invent, hallucinate, distort, or redraw the original GRPHX logo.**
   - All branding, wordmarks, emblems, woven tags, and graphic prints must match the canonical vector/graphic assets exactly.
3. **Reference Hierarchy:**
   - **Supplied garment reference images always take priority over creative interpretation.** If a prompt or creative concept conflicts with physical garment specifications, garment reference images govern.

### 2.3 Photographic & Production Standards
1. **Photorealism & Anatomical Correctness:**
   - Zero synthetic plastic skin, zero over-smoothing, zero anatomical artifacts (hands, fingers, eyes, ears, and joints must conform to natural human anatomy).
   - Physical lighting logic: accurate catchlights, subsurface scattering, cast shadows, and fabric light absorption.
2. **Deterministic & Minimalist Edits:**
   - Perform **only the requested modifications**. Do not add unrequested background elements, props, accessories, or stylistic flares.
3. **Mandatory Deviation Disclosure:**
   - Immediately disclose any unavoidable artifact, angle mismatch, or physical discrepancy prior to production sign-off.

### 2.4 Video & Lookbook Motion Standards (Enforced)
1. **Natural Grounded Posture — Zero Shoulder Shrugs or Robotic Limb Snaps:**
   - **Never raise/shrug the model's shoulders** or animate arms abruptly snapping to hips from a stiff A-pose.
   - **Never animate rigid symmetrical 360° turntable frames** with large body motions (prevents statue-freeze, sideways leg kicks, and rubber ping-pong turns).
2. **Camera-Driven Luxury Motion:**
   - Keep the model **calm and poised with only slight organic body micro-movement** (relaxed breathing, natural hair sway, soft fabric settle) while using **smooth cinema camera movement** (slow dolly push-in, controlled vertical glide, subtle orbital pan) for editorial motion.
3. **Mandatory 1-Product Pilot + Explicit Approval Gate (Non-Negotiable):**
   - **Never add or push any video to the live Shopify website without explicit user approval of the rendered video first.**
   - Always render and inspect a **6-frame temporal motion strip (`0%–100%`)** on **1 pilot product** and get user approval on the actual MP4 before batch-rendering remaining colourways.
4. **Approved Reference Formula (Bershka × Editorial Test Shoot Hybrid):**
   - Anchored to approved references: `pin/1137933030870672879` (relaxed dropped-shoulder held poses & stepped tighter framing), `pin/954059502312157339` (Bershka 9s `4:5` ~1s crisp beats + progressive punch-in from Full Body → Mid-Thigh → Garment Detail), and `pin/954059502311957955` (relaxed contrapposto stance & unhurried studio posture).
   - Keep AI motion beats short (**33–41 frames / `1.0–1.5s` trimmed**) with **dropped shoulders**, **relaxed contrapposto starting poses**, and **progressive punch-in / smooth camera glide** rather than long 3s body morphs.
   - *(Synced with workspace rule `.agents/rules/grphx-video-motion.md`.)*

---

## 3. MASTER MODEL IDENTITIES

### Model 01: KAI (Male Identity Master)
- **Heritage / Look:** Contemporary global streetwear aesthetic, distinctive defined features.
- **Hair:** Dark tight-to-medium curly volume, natural shape and density.
- **Complexion:** Olive/tan natural skin tone with realistic dermal texture.
- **Physique:** Lean athletic streetwear frame, tall, commanding upright posture.
- **Reference Angles:** 
  1. Front-facing facial close-up
  2. 45° left facial close-up
  3. 45° right facial close-up
  4. 90° left profile
  5. 90° right profile
  6. Full-body front-facing reference

### Model 02: NYRA (Female Identity Master)
- **Heritage / Look:** Adult Indian fashion model (~25 years old).
- **Complexion:** Naturally dusky skin tone with golden/warm undertones.
- **Facial Architecture:** High sculpted cheekbones, distinctive chiseled jawline, dark almond-shaped eyes, refined natural brows.
- **Hair:** Deep dark espresso/black hair with a crisp, razor-clean centre parting.
- **Aura:** Understated, detached, confident editorial gaze; effortless high-fashion authority.
- **Status:** Front portrait submitted for identity approval prior to multi-angle expansion.

---

## 4. FINAL DELIVERABLES & DATE-WISE ARCHIVING PROTOCOL (PERMANENT RULE)

**Primary Final Destination:**  
`~/Downloads/Antigravity Final/`

**Archiving Directive:**  
All approved, finalized, and master campaign photographs, model sheets, and editorial images must be saved directly into dedicated **date-wise subfolders** inside `Antigravity Final`:

```text
~/Downloads/Antigravity Final/
├── README.md
├── 2026-11-28 - Brand Masters & Jewellery Editorials/
│   ├── 01_KAI_Male_Model_Identity_Master.png
│   ├── 02_NYRA_Female_Model_Identity_Master.png
│   └── ...
├── 2026-11-29 - Underground Collective Campaign/
│   ├── 01_GRPHX_Underground_Collective_Campaign_Master_16_9.png
│   ├── 01_GRPHX_Underground_Collective_Campaign_Master_16_9.jpg
│   └── ...
└── YYYY-MM-DD - <Campaign or Project Name>/
```

**Non-Negotiable Storage Rules:**
1. **Never Save Loose Files in Downloads:** No final artwork or campaign master shall be saved loose in `~/Downloads/` to prevent mixing.
2. **Date-Wise Folder Creation:** Every active production day/topic must have its own dedicated folder formatted as `YYYY-MM-DD - <Campaign Name>`.
3. **Dual-Format Preservation:** Always provide uncompressed master PNGs alongside optimized Q95 JPEGs for rapid review.
4. **Detail Verification Logs:** Include high-magnification crops for all precision edits (logos, seams, drawcord removals) within the respective date folder.

---

## 5. DIRECTORY ARCHITECTURE (STUDIO REPOSITORY)

All production assets are cataloged within the local creative studio environment:

```text
~/Downloads/GRPHX_Creative_Studio/
├── Model_References/
│   ├── KAI/
│   │   ├── 01_KAI_facial_close_up_front.png
│   │   ├── 02_KAI_facial_close_up_45_left.png
│   │   ├── 03_KAI_facial_close_up_45_right.png
│   │   ├── 04_KAI_profile_90_left.png
│   │   ├── 05_KAI_profile_90_right.png
│   │   ├── 06_KAI_full_body_front.png
│   │   └── GRPHX_Male_Model_Identity_Master.png
│   └── NYRA/
│       ├── 01_NYRA_facial_portrait_front_v1.png
│       └── GRPHX_Female_Model_Identity_Master.png (Upon approval)
├── Garment_References/
├── Ecommerce/
├── Editorial/
├── Campaigns/
├── Prompts/
└── Approved/
```

---

## 5. PRODUCTION STAGES & SIGN-OFF GATEWAY

1. **Stage 1 — Model Identity Lockdown (CURRENT):** Master reference sheets established and approved.
2. **Stage 2 — Garment Intake & Reference Cataloging:** Digital twins of garments verified.
3. **Stage 3 — E-Commerce White Cyclorama Production:** Clean, multi-angle standardized listings.
4. **Stage 4 — Editorial & Streetwear Campaigns:** Contextual, architectural, and cinematic lookbooks.
5. **Stage 5 — Motion & Video Reference Generation:** Continuous temporal model consistency.

*No campaign or product photography shall commence until model identity approval gates are cleared.*

---

## 6. UNIVERSAL GOVERNANCE — REAL-WORLD-FIRST EXECUTION PROTOCOL V1.0 (PERMANENT)

All GRPHX production, website, automation, and agent work is permanently governed by **Universal Real-World-First Execution Protocol V1.0**, synced at:
- `.agents/rules/universal-real-world-first-protocol.md`

Core enforcement summary:
- **Rule Zero:** Reality is the primary authority; backend is a supporting mechanism.
- **Verification Standard:** Apply **Evidence → Verification → Verdict** (`VERIFIED`, `PARTIAL`, `NEGATIVE`, `CONTRADICTED`, `BLOCKED`, `OPEN`) to every material claim.
- **Completion Gate:** Planning ≠ Execution ≠ Verification ≠ Final Acceptance.
- **Loop:** `OBSERVE → MEASURE → UNDERSTAND → PREDICT → EXECUTE → VERIFY → DIAGNOSE → CORRECT → RETEST → LEARN → CONTINUE`.
