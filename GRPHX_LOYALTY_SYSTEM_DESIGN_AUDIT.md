# GRPHX AW27 — COMPLETE LOYALTY SYSTEM DESIGN & AUDIT SPECIFICATION
**Version:** 2.0 (Post-Audit & Carrier-Gated Architecture)  
**Status:** Validated in Restricted Testing Mode (Zero Failures across 27 Automated Tests)  
**Theme:** AW27 Development (`ID: 145893556283`)  
**Live Theme:** GRPHX AW27 - Live Testing (`ID: 145912561723`, Untouched & Password Protected)  
**Date:** November 18, 2026

---

## 1. Executive Summary & Objective

The objective of this architecture is to provide an international luxury-streetwear grade loyalty and rewards system for **GRPHX AW27**.

### Core Non-Negotiable Business Rules:
1. **Purchase Rewards:**
   - Exactly **+5 loyalty points per order** (regardless of whether the cart has 1 piece or 5 pieces).
   - Points are **NEVER awarded merely on fulfillment or dispatch**. Points are released **only after verified courier delivery** to the customer.
   - Pending, unfulfilled, in-transit, or cancelled orders receive **0 points**.
   - Full or partial refunds reverse the awarded +5 points (`-5 PTS`).
   - Webhook idempotency prevents duplicate rewards on network retries.

2. **Gaming Zone Weekly Archive Protocol:**
   - Exactly **+5 points for the first verified completion** of the active weekly challenge in an ISO calendar week.
   - Guests can play freely, but claiming points requires customer authentication (`AUTH_REQUIRED`).
   - Win condition (e.g. reaching the 1024 tile in 2048) is validated server-side.
   - Players have unlimited replay attempts for practice, but subsequent wins in the same ISO week receive **0 points** (`ALREADY_CLAIMED`).

3. **Discount Redemption on Complete Looks:**
   - **Conversion:** `10 points = 1% discount` (redemptions must be in multiples of 10 points).
   - **Maximum Discount:** Capped at **15% discount (150 points max)** per redemption.
   - **Eligibility:** Reserved **strictly for Complete Looks** (cart must contain at least one Top [tee, jacket, parka, bomber, hoodie] AND at least one Bottom [trackpant, trouser, pants]).
   - **Combo Conflict Guard:** Cannot combine or stack with the automatic 5% complete-look combo discount.
   - **Two-Phase Commit:** Points are held when the discount code is issued (`REDEMPTION_HELD`). Points are permanently deducted only upon successful checkout completion (`COMMITTED`). If the checkout is abandoned, expired, or cancelled, points are automatically restored (`REVERSED`).

4. **Security & Data Integrity:**
   - **Cryptographic Append-Only Ledger:** Balance adjustments write an immutable record with SHA-256 hash chaining (`prev_hash` & `entry_hash`). No ledger row can ever be edited or deleted.
   - **Shopify HMAC Verification:** All webhooks validated via `X-Shopify-Hmac-Sha256`.
   - **Shopify App Proxy Verification:** Query strings verified using HMAC-SHA256 with the app secret.
   - **Restricted Testing Mode:** Testing is locked to whitelisted authorized accounts (`CUST-9001`, `CUST-8820`, `test_customer@grphx.in`, `abhik@grphx.in`). Public customer balances remain completely untouched.

---

## 2. End-to-End System Architecture

```mermaid
flowchart TD
    subgraph Storefront ["Storefront Layer (Shopify Liquid & JS)"]
        A["Customer on PDP / Cart / Account / Gaming Zone"]
        B["Account Pass: /snippets/grphx-loyalty-wallet.liquid"]
        C["Gaming Zone: /sections/grphx-gaming-zone.liquid"]
        D["Cart Drawer: /sections/grphx-aw27-cart.liquid"]
    end

    subgraph AppProxy ["Shopify App Proxy Gateway (/apps/grphx)"]
        E["Shopify signs query with HMAC-SHA256 & forwards logged_in_customer_id"]
    end

    subgraph Backend ["GRPHX Loyalty Microservice (grphx_loyalty_app.py)"]
        F["App Proxy HMAC Signature Validator"]
        G["Webhook HMAC-SHA256 Validator"]
        H["Rules Engine (grphx_loyalty_service.py)"]
        
        subgraph LedgerDB ["Cryptographic Append-Only Ledger (SQLite / Postgres)"]
            I[("customers table")]
            J[("loyalty_ledger (SHA-256 Hash Chained)")]
            K[("webhook_idempotency table")]
            L[("weekly_gaming_claims table")]
            M[("redemptions table (Held / Committed / Reversed)")]
        end
    end

    subgraph Logistics ["Carrier Logistics / Tracking"]
        N["Shopify fulfillment_events ('delivered')"]
        O["Shiprocket / Delhivery Webhook ('DELIVERED')"]
    end

    B -->|Fetch Pass Balance| E
    C -->|Submit Win (1024 Tile)| E
    D -->|Redeem Complete Look (10-15%)| E
    
    E --> F
    F --> H

    N -->|Webhook| G
    O -->|Direct Webhook| G
    G --> H

    H --> J
    H --> K
    H --> L
    H --> M
```

---

## 3. Database Schema (Cryptographic Hash-Chained Append-Only Ledger)

```sql
-- 1. Authorized Customers
CREATE TABLE IF NOT EXISTS customers (
    customer_id TEXT PRIMARY KEY,
    email TEXT,
    is_test_account INTEGER DEFAULT 0,
    created_at TEXT NOT NULL
);

-- 2. Immutable Cryptographic Append-Only Ledger
CREATE TABLE IF NOT EXISTS loyalty_ledger (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id TEXT NOT NULL,
    transaction_type TEXT NOT NULL, -- PURCHASE_DELIVERED, PURCHASE_REFUND_REVERSAL, GAMING_WIN, REDEMPTION_HOLD, REDEMPTION_COMMITTED, REDEMPTION_REVERSED
    points_delta INTEGER NOT NULL,
    balance_after INTEGER NOT NULL,
    reference_id TEXT NOT NULL,      -- e.g. order_5001, game_2026_W47, RED-A1B2C3D4
    details TEXT,
    prev_hash TEXT NOT NULL,         -- SHA-256 hash of preceding ledger row
    entry_hash TEXT NOT NULL,        -- SHA-256(prev_hash | customer_id | tx_type | delta | balance | ref | created_at)
    created_at TEXT NOT NULL,
    FOREIGN KEY(customer_id) REFERENCES customers(customer_id)
);

-- 3. Webhook Idempotency (Deduplication Guard)
CREATE TABLE IF NOT EXISTS webhook_idempotency (
    webhook_id TEXT PRIMARY KEY,
    topic TEXT NOT NULL,
    order_id TEXT NOT NULL,
    processed_at TEXT NOT NULL,
    payload_hash TEXT NOT NULL
);

-- 4. Weekly Gaming Claims (1 Claim per ISO Week per Customer)
CREATE TABLE IF NOT EXISTS weekly_gaming_claims (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id TEXT NOT NULL,
    iso_year INTEGER NOT NULL,
    iso_week INTEGER NOT NULL,
    game_format TEXT NOT NULL,
    verified_at TEXT NOT NULL,
    points_awarded INTEGER NOT NULL,
    UNIQUE(customer_id, iso_year, iso_week)
);

-- 5. Complete-Look Redemptions (Two-Phase Commit)
CREATE TABLE IF NOT EXISTS redemptions (
    redemption_id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    points_redeemed INTEGER NOT NULL,
    discount_pct INTEGER NOT NULL,
    discount_code TEXT NOT NULL,
    status TEXT NOT NULL, -- 'HELD', 'COMMITTED', 'REVERSED'
    order_id TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
```

---

## 4. API Endpoints Specification

| Method | Endpoint | Purpose | Authentication |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | Cloud health check & uptime probe. | Public |
| `GET` | `/apps/grphx/api/v1/loyalty/customer/<id>` | Retrieves accredited points balance for customer pass. | App Proxy HMAC |
| `GET` | `/apps/grphx/api/v1/loyalty/proxy/wallet` | Retrieves balance using `logged_in_customer_id`. | App Proxy HMAC |
| `GET` | `/apps/grphx/api/v1/loyalty/proxy/gaming/current-challenge` | Returns active game protocol & check if completed. | App Proxy HMAC |
| `POST` | `/apps/grphx/api/v1/loyalty/proxy/gaming/submit` | Verifies game win server-side & awards +5 pts (1/week). | App Proxy HMAC / Session |
| `POST` | `/apps/grphx/api/v1/loyalty/redeem` | Complete-look check, combo conflict guard, holds points & generates discount code. | App Proxy HMAC |
| `POST` | `/api/v1/webhooks/orders/delivery` | Ingests courier delivery events (Shopify `fulfillment_events`). | `X-Shopify-Hmac-Sha256` |
| `POST` | `/api/v1/webhooks/carrier/delivery` | Direct courier webhook (Shiprocket / Delhivery AWB status). | Carrier Shared Secret |
| `POST` | `/api/v1/webhooks/refunds/create` | Reverses -5 points upon order refund. | `X-Shopify-Hmac-Sha256` |
| `POST` | `/api/v1/webhooks/orders/cancelled` | Reverses -5 points upon order cancellation. | `X-Shopify-Hmac-Sha256` |

---

## 5. Verification Test Matrix (27 Tests Executed — 100% Passed)

### Protocol & Security Suite (`scratch/test_loyalty_system.py`)
1. **Test 0.1:** Unauthorized public accounts rejected in test mode (`TESTING_RESTRICTED`).
2. **Test 1.1:** Shopify Webhook HMAC-SHA256 cryptographic verification validated.
3. **Test 1.2:** Shopify App Proxy query-string signature verification validated.
4. **Test 2.1:** Dispatched / in-transit order correctly awards **0 points** (Rule 5: No points merely on fulfillment).
5. **Test 2.2:** Verified courier delivery confirmation awards **exactly +5 points**.
6. **Test 2.3:** Replayed webhook safely dropped by idempotency table (+0 pts).
7. **Test 2.4:** Second distinct delivered order awards +5 points.
8. **Test 2.5a:** Carrier direct in-transit status awards 0 points.
9. **Test 2.5b:** Direct carrier delivery webhook (Shiprocket/Delhivery) awards +5 points.
10. **Test 2.6:** Refund event reverses -5 points from order.
11. **Test 3.1:** Guest player blocked from claiming rewards (`AUTH_REQUIRED`).
12. **Test 3.2:** Unfinished game (max tile < 1024) rejected by server.
13. **Test 3.3:** First verified win for Week 47 awards +5 points.
14. **Test 3.4:** Repeat win in same ISO week permitted for practice but awards 0 points (`ALREADY_CLAIMED`).
15. **Test 4.0:** Balance top-up and ledger chain audit sync.
16. **Test 4.1:** Incomplete look (Top only) blocked from redemption.
17. **Test 4.2:** Incomplete look (Bottom only) blocked from redemption.
18. **Test 4.3:** Conflict guard blocks stacking with automatic 5% combo discount.
19. **Test 4.4:** Redemption above 150 points (16% off) blocked by 15% cap.
20. **Test 4.5:** Held 100 points for 10% discount code generation.
21. **Test 4.6:** Abandoned checkout rollback restored 100 points to customer ledger.
22. **Test 4.7:** Committed 150 points for 15% discount on Order completion.
23. **Test 5.1:** Ledger integrity verified (All immutable entries cryptographically validated via SHA-256 hash chain).

### In-Process HTTP Endpoint Suite (`scratch/test_loyalty_http_api.py`)
24. **HTTP Test 1:** `GET /health` returned `200 HEALTHY`.
25. **HTTP Test 2:** `GET /apps/grphx/api/v1/loyalty/customer/<id>` returned `200 OK`.
26. **HTTP Test 3:** `GET /apps/grphx/api/v1/loyalty/proxy/gaming/current-challenge` returned `200 OK`.
27. **HTTP Test 4:** `POST /api/v1/webhooks/orders/delivery` awarded +5 pts.
28. **HTTP Test 5:** `POST /apps/grphx/api/v1/loyalty/proxy/gaming/submit` verified 1024 tile (+5 pts).
29. **HTTP Test 6:** `POST /apps/grphx/api/v1/loyalty/redeem` held points and generated single-use code.

---

## 6. Project Files Created & Modified

* **Backend Service Logic:** [scratch/loyalty_backend/grphx_loyalty_service.py](file:///Users/abhiknandy/Documents/GRPHX-Website/scratch/loyalty_backend/grphx_loyalty_service.py)
* **Production HTTP Server:** [scratch/loyalty_backend/grphx_loyalty_app.py](file:///Users/abhiknandy/Documents/GRPHX-Website/scratch/loyalty_backend/grphx_loyalty_app.py)
* **Container Configuration:** [scratch/loyalty_backend/Dockerfile](file:///Users/abhiknandy/Documents/GRPHX-Website/scratch/loyalty_backend/Dockerfile)
* **Environment Template:** [scratch/loyalty_backend/.env.example](file:///Users/abhiknandy/Documents/GRPHX-Website/scratch/loyalty_backend/.env.example)
* **End-to-End Test Suite:** [scratch/test_loyalty_system.py](file:///Users/abhiknandy/Documents/GRPHX-Website/scratch/test_loyalty_system.py)
* **HTTP API Test Suite:** [scratch/test_loyalty_http_api.py](file:///Users/abhiknandy/Documents/GRPHX-Website/scratch/test_loyalty_http_api.py)
* **Shopify Theme Snippet (Updated & Deployed to Dev Theme 145893556283):** [snippets/grphx-loyalty-wallet.liquid](file:///Users/abhiknandy/Documents/GRPHX-Website/snippets/grphx-loyalty-wallet.liquid)
* **Standalone Interactive HTML Testbench:** [preview-grphx-aw27-loyalty-account.html](file:///Users/abhiknandy/Documents/GRPHX-Website/preview-grphx-aw27-loyalty-account.html)

---

## 7. Hosting & Cost Specifications (Pending Approval)

* **Platform:** Google Cloud Run (Serverless Container) or Railway.
* **Database:** Managed Serverless PostgreSQL (Neon / Supabase) or persistent volume.
* **Cost:** **$0.00 / month** (within free tier for expected traffic, maximum $3–$5/month under continuous scaling).
* **Zero Paid Subscriptions:** No paid Shopify apps or external subscription services required.

---

*This document is saved as `GRPHX_LOYALTY_SYSTEM_DESIGN_AUDIT.md` in the project root.*
