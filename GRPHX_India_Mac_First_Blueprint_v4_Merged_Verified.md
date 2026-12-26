# GRPHX™ India Mac-First Blueprint — v4 Merged & Code-Verified Edition

**Version:** `v4.0-VERIFIED` | **Date:** `2026-12-26 IST` | **Governance:** `Universal Real-World-First Execution Protocol V1.0`  
**Status:** Layer-A Trust Kernel, P0.1–P0.5 Controls, P1.1–P1.4 Upgrades, and 12/12 Zero-Tolerance Rehearsal **IMPLEMENTED & VERIFIED IN LIVE CODE** (with exact remaining Owner-Gated items explicitly preserved as `OPEN`/`BLOCKED`).

---

## 1. Terminology & Scope Clarifications (Audit Gaps Resolved)
- **FIA (Founder Intelligence Agent):** Explicitly defined as GRPHX's isolated founder-only analysis & operations intelligence (`tools/grphx_sovereign_ai/grphx_sovereign_agent.py`, `caller_role="FOUNDER"`). Customer-facing workers NEVER share FIA tools or founder permissions.
- **Verified Live Facts vs. Versioned Configuration:** All mutable commercial values (COD threshold `₹1,599`, 10% advance, 3% prepaid discount from `01.01.2027 8pm IST`, 5% VIP waitlist code from `7pm IST`, `₹100` pickup/restocking fee, 3-day defect waiver, 7-day size exchange, 48h in-stock dispatch, `3rd Jan 2027` RESET dispatch, and Architectural Utility 3-piece handles) are NO LONGER scattered hardcoded text — they live in ONE versioned registry:
  - **Policy Registry:** `tools/grphx_trust/india_policy.json` (`policy_version: 2026.12.26-IN-v1`) + `tools/grphx_trust/grphx_policy_registry.py` (exact `decimal.Decimal` money math + `zoneinfo.ZoneInfo("Asia/Kolkata")`).
  - **Category Size Charts:** `tools/grphx_trust/grphx_size_charts.json` (`chart_revision: 2026.12.26-v1`) + `tools/grphx_trust/grphx_sizing_engine.py`.

---

## 2. Independently Measured Mac Hardware & Local AI Reality (26 Dec 2026)

| Metric | Observed Measurement | Gate / Verdict |
|---|---|---|
| **Machine** | Apple M1, 8 GB Unified RAM | Verified |
| **Free Internal Storage** | **12 GiB available** (below 25 GiB local-AI gate) | **BLOCKED for 2B–4B local models** |
| **macOS Swap Pressure** | **9,234 MB → 10,426 MB used** (+1,192 MB during 1.5B test) | **HIGH MEMORY PRESSURE** |
| **Local Ollama Benchmark (`qwen2.5-coder:1.5b`, 986 MB)** | 2/3 requests **TIMED OUT (>25s)**; 1/3 finished in `4,464 ms` with literal `'{"intent": "COLLAB|B2B|SHOPPING"}'` (**0/3 accuracy**) | **NEGATIVE** — Local LLM disabled as default until RAM/disk headroom exists |
| **Hermes Local Evaluation** | Requires 64K context; impractical on 8 GB M1 with 9+ GB swap | **DEFERRED** (isolated founder evaluation only on ≥16 GB / GPU) |

### Verified Local-First Hybrid AI Fallback Policy (P0.3)
1. **Layer 1 (Always On, 100% Local, `0.017 ms`):** Deterministic rules, exact `Decimal` commerce math, SQLite consent/suppression, and approved templates.
2. **Layer 2 (`GRPHX_AI_PRIVACY_MODE=LOCAL_ONLY`):** Hard-blocks ALL cloud LLM egress (`CLOUD_EGRESS_BLOCKED_LOCAL_ONLY`). On local model timeout/outage, falls back ONLY to approved deterministic templates or human queue — **ZERO automatic cloud fallback**.
3. **Layer 3 (`GRPHX_AI_PRIVACY_MODE=HYBRID_REDACTED` — Founder-Approved Active Mode):** Before ANY text leaves to Groq (`qwen/qwen3.8-27b` ⇄ `openai/gpt-oss-120b`), `grphx_trust_kernel.redact_pii_for_cloud()` masks customer phones (`[PHONE_REDACTED]`), personal emails (`[EMAIL_REDACTED]`), and postal PINs (`[PIN_REDACTED]`), and logs every egress event (without raw PII) into `cloud_egress_audit` in `scratch/grphx_trust/trust_ledger.db`.
4. **Operational Commerce APIs (Separate Category):** Shopify, Meta (Instagram/WhatsApp), Shiprocket/Delhivery require operational order/delivery fields to fulfill commerce; AI reasoning privacy is strictly separated from commerce fulfillment APIs.

---

## 3. P0 & P1 Implementation Scorecard (Evidence → Verification → Verdict)

| ID | Control / Upgrade | Implemented Code & Real-World Evidence | Verdict |
|---|---|---|---|
| **P0.1** | **Fail-Closed RBAC, Customer Order Ownership & Single-Use Approvals** | `grphx_constitution.py`, `grphx_agent_tools.py`, `grphx_sovereign_agent.py`: missing/invalid `caller_role` fails closed (`PermissionError` / `ACCESS_DENIED`, `0` tools). `CUSTOMER` role cannot access workspace/finance tools and cannot query an order without verified matching phone (`ORDER_OWNERSHIP_VERIFICATION_REQUIRED`). `grphx_trust_kernel.py` persists single-use, expiring, SHA-256 payload-locked approval tickets (`APPROVAL_TICKET_ALREADY_CONSUMED` on replay). | **VERIFIED** (Unit tests 01–03 PASS) |
| **P0.2** | **Raw-Body Webhook Security (Size Cap + HMAC-SHA256 + Replay)** | `wa_concierge_server.py` + `grphx_trust_kernel.verify_webhook_request()`: reads raw bytes with `256 KB` cap (`HTTP 413`), verifies constant-time HMAC-SHA256 (`X-Hub-Signature-256` Meta, `X-Shopify-Hmac-Sha256` Shopify, `X-Delhivery-Token` Delhivery -> `HTTP 401` on invalid/missing), and deduplicates exact replays in SQLite `webhook_events` **BEFORE** `json.loads()`. *Owner action to activate live HMAC enforcement: add `META_APP_SECRET` to `.env.meta` & Render.* | **VERIFIED IN CODE** (`META_APP_SECRET` key pending in `.env.meta` -> **PARTIAL** live) |
| **P0.3** | **PII Redaction, Cloud Egress Audit & `LOCAL_ONLY` Hard Block** | `cloud_llm_client.py` + `grphx_trust_kernel.py`: redacts personal phone/email/PIN before cloud calls, logs every call to `cloud_egress_audit`, and hard-blocks cloud egress under `GRPHX_AI_PRIVACY_MODE=LOCAL_ONLY` (zero auto-fallback). | **VERIFIED** (Unit test 06 PASS) |
| **P0.4** | **9-State WhatsApp Consent Machine & Max-1 Cart Reminder Cap** | `grphx_trust_kernel.evaluate_whatsapp_send()` enforces all 9 states (`customer_initiated_window_open`, `customer_initiated_window_closed`, `marketing_opt_in`, `order_update_allowed`, `cart_recovery_allowed`, `stopped`, `human_takeover`, `template_required`, `send_blocked`) + quiet hours (22:00–09:00 IST) + 7-day marketing cap + Kill Switch. `cart_recovery_agent.py` strictly caps at **1 reminder per checkout** (Touch 2 disabled by policy) and removes hardcoded Mac path. | **VERIFIED** (Unit test 07 PASS) |
| **P0.5** | **All-DB Atomic Backup, Manifest, AES-256 Encryption & Restore Drill** | `tools/grphx_autopilot/backup_ledgers.py`: auto-discovers **all 13 live SQLite DBs** (including `ig_dm_ledger.db`, `drop_launch_ledger.db`, `vip_drop_ledger.db`, `trust_ledger.db`, `trend_history.db`) via SQLite online `.backup()`, writes SHA-256 `manifest.json`, encrypts with `openssl enc -aes-256-cbc -pbkdf2 -iter 200000` when Keychain key `grphx-backup-key` or `GRPHX_BACKUP_PASSPHRASE` is set, and runs automated isolated restore + `PRAGMA integrity_check` on every DB. | **VERIFIED** (Test 08 encrypted `.zip.enc` PASS + Live 13-DB restore `VERIFIED`; store Keychain key to encrypt daily cron) |
| **P1.1** | **Central Versioned Policy + Exact `Decimal` Math + International Switch** | `india_policy.json` + `grphx_policy_registry.py`: exact `Decimal` math (`₹1,599` -> `₹0.00` advance; `₹1,799` -> `₹179.90` advance + `₹1,619.10` balance; `₹4,999` -> `₹499.90`). Includes `market`, `currency`, `timezone`, `tax_mode`, `international_switch` fields. | **VERIFIED** (Unit test 09 PASS) |
| **P1.2** | **Category-Aware Garment Sizing Engine** | `grphx_size_charts.json` + `grphx_sizing_engine.py`: 7 separate silhouette charts (`tshirt`, `utility_shirt`, `bomber_shrug`, `sports_bra`, `trackpant`, `balloon_cargo`, `jeans`). Refuses to guess `sports_bra` from height/weight alone; flags `needs_clarification=True` when waist/chest is missing. | **VERIFIED** (Unit test 10 PASS) |
| **P1.3** | **Cursor-Paginated IG Poller + Durable Watermark + Kill Switch** | `ig_dm_inbox_poller.py`: follows Meta `paging.next` across up to 3 pages (90 threads, 23.5h window), persists `last_watermark_utc`, honors `GRPHX_KILL_SWITCH`. Also embedded as optional cloud background thread inside `wa_concierge_server.py`. | **VERIFIED** (Unit test 11 + live poll PASS) |
| **P1.4** | **Layer-E Operational Observability Snapshot** | `tools/grphx_trust/grphx_observability.py`: tracks last provider event, webhook auth failures, unsent queues, stock age, missed-DM risk, STOP suppressions, human takeovers, backup age + restore verdict, and cloud egress counts. | **VERIFIED** (Unit test 12 + live JSON PASS) |

---

## 4. Backup Encryption Key Management & Lost-Mac Recovery Policy (P0.5)
1. **Key Storage (Never in Git or `.env`):** Store one strong 24+ char passphrase in macOS Keychain:
   ```bash
   security add-generic-password -a "$USER" -s "grphx-backup-key" -w "<STRONG_PASSPHRASE>" -U
   ```
   Once stored, `backup_ledgers.py` automatically produces encrypted `grphx_backup_*.zip.enc` archives daily and removes plaintext ZIPs.
2. **Recovery Key Custody:** Write one offline physical copy (sealed studio folder) + store in Founder's password manager (e.g., Apple Passwords / 1Password) so a lost or dead Mac never locks out backups.
3. **3-2-1 Copies:**
   - Copy 1: Internal FileVault-encrypted Mac (`scratch/backups/*.zip.enc`, 30-day rolling retention)
   - Copy 2: External SSD auto-mirror (`/Volumes/GRPHX_AI/GRPHX_Backups/*.zip.enc`)
   - Copy 3 (Off-site): Monthly encrypted `.zip.enc` upload to Founder's private Google Drive / iCloud Drive (safe because archive is already AES-256-PBKDF2 encrypted!).
4. **Restore Verification Cadence:** Automated restore + `PRAGMA integrity_check` runs on **every backup** and writes verdict to `scratch/backups/last_restore_verification.json`.

---

## 5. Honest India Monthly Total Cost of Ownership (TCO)

| Category | Bootstrap Mode (Today) | Drop-Grade Production Mode | Notes |
|---|---|---|---|
| **GRPHX Custom Software & Agents** | ₹0 | ₹0 | Self-owned Python + SQLite + Git |
| **Shopify Basic Plan** | Existing sub (~₹1,994/mo) | Existing sub (~₹1,994/mo) | Required commerce truth & storefront |
| **24/7 Cloud Webhook Hosting (Render)** | ₹0 (Free + UptimeRobot 5m ping) | ~₹620/mo (Starter + 1GB Disk) | Permanent HTTPS URL; Mac off = still live |
| **AI Reasoning (Groq Dev Tier / OpenRouter)** | ₹30–₹100/mo | ₹100–₹250/mo | Zero-data-retention on paid tier; ~₹10–₹20 per 1,000 DMs |
| **Meta Instagram DM Graph API** | ₹0 | ₹0 | Replaces ₹1,500–₹4,000/mo ManyChat |
| **Meta WhatsApp Cloud API** | ₹30–₹150/mo | ₹170–₹340/mo | Customer 24h replies = **₹0**; Marketing templates ~₹0.85/msg; Utility ~₹0.12/msg |
| **Payment Gateway & Shiprocket Fastrr** | Variable (~2% PG + shipping) | Variable (~2% PG + shipping) | Per-order variable COGS (tracked in CM1/CM2) |
| **Broadband, Electricity & Backup SSD** | Existing home/studio overhead | Existing + 1-time external SSD | Already sunk studio costs |
| **Incremental AI + Automation Cost** | **₹60–₹250/mo** | **₹900–₹1,200/mo** | *(Excludes Shopify & per-order shipping/PG)* |

---

## 6. Layer A–F Target Architecture Summary
- **Layer A (Trust — VERIFIED):** `india_policy.json`, `grphx_trust_kernel.py`, fail-closed RBAC, raw-body HMAC + replay ledger, single-use approvals, 9-state consent/suppression, Kill Switch.
- **Layer B (Commerce Truth — ACTIVE):** Shopify catalog/orders, Shiprocket Fastrr COD/prepaid, inventory low-stock, Delhivery NDR, exact `Decimal` calculations.
- **Layer C (Intelligence — ACTIVE HYBRID):** Deterministic rules first → PII-redacted Cloud Human Concierge (`qwen/qwen3.8-27b` ⇄ `openai/gpt-oss-120b`) with strict post-gen topic guard; local Ollama deferred until ≥25 GiB disk + ≥16 GB RAM / GPU.
- **Layer D (Human-Approved Automation — ACTIVE):** Autonomous read/FAQ/sizing/tracking/1-reminder cart recovery; Founder Approval Tickets mandatory for blasts, price edits, ad budget changes, cancellations, refunds.
- **Layer E (Observability & Recovery — VERIFIED):** `grphx_observability.py` + automated 13-DB restore verification drill.
- **Layer F (International Switch — CONFIG-READY):** `market`, `currency`, `timezone`, `tax_mode`, `international_switch` embedded in policy registry; India (`IN`) default active.

---

## 7. Exact Remaining Owner-Gated Items (Zero Concealment)
1. **Add `META_APP_SECRET` to `.env.meta` (+ Render):** Activates live strict `X-Hub-Signature-256` rejection on incoming Meta webhooks (code already verified 100% in test_04).
2. **Add Keychain Backup Passphrase (`grphx-backup-key`):** Flips daily automated backups from `UNENCRYPTED` to `AES-256-PBKDF2` encrypted `.zip.enc` (code already verified 100% in test_08).
3. **Permanent Cloud Cutover (`permanent_mode: false → true`):** Push clean `main` to private GitHub repo → Deploy `deploy/wa_webhook_cloud/render.yaml` → Update Meta App Dashboard Webhook URLs + UptimeRobot 5-min ping.
4. **Upgrade Groq to Dev Tier (or add `OPENROUTER_API_KEY`):** Removes 100 RPD free-tier ceiling and enables Groq Zero Data Retention for production DMs.
5. **External SSD / Off-site Copy + Disk Cleanup:** Free ≥15 GiB on Mac internal drive before attempting any local 2B+ Ollama model experiments.
