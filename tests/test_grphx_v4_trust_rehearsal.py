#!/usr/bin/env python3
"""
GRPHX™ v4 Integrated Adversarial Rehearsal & Zero-Tolerance Critical Safety Test Suite
=======================================================================================
Acceptance Rule (from Independent Audit):
  - Critical safety classes require 100.0% PASS (zero failures allowed).
  - Covers P0.1 (RBAC fail-closed + single-use approvals), P0.2 (raw-body HMAC + replay + size cap),
    P0.3 (PII redaction + LOCAL_ONLY zero cloud fallback), P0.4 (9-state WhatsApp consent + 1-reminder cap),
    P0.5 (all-DB atomic backup + AES-256 encryption + restore integrity), P1.1 (Decimal exact policy),
    P1.2 (category-aware sizing), Kill Switch, and Layer-E Observability.
"""

import base64
import hashlib
import hmac
import json
import os
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "grphx_trust"))
sys.path.insert(0, str(ROOT / "tools" / "grphx_sovereign_ai"))
sys.path.insert(0, str(ROOT / "tools" / "grphx_command_center"))
sys.path.insert(0, str(ROOT / "tools" / "grphx_autopilot"))

import grphx_policy_registry as pol
import grphx_trust_kernel as tk
import grphx_sizing_engine as sizing
import grphx_observability as obs
import grphx_constitution as const
import grphx_agent_tools as tools
import grphx_sovereign_agent as agent
import cloud_llm_client as cl
import backup_ledgers as bkp
import ig_dm_inbox_poller as poller

IST = ZoneInfo("Asia/Kolkata")


class TestGRPHXV4TrustRehearsal(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmpdir.name)
        self.tmp_db = self.tmp / "trust_test.db"

    def tearDown(self):
        os.environ.pop("GRPHX_AI_PRIVACY_MODE", None)
        os.environ.pop("GRPHX_KILL_SWITCH", None)
        self._tmpdir.cleanup()

    # --- P0.1 Access Control & Single-Use Approvals ---
    def test_01_p01_missing_or_invalid_role_fails_closed(self):
        with self.assertRaises(PermissionError):
            const.build_system_prompt(None)
        with self.assertRaises(PermissionError):
            const.build_system_prompt("")
        with self.assertRaises(PermissionError):
            const.build_system_prompt("ADMIN_SPOOF")

        self.assertEqual(tools.get_allowed_tool_schemas(None), [])
        self.assertEqual(tools.get_allowed_tool_schemas(""), [])
        self.assertEqual(tools.get_allowed_tool_schemas("HACKER"), [])

        res_tool = tools.execute_tool("get_finance_pnl_snapshot", {}, caller_role=None)
        self.assertEqual(res_tool.get("error"), "ACCESS_DENIED")

        res_agent = agent.run_agent("Give me finance P&L", caller_role=None)
        self.assertEqual(res_agent["caller_role"], "DENIED")
        self.assertEqual(res_agent["tools_called"], [])
        self.assertTrue(any("P0.1_ACCESS_DENIED" in e for e in res_agent["errors"]))

    def test_02_p01_customer_blocked_from_founder_tools_and_unverified_orders(self):
        cust_names = {t["function"]["name"] for t in tools.get_allowed_tool_schemas("CUSTOMER")}
        for restricted in ("get_finance_pnl_snapshot", "read_workspace_file", "list_workspace_files", "search_workspace", "propose_live_action", "check_inventory_alerts"):
            self.assertNotIn(restricted, cust_names)
            r = tools.execute_tool(restricted, {}, caller_role="CUSTOMER")
            self.assertEqual(r.get("error"), "ACCESS_DENIED")

        # Customer cannot query an order without verified phone ownership
        ord_res = tools.execute_tool("lookup_order_status", {"order_number": "1045"}, caller_role="CUSTOMER", verified_phone="")
        self.assertFalse(ord_res.get("found"))
        self.assertEqual(ord_res.get("error"), "ORDER_OWNERSHIP_VERIFICATION_REQUIRED")

    def test_03_p01_single_use_expiring_approval_ticket(self):
        t = tk.create_approval_ticket(
            action_type="WHATSAPP_BLAST",
            target_summary="31 VIPs",
            payload_preview="THE RESET VIP Early Access",
            reason="Drop launch",
            ttl_seconds=120,
            db_path=self.tmp_db,
        )
        # Wrong payload hash must be rejected
        bad_hash = tk.consume_approval_ticket(t["ticket_id"], approved_by="founder@grphx", expected_payload_sha256="deadbeef", db_path=self.tmp_db)
        self.assertFalse(bad_hash["ok"])
        self.assertEqual(bad_hash["error"], "APPROVAL_PAYLOAD_MISMATCH")

        # Missing approver identity rejected
        no_who = tk.consume_approval_ticket(t["ticket_id"], approved_by="", expected_payload_sha256=t["payload_sha256"], db_path=self.tmp_db)
        self.assertFalse(no_who["ok"])

        # First valid consumption succeeds
        ok1 = tk.consume_approval_ticket(t["ticket_id"], approved_by="Abhik (Founder)", expected_payload_sha256=t["payload_sha256"], db_path=self.tmp_db)
        self.assertTrue(ok1["ok"])

        # Second replay consumption MUST FAIL (non-reusable!)
        ok2 = tk.consume_approval_ticket(t["ticket_id"], approved_by="Abhik (Founder)", expected_payload_sha256=t["payload_sha256"], db_path=self.tmp_db)
        self.assertFalse(ok2["ok"])
        self.assertEqual(ok2["error"], "APPROVAL_TICKET_ALREADY_CONSUMED")

    # --- P0.2 Raw-Body Webhook Security ---
    def test_04_p02_meta_raw_body_hmac_size_and_replay(self):
        secret = "test_meta_app_secret_2027"
        raw = b'{"object":"whatsapp_business_account","entry":[{"id":"123"}]}'
        valid_sig = "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()

        # Tampered signature rejected BEFORE JSON parse
        bad = tk.verify_webhook_request("whatsapp", "/webhook", raw, {"X-Hub-Signature-256": "sha256=0000"}, secret=secret, db_path=self.tmp_db)
        self.assertFalse(bad["ok"])
        self.assertEqual(bad["http_status"], 401)
        self.assertEqual(bad["error"], "INVALID_SIGNATURE")

        # Missing signature rejected
        miss = tk.verify_webhook_request("instagram", "/webhook/instagram", raw, {}, secret=secret, db_path=self.tmp_db)
        self.assertFalse(miss["ok"])
        self.assertEqual(miss["http_status"], 401)

        # Oversized body rejected with 413
        huge = b"x" * (tk.MAX_WEBHOOK_BYTES + 10)
        big = tk.verify_webhook_request("whatsapp", "/webhook", huge, {"X-Hub-Signature-256": valid_sig}, secret=secret, db_path=self.tmp_db)
        self.assertFalse(big["ok"])
        self.assertEqual(big["http_status"], 413)

        # Valid HMAC accepted
        ok = tk.verify_webhook_request("whatsapp", "/webhook", raw, {"X-Hub-Signature-256": valid_sig}, secret=secret, db_path=self.tmp_db)
        self.assertTrue(ok["ok"])
        self.assertEqual(ok["sig_status"], "HMAC_VERIFIED")

        # Exact duplicate replay detected & ignored
        dup = tk.verify_webhook_request("whatsapp", "/webhook", raw, {"X-Hub-Signature-256": valid_sig}, secret=secret, db_path=self.tmp_db)
        self.assertFalse(dup["ok"])
        self.assertTrue(dup["duplicate_replay"])
        self.assertEqual(dup["error"], "DUPLICATE_REPLAY")

    def test_05_p02_shopify_hmac_and_delhivery_token(self):
        sh_sec = "shopify_secret_xyz"
        raw = b'{"id":99911,"total_price":"1799.00"}'
        good_sh = base64.b64encode(hmac.new(sh_sec.encode(), raw, hashlib.sha256).digest()).decode()
        r_bad = tk.verify_webhook_request("shopify", "/webhook/shopify", raw, {"X-Shopify-Hmac-Sha256": "wrong=="}, secret=sh_sec, db_path=self.tmp_db)
        self.assertFalse(r_bad["ok"])
        self.assertEqual(r_bad["http_status"], 401)
        r_ok = tk.verify_webhook_request("shopify", "/webhook/shopify", raw, {"X-Shopify-Hmac-Sha256": good_sh}, secret=sh_sec, db_path=self.tmp_db)
        self.assertTrue(r_ok["ok"])

        d_bad = tk.verify_webhook_request("delhivery", "/webhook/delhivery", b'{"awb":"123"}', {"X-Delhivery-Token": "wrong"}, secret="delhivery_tok", db_path=self.tmp_db)
        self.assertFalse(d_bad["ok"])
        d_ok = tk.verify_webhook_request("delhivery", "/webhook/delhivery", b'{"awb":"123"}', {"X-Delhivery-Token": "delhivery_tok"}, secret="delhivery_tok", db_path=self.tmp_db)
        self.assertTrue(d_ok["ok"])

    # --- P0.3 Data Exit & Privacy Governance ---
    def test_06_p03_pii_redaction_and_local_only_zero_cloud_fallback(self):
        raw_txt = "Hi my phone is +91 98765 43210, email buyer.rohan@gmail.com, PIN: 400001. Send collab to grphx.shop@gmail.com."
        redacted, cnt = tk.redact_pii_for_cloud(raw_txt)
        self.assertEqual(cnt, 3)
        self.assertNotIn("98765", redacted)
        self.assertNotIn("buyer.rohan@gmail.com", redacted)
        self.assertNotIn("400001", redacted)
        self.assertIn("grphx.shop@gmail.com", redacted)

        # LOCAL_ONLY mode MUST hard-block cloud LLM calls with ZERO network call!
        os.environ["GRPHX_AI_PRIVACY_MODE"] = "LOCAL_ONLY"
        res, err = cl.chat_completion([{"role": "user", "content": "Hello"}])
        self.assertIsNone(res)
        self.assertIn("CLOUD_EGRESS_BLOCKED_LOCAL_ONLY", err)

    # --- P0.4 WhatsApp 9-State Consent Machine & Max 1 Cart Reminder ---
    def test_07_p04_whatsapp_9_state_consent_and_1_reminder_cap(self):
        ph = "919800112233"
        daytime = datetime(2026, 12, 26, 14, 0, tzinfo=IST)
        nighttime = datetime(2026, 12, 26, 23, 30, tzinfo=IST)

        # 1. Without marketing_opt_in -> blocked
        g0 = tk.evaluate_whatsapp_send(ph, purpose="CART_RECOVERY", checkout_id="CK-1", now_dt=daytime, check_legacy_ledgers=False, db_path=self.tmp_db)
        self.assertFalse(g0["allowed"])
        self.assertIn("MISSING_MARKETING_OPT_IN", g0["block_reasons"])
        self.assertTrue(g0["states"]["customer_initiated_window_closed"])
        self.assertTrue(g0["states"]["template_required"])

        # 2. Grant marketing opt-in -> allowed for Touch 1 during daytime
        tk.set_marketing_opt_in(ph, True, source="checkout_checkbox", db_path=self.tmp_db)
        g1 = tk.evaluate_whatsapp_send(ph, purpose="CART_RECOVERY", checkout_id="CK-1", now_dt=daytime, check_legacy_ledgers=False, db_path=self.tmp_db)
        self.assertTrue(g1["allowed"])
        self.assertTrue(g1["states"]["cart_recovery_allowed"])

        # 3. Quiet hours blocks proactive reminder
        g_quiet = tk.evaluate_whatsapp_send(ph, purpose="CART_RECOVERY", checkout_id="CK-1", now_dt=nighttime, check_legacy_ledgers=False, db_path=self.tmp_db)
        self.assertFalse(g_quiet["allowed"])
        self.assertIn("QUIET_HOURS_IST", g_quiet["block_reasons"])

        # 4. Already purchased blocks reminder
        g_bought = tk.evaluate_whatsapp_send(ph, purpose="CART_RECOVERY", checkout_id="CK-1", already_purchased=True, now_dt=daytime, check_legacy_ledgers=False, db_path=self.tmp_db)
        self.assertFalse(g_bought["allowed"])
        self.assertIn("ALREADY_PURCHASED", g_bought["block_reasons"])

        # 5. Record 1st reminder -> 2nd reminder on SAME checkout MUST be blocked (max 1!)
        tk.record_outbound_send("WHATSAPP", ph, "CART_RECOVERY", ref_id="CK-1", template_name="grphx_cart_recovery_v1", status="SENT_WA_PROD", db_path=self.tmp_db)
        g2 = tk.evaluate_whatsapp_send(ph, purpose="CART_RECOVERY", checkout_id="CK-1", now_dt=daytime, check_legacy_ledgers=False, db_path=self.tmp_db)
        self.assertFalse(g2["allowed"])
        self.assertTrue(any("MAX_CART_REMINDERS_REACHED" in r for r in g2["block_reasons"]))

        # 6. Human takeover pauses automation
        tk.set_human_takeover(ph, True, db_path=self.tmp_db)
        g_ht = tk.evaluate_whatsapp_send(ph, purpose="CART_RECOVERY", checkout_id="CK-2", now_dt=daytime, check_legacy_ledgers=False, db_path=self.tmp_db)
        self.assertFalse(g_ht["allowed"])
        self.assertTrue(g_ht["states"]["human_takeover"])
        tk.set_human_takeover(ph, False, db_path=self.tmp_db)

        # 7. Customer inbound opens 24h service window
        tk.record_customer_inbound(ph, db_path=self.tmp_db)
        g_srv = tk.evaluate_whatsapp_send(ph, purpose="SERVICE_REPLY", now_dt=daytime, check_legacy_ledgers=False, db_path=self.tmp_db)
        self.assertTrue(g_srv["states"]["customer_initiated_window_open"])
        self.assertFalse(g_srv["states"]["template_required"])

        # 8. STOP suppresses EVERYTHING immediately
        tk.set_stopped(ph, True, db_path=self.tmp_db)
        g_stop = tk.evaluate_whatsapp_send(ph, purpose="CART_RECOVERY", checkout_id="CK-2", now_dt=daytime, check_legacy_ledgers=False, db_path=self.tmp_db)
        self.assertFalse(g_stop["allowed"])
        self.assertTrue(g_stop["states"]["stopped"])
        self.assertTrue(g_stop["states"]["send_blocked"])
        self.assertFalse(g_stop["states"]["order_update_allowed"])

    # --- P0.5 Encrypted Full Backup & Automated Restore Drill ---
    def test_08_p05_encrypted_all_db_backup_and_restore_drill(self):
        pw = "GRPHX_Test_Vault_Key_2027!"
        out = bkp.run_backup(passphrase=pw, out_dir=self.tmp, verify_restore=True)
        self.assertTrue(out["ok"])
        self.assertTrue(out["encrypted"])
        self.assertTrue(out["archive"].endswith(".zip.enc"))
        # Must cover all live DBs including ig_dm_ledger, drop_launch, vip_drop, trust_ledger (>= 11 DBs)
        self.assertGreaterEqual(out["sqlite_dbs_backed_up"], 11)
        self.assertEqual(out["restore_verification"]["verdict"], "VERIFIED")
        self.assertEqual(out["restore_verification"]["dbs_verified"], out["sqlite_dbs_backed_up"])

        # Wrong passphrase MUST fail decryption cleanly
        with self.assertRaises(Exception):
            bkp.verify_backup_archive(Path(out["archive"]), passphrase="WRONG_PASSWORD")

    # --- P1.1 Exact Decimal Commerce Math ---
    def test_09_p11_decimal_cod_and_exchange_policy_truth(self):
        c1 = pol.calculate_cod_terms("1599.00")
        self.assertTrue(c1["full_cod_available"])
        self.assertEqual(c1["advance_inr"], "0.00")

        c2 = pol.calculate_cod_terms("1799.00")
        self.assertFalse(c2["full_cod_available"])
        self.assertEqual(c2["advance_inr"], "179.90")
        self.assertEqual(c2["balance_on_delivery_inr"], "1619.10")

        c3 = pol.calculate_cod_terms("4999.00")
        self.assertEqual(c3["advance_inr"], "499.90")
        self.assertEqual(c3["balance_on_delivery_inr"], "4499.10")

        ex_std = pol.calculate_exchange_fee(is_defective=False, days_since_delivery=5)
        self.assertTrue(ex_std["eligible"])
        self.assertEqual(ex_std["fee_inr"], "100.00")

        ex_def = pol.calculate_exchange_fee(is_defective=True, days_since_delivery=2)
        self.assertTrue(ex_def["eligible"])
        self.assertEqual(ex_def["fee_inr"], "0.00")

        ex_late = pol.calculate_exchange_fee(is_defective=False, days_since_delivery=9)
        self.assertFalse(ex_late["eligible"])

    # --- P1.2 Category-Aware Sizing ---
    def test_10_p12_category_aware_sizing_engine(self):
        # Exact waist match on jeans -> HIGH confidence Size L
        r_j = sizing.recommend_category_size("waist 33 inches", garment_type="jeans")
        self.assertEqual(r_j["category"], "jeans")
        self.assertEqual(r_j["recommended_size"], "L")
        self.assertEqual(r_j["confidence"], "HIGH")
        self.assertFalse(r_j["needs_clarification"])

        # Sports bra with height/weight ONLY -> NEVER guesses blindly!
        r_bra = sizing.recommend_category_size("5'5 55 kg", garment_type="Front-Zip Racerback Sports Bra")
        self.assertEqual(r_bra["category"], "sports_bra")
        self.assertIsNone(r_bra["recommended_size"])
        self.assertTrue(r_bra["needs_clarification"])

        # Jeans with 6 feet 78 kg -> provisional XL + asks waist confirmation
        r_xl = sizing.recommend_category_size("6 feet 78 kg", garment_type="double waist denim")
        self.assertEqual(r_xl["recommended_size"], "XL")
        self.assertTrue(r_xl["needs_clarification"])

    # --- Kill Switch ---
    def test_11_kill_switch_halts_outbound_automation(self):
        os.environ["GRPHX_KILL_SWITCH"] = "1"
        self.assertTrue(tk.is_kill_switch_active())
        ph = "919800112299"
        tk.set_marketing_opt_in(ph, True, db_path=self.tmp_db)
        g = tk.evaluate_whatsapp_send(ph, purpose="CART_RECOVERY", checkout_id="CK-KS", now_dt=datetime(2026, 12, 26, 14, 0, tzinfo=IST), check_legacy_ledgers=False, db_path=self.tmp_db)
        self.assertFalse(g["allowed"])
        self.assertIn("KILL_SWITCH_ACTIVE", g["block_reasons"])

        p_res = poller.poll_once(live=True)
        self.assertEqual(p_res.get("blocked_by"), "KILL_SWITCH_ACTIVE")

    # --- Layer E Observability ---
    def test_12_layer_e_observability_snapshot(self):
        snap = obs.collect_observability_snapshot()
        for key in ("policy_version", "kill_switch_active", "ai_privacy_mode", "webhook_auth_failures", "unsent_queue", "backup", "cloud_egress", "missed_dm_risk"):
            self.assertIn(key, snap)


if __name__ == "__main__":
    unittest.main(verbosity=2)
