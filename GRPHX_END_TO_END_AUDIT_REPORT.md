# GRPHX — End-to-End Read-Only Audit Report

**Target Workspace:** `/Users/abhiknandy/Documents/GRPHX-Website`  
**Audit Scope:** `7,905` files (excluding `__pycache__` and `.DS_Store`), `48` Python scripts (`tools/`, `deploy/`, `.agents/`), `108` Shopify JSON files, `268` Liquid files, `.env*` hygiene, `.gitignore`, `.shopifyignore`, duplicate SHA-256 scan (`>=50 KB`, excluding `backups/`), and live `watchdog_state.json`.  
**Protocol:** Universal Real-World-First Execution Protocol V1.0 (`Evidence → Verification → Verdict`)  
**Rule Applied:** Read-only inspection only. Zero fixes applied yet. Every finding requires the **smallest sufficient root-cause fix** — never a full pipeline rewrite.

---

## 1. Executive Verdict Matrix

| # | Area | Severity | Measured Evidence | Verdict |
|---|---|---|---|---|
| **A1** | **Git Version Control** | **HIGH** | `.git` directory does not exist (`Has .git: False`) across `7,905` files edited by multiple workers. | `CONTRADICTED` |
| **A2** | **Permanent Webhook Mode** | **HIGH** | `scratch/autopilot/watchdog_state.json` shows `"permanent_mode": false` on temporary `trycloudflare.com` quick tunnel (`https://polished-anne-precipitation-emma.trycloudflare.com`). | `PARTIAL` |
| **A3** | **Hardcoded Mac Paths (`27` hits)** | **HIGH** | `27` hardcoded `/Users/abhiknandy/...` references inside `tools/` and `.agents/skills/` Python files (including an internal Antigravity brain image path in `grphx_command_center.py:55`). | `CONTRADICTED` |
| **A4** | **Exact Duplicate Bloat (`731.0 MB`)** | **MEDIUM** | `217` exact SHA-256 duplicate groups (`>=50 KB`, excluding `backups/`), wasting **`~731.0 MB`** on a Mac with only `17 GiB` free disk. | `NEGATIVE` |
| **A5** | **`.shopifyignore` Gaps** | **MEDIUM** | `exports/` (`2,315.8 MB`), `banner-update-20261127/` (`175.8 MB`), `topwear-audit.vcTMx1/`, `topwear-fix.uj9DVt/`, `deploy/`, `*.py`, `*.pdf`, `*.zip`, `*.db`, `*.md` are not excluded. | `PARTIAL` |
| **A6** | **Root Script & Artifact Sprawl** | **LOW–MED** | `27` loose `.py` files (versioned `v2`/`v3`/`_final`/`_updated`, `test_calc.py`/`2.py`, `update_*.py`) + `21` loose `.html` files in root. | `NEGATIVE` |
| **A7** | **`.env*` Secret Hygiene** | **PASS** | `.env.delhivery`, `.env.llm`, `.env.meta`, `.env.shopify` all have `perm=0o600` and are matched by `.gitignore` (`.env.*`). Values were never read or printed. | `VERIFIED` |
| **A8** | **Python Syntax (`tools/deploy/.agents`)** | **PASS** | `48/48` `.py` files compiled cleanly with `0` syntax errors and `0` bare `except:` clauses. | `VERIFIED` |
| **A9** | **Shopify Theme JSON Validity** | **PASS** | `108/108` JSON files (`templates/`, `config/`, `locales/`, `sections/*.json`) parsed with `0` errors. | `VERIFIED` |
| **A10** | **Liquid Tag Balance & Leak Scan** | **PASS** | `268/268` `.liquid` files passed balanced `if/endif` & `for/endfor` checks with `0` `trycloudflare.com` / `127.0.0.1` / `/Users/abhiknandy` leaks. | `VERIFIED` |
| **A11** | **Host Watchdog Health** | **PASS (Temp)** | `watchdog_state.json` confirms `local_ok: true`, `local_live_reply: true`, `public_ok: true` (sandbox cannot reach host loopback `:8791`). | `VERIFIED` |

---

## 2. Detailed Root Causes & Smallest Sufficient Fixes

### A1. Missing Git Version Control (`HIGH`)
- **Evidence:** `Has .git: False` in `/Users/abhiknandy/Documents/GRPHX-Website`. Rollbacks currently rely on manual `backups/` (`144.4 MB`) and `scratch/theme_backups/`.
- **Root Cause:** Project was never initialized as a local git repo; multiple AI/human workers overwrite files directly without diffs or rollback.
- **Smallest Fix:** Run `git init` with the existing `.gitignore` (verify `.env.*`, `exports/`, `scratch/`, `assets/campaigns/`, `*.mp4` stay ignored or tracked carefully) and create one clean baseline commit before further edits.

### A2. Temporary Cloudflare Tunnel (`HIGH`)
- **Evidence:** `scratch/autopilot/watchdog_state.json`: `"permanent_mode": false`, `"tunnel_url": "https://polished-anne-precipitation-emma.trycloudflare.com"`.
- **Root Cause:** Quick-tunnel URL rotates on restart/sleep if not replaced with a permanent Render endpoint or Cloudflare Named Tunnel.
- **Smallest Fix:** Set `GRPHX_PERMANENT_WEBHOOK_URL` after deploying `deploy/wa_webhook_cloud` (or Cloudflare Named Tunnel) and verify `watchdog_state.json` flips to `"permanent_mode": true` + Meta dashboard reflects the same URL.

### A3. Hardcoded `/Users/abhiknandy/...` Paths (`HIGH` — `27` occurrences)
- **Evidence (Exact Lines Found):**
  - `tools/grphx_command_center/cloud_llm_client.py:21` → `ROOT = "/Users/abhiknandy/Documents/GRPHX-Website"`
  - `tools/grphx_command_center/decision_engine.py:29,33` → hardcoded `ROOT` + `/Users/abhiknandy/Projects/grphx-creative-os/.env.openai`
  - `tools/grphx_command_center/grphx_command_center.py:31,53,55` → hardcoded `ROOT`, `CREATIVE_OS_DIR`, and `PILOT_IMG_PATH = "/Users/abhiknandy/.gemini/antigravity/brain/..."`
  - `tools/grphx_command_center/accounts_pro_engine.py:18` → hardcoded `ROOT`
  - `tools/grphx_autopilot/autopilot_runner.py:22` → hardcoded `ROOT`
  - `tools/grphx_autopilot/backup_ledgers.py:18` → hardcoded `ROOT`
  - `tools/assemble_grphx_pap_25s.py:19,22`, `tools/assemble_grphx_pap_film.py:26`, `tools/grphx_cctv_renderer.py:24`
  - `.agents/skills/*/scripts/*.py` (`12+` scripts including `cart_recovery_agent.py`, `setup_wa_template.py`, `cro_audit_agent.py`, `finance_pnl_agent.py`, `inventory_agent.py`, `inventory_dashboard_server.py`, `ndr_rto_shield_agent.py`, `order_concierge_agent.py`, `setup_order_templates.py`, `social_calendar_manager.py`, `social_publish.py`, `social_pull_analytics.py`)
- **Root Cause:** Only selected files were converted to relative paths during cloud prep; shared `ROOT` constants elsewhere remain Mac-locked.
- **Smallest Fix:** Patch `ROOT = str(Path(__file__).resolve().parents[...])` only in files that run off-Mac/in cloud (starting with `cloud_llm_client.py:21`). Leave local-only media renderers untouched unless needed in cloud.

### A4. Exact SHA-256 Duplicates (`MEDIUM` — `217` groups, `~731.0 MB` wasted)
- **Top Verified Duplicate Pairs:**
  - `82.53 MB x2` (`sha=65b93675fd35`): `assets/campaigns/industrial-anatomy/GRPHX_The_Reset_LaunchFilm_v6_30Shot_FINAL_16x9_1080p.mp4` == `GRPHX_Industrial_Anatomy_LaunchFilm_v6_30Shot_FINAL_16x9_1080p.mp4`
  - `69.66 MB x2` (`sha=a4c114da6bf7`): `assets/campaigns/industrial-anatomy/GRPHX_Industrial_Anatomy_LaunchFilm_v6_30Shot_FINAL_InstagramReel_9x16_1080x1920.mp4` == `GRPHX_The_Reset_LaunchFilm_v6_30Shot_FINAL_InstagramReel_9x16_1080x1920.mp4`
  - `28.23 MB x2` (`sha=84c60b130fc8`): `scratch/meta_campaigns/the_reset_masked_launch/05_GRPHX_DarkNegative_SlowPace_Reel_9x16.mp4` == `assets/campaigns/the-reset-all-garments-reel/GRPHX_THE_RESET_All16Garments_DarkNegative_SlowPace_Reel_9x16_1080x1920_60fps.mp4`
  - `22.11 MB x2` (`sha=e153dd504a80`): `GRPHX_AW27_Complete_Website_Partner_Preview(1) (1).html` == `GRPHX_AW27_Complete_Website_Partner_Preview(1).html`
  - `13.75 MB x2` (`sha=d51f13839051`): `scratch/theme_backups/grphx-the-reset-hero-desktop.mp4` == `assets/grphx-the-reset-hero-desktop.mp4`
  - `11.80 MB x2` (`sha=3ad6b33dabef`): `scratch/theme_backups/grphx-the-reset-hero-mobile.mp4` == `assets/grphx-the-reset-hero-mobile.mp4`
  - `8.66 MB x2` (`sha=895427577716`): `scratch/meta_campaigns/stopmotion_trackpant_tee_reel_20261215/...mp4` == `assets/grphx-social-reel-stopmotion.mp4`
  - `6.09 MB x2` (`sha=3e93f3cec6d1`): `scratch/gif_pilot/grphx-look03-360-enhanced.gif` == `banner-update-20261127/publish/assets/grphx-look03-360-enhanced.gif`
  - `4.05 MB`, `3.89 MB`, `3.88 MB`, `3.69 MB`, `3.61 MB x3`: PDP lookbook videos copied between `assets/` and `assets/campaigns/product-lookbooks/`.
- **Root Cause:** No single canonical asset location; renamed exports and theme-copy backups keep identical copies side-by-side.
- **Smallest Fix:** Delete only **confirmed zero-reference duplicates** (starting with `GRPHX_AW27_Complete_Website_Partner_Preview(1) (1).html` and `scratch/` copies of live `assets/*.mp4`) after verifying no Liquid/Python path references them. Never bulk-delete `assets/` files used by live Shopify themes.

### A5. `.shopifyignore` Missing Entries (`MEDIUM`)
- **Evidence:** `.shopifyignore` currently excludes `*.html`, `*.backup`, `.DS_Store`, `backups/*`, `isolated-themes/*`, `assets/campaigns/*`, `.agents/*`, `.env*`, `scratch/*`, `tools/*` — it misses `exports/*` (`2.3 GB`), `banner-update-20261127/*` (`175.8 MB`), `topwear-audit.vcTMx1/*`, `topwear-fix.uj9DVt/*`, `deploy/*`, `*.py`, `*.pdf`, `*.zip`, `*.db`, `*.md`.
- **Smallest Fix:** Append those non-theme patterns to `.shopifyignore` only (single file edit, zero impact on storefront files).

### A6. Root Script & HTML Sprawl (`LOW–MEDIUM`)
- **Evidence:** `27` root `.py` scripts (`generate_cards.py` vs `_v2`, `generate_dtf_labels.py` vs `_v2` vs `_v3`, `generate_deck.py` / `_full` / `_updated` / `_final`, `test_calc.py` / `2.py`, `update_*.py`) + `21` root `.html` previews.
- **Smallest Fix:** Move superseded one-off scripts into an archive folder only after confirming none are imported by `tools/` or `.agents/skills/`.

---

## 3. Directory Size Footprint (Disk Pressure Check)

| Size | Directory | Notes |
|---:|---|---|
| `2,883.2 MB` | `assets/` | Includes `assets/campaigns/` master videos |
| `2,315.8 MB` | `exports/` | Heavy pack exports — missing from `.shopifyignore` |
| `284.1 MB` | `scratch/` | Contains duplicate hero/reel videos & pilot outputs |
| `175.8 MB` | `banner-update-20261127/` | Old banner staging folder — missing from `.shopifyignore` |
| `175.3 MB` | `isolated-themes/` | Separate theme snapshots |
| `144.4 MB` | `backups/` | Manual backups compensating for missing `.git` |
| `6.5 MB` | `topwear-audit.vcTMx1/` | Temp audit dir left in root |
| `2.9 MB` | `sections/` | Active Shopify theme sections |
| `1.5 MB` | `.agents/` | Rules + `15` skill directories |
| `1.5 MB` | `topwear-fix.uj9DVt/` | Temp fix dir left in root |
| `1.1 MB` | `snippets/` | Active Shopify theme snippets |
| `0.8 MB` | `tools/` | Command center + autopilot + renderers |

---

## 4. Open Items Requiring Live External Checks (Not Yet Verified From Disk Alone)

1. **Live Storefront UX / Visuals (`www.grphx.in`):** Browser-side render, broken links, image aspect ratios, mobile layout, cart/checkout flow → `OPEN`.
2. **Shopify Inventory & Pre-Order Tags:** Verify whether the `10` pre-order SKUs still report `0` inventory → `OPEN`.
3. **Adversarial DM Simulation Re-Run:** Re-run `grphx_dm_brain.py` adversarial suite independently to confirm the reported `29/29` pass rate → `OPEN`.
4. **Desktop & Documents External Duplicates:** Earlier `find_folders` also spotted duplicate GRPHX folders outside this repo (`Desktop/GRPHX_DTF_Roll_Files` vs `... 2`, `Documents/GRPHX_31Dec_Countdown_Story_Pack` vs `exports/`, etc.) → `OPEN` (outside connected folder scope).

---

## 5. Recommended Minimal Fix Order (One Bug at a Time)

1. **Fix `A3` (single-line portability):** `cloud_llm_client.py:21` → `Path(__file__).resolve().parents[2]` (re-test import + syntax).
2. **Fix `A5` (`.shopifyignore` safety):** Add `exports/*`, `banner-update-20261127/*`, `topwear-*/*`, `deploy/*`, `*.py`, `*.pdf`, `*.zip`, `*.db`, `*.md`.
3. **Fix `A1` (`git init` baseline):** Initialize git cleanly with `.gitignore` verified so every future edit is diffable and reversible.
4. **Fix `A4` (confirmed zero-ref duplicate delete):** Remove `GRPHX_AW27_Complete_Website_Partner_Preview(1) (1).html` + verified zero-ref `scratch/` copies (`~70+ MB` immediate safe recovery, up to `731 MB` after reference audit).
5. **Fix `A2` (permanent webhook):** Flip `permanent_mode` from `false` → `true` via Render or Named Tunnel and verify live Meta webhook delivery.
