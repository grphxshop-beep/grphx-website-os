# GRPHX Autonomous Growth Agent — 5-Minute Free API & Tool Setup

Everything runs at **`₹0 / month`** using official free APIs + Apify's free tier. All keys live locally in **`.env.meta`** (already ignored by `.gitignore` and `.shopifyignore` — never pushed to Shopify or Git).

## Step 1 — One Meta Token for BOTH Meta Ads + Instagram Organic (`@grphx.in`)
Because you already created the **`GRPHX Marketing`** Meta App (no passkey needed!), you can generate a single read-only token in **Graph API Explorer**:
1. Open `https://developers.facebook.com/tools/explorer/`
2. Select Meta App: **`GRPHX Marketing`**
3. Under **Permissions**, add these **read-only** scopes:
   - `ads_read` *(Meta Ads Manager insights for `act_1016592990815999`)*
   - `read_insights`
   - `pages_show_list` & `pages_read_engagement` *(links to your FB Page)*
   - `instagram_basic` & `instagram_manage_insights` *(pulls `@grphx.in` Views, Reach, DM Shares, Saves, Avg Watch Time!)*
4. Click **Generate Access Token** → approve your GRPHX Page + Instagram account.
5. *(Recommended)* Open the **Access Token Debugger** (`developers.facebook.com/tools/debug/accesstoken/`) → click **Extend Access Token** so it lasts 60 days.
6. Paste into `.env.meta`:
   ```env
   META_AD_ACCOUNT_ID=act_1016592990815999
   META_ACCESS_TOKEN=EAAG...
   ```

## Step 2 — Free Apify Token for Automated Competitor Ad Library & Viral Reels (`$5/mo` Free)
1. Sign up free at `https://apify.com` (no credit card required — includes **$5/month free credits**, enough for ~800 competitor ads + ~1,800 competitor Reels every month).
2. Go to **Settings → Integrations → Personal API tokens** and copy your token.
3. Add 1 line to `.env.meta`:
   ```env
   APIFY_API_TOKEN=apify_api_...
   ```
4. Run live competitor outlier scraping anytime:
   ```bash
   python3 .agents/skills/grphx-meta-growth/scripts/grphx_growth_brief.py --days 14 --live-apify
   ```

## Step 3 — Optional Open-Source Meta Ads MCP Server (`hashcott/meta-ads-mcp-server`)
If you also want live conversational Ads Manager queries directly via MCP:
- Repo: `https://github.com/hashcott/meta-ads-mcp-server` (open-source, self-hosted, 35 read-only analytics tools + opt-in write guardrails).
- Uses the exact same `META_ACCESS_TOKEN` and `META_AD_ACCOUNT_ID=act_1016592990815999` from Step 1.

## Step 4 — Phase 2 WhatsApp & IG Comment-to-DM Automation (Wait Until 20+ Orders/mo)
- **Recommended for India Shopify D2C:** **Interakt** (`~₹999–₹2,799/mo` in INR) — native Shopify COD-to-Prepaid verification + abandoned cart recovery + Instagram Comment-to-DM keyword automation.
- **Skip:** Meta Muse (consumer personal assistant, not an Ads Manager tool), ManyChat (USD contact-tier cost jumps on viral Reels), BiteSpeed ($200+/mo enterprise pricing).
