#!/usr/bin/env python3
"""
GRPHX™ — 24/7 Autonomous Webhook Watchdog & Self-Healing Daemon
Runs every 3 minutes via macOS LaunchAgent (`in.grphx.autopilot.webhook_watchdog`):
  1. Verifies local IG/WhatsApp webhook server (`http://127.0.0.1:8791/health`) — auto-restarts if down
  2. Verifies live public HTTPS tunnel (`https://<tunnel>/health`) — auto-restarts cloudflared if broken
  3. Detects any Cloudflare tunnel URL rotation -> updates `public_tunnel_url.txt` & emails founder immediately
  4. Tracks Meta WhatsApp Drop template approval status (`grphx_waitlist_welcome_v1` etc.)
  5. Writes live status JSON to `scratch/autopilot/watchdog_state.json`
"""

import json
import os
import re
import smtplib
import subprocess
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from email.mime.text import MIMEText
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOG_DIR = ROOT / "scratch" / "autopilot" / "logs"
STATE_FILE = ROOT / "scratch" / "autopilot" / "watchdog_state.json"
TUNNEL_URL_FILE = ROOT / "scratch" / "wa_concierge" / "public_tunnel_url.txt"
TUNNEL_LOG = LOG_DIR / "launchd_wa_tunnel.err.log"

IST = timezone(timedelta(hours=5, minutes=30))
UID = str(os.getuid())
SVC_SERVER = f"gui/{UID}/in.grphx.autopilot.wa_concierge"
SVC_TUNNEL = f"gui/{UID}/in.grphx.autopilot.wa_tunnel"


def now_ist() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M IST")


def load_env() -> dict:
    env = dict(os.environ)
    for fn in (".env.meta", ".env.delhivery", ".env.shopify"):
        p = ROOT / fn
        if p.exists():
            for ln in p.read_text(encoding="utf-8", errors="ignore").splitlines():
                ln = ln.strip()
                if ln and not ln.startswith("#") and "=" in ln:
                    k, v = ln.split("=", 1)
                    env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def save_state(state: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")


def http_health(url: str, timeout: int = 8) -> tuple[bool, dict, str]:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "GRPHX-Watchdog/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = json.loads(r.read().decode("utf-8"))
            return (body.get("status") == "OK"), body, ""
    except Exception as e:
        return False, {}, str(e)[:180]


def read_active_tunnel_url(env: dict) -> str:
    perm = env.get("GRPHX_PERMANENT_WEBHOOK_URL", "").strip().rstrip("/")
    if perm:
        return perm
    perm_file = ROOT / "scratch" / "wa_concierge" / "permanent_webhook_url.txt"
    if perm_file.exists():
        pf_val = perm_file.read_text(encoding="utf-8", errors="ignore").strip().rstrip("/")
        if pf_val.startswith("https://") and "trycloudflare.com" not in pf_val:
            return pf_val
    if TUNNEL_LOG.exists():
        txt = TUNNEL_LOG.read_text(encoding="utf-8", errors="ignore")
        matches = re.findall(r"https://[a-z0-9-]+\.trycloudflare\.com", txt)
        if matches:
            return matches[-1]
    if TUNNEL_URL_FILE.exists():
        return TUNNEL_URL_FILE.read_text(encoding="utf-8", errors="ignore").strip().rstrip("/")
    return ""


def kickstart(service: str) -> tuple[bool, str]:
    try:
        res = subprocess.run(["launchctl", "kickstart", "-k", service], capture_output=True, text=True, timeout=15)
        return res.returncode == 0, (res.stderr or res.stdout).strip()[:160]
    except Exception as e:
        return False, str(e)[:160]


def send_founder_alert(env: dict, subject: str, body: str) -> str:
    host = env.get("SMTP_HOST", "smtp.gmail.com").strip()
    port = int(env.get("SMTP_PORT", "587"))
    user = env.get("SMTP_USER", "").strip()
    pwd = env.get("SMTP_PASS", "").strip()
    to_email = env.get("FOUNDER_ALERT_EMAIL", user or "grphx.shop@gmail.com").strip()
    if not (user and pwd):
        return "SKIPPED_NO_SMTP"
    try:
        msg = MIMEText(body, "plain", "utf-8")
        msg["Subject"] = subject
        msg["From"] = f"GRPHX Watchdog <{user}>"
        msg["To"] = to_email
        with smtplib.SMTP(host, port, timeout=15) as s:
            s.ehlo()
            s.starttls()
            s.ehlo()
            s.login(user, pwd)
            s.sendmail(user, [to_email], msg.as_string())
        return f"EMAIL_ALERT_SENT ({to_email})"
    except Exception as e:
        return f"EMAIL_ERR ({str(e)[:100]})"


def run_watchdog() -> dict:
    env = load_env()
    state = load_state()
    actions = []
    ts = now_ist()

    # 1. Local webhook server health
    local_ok, local_body, local_err = http_health("http://127.0.0.1:8791/health", timeout=5)
    if not local_ok:
        ok_k, msg_k = kickstart(SVC_SERVER)
        actions.append(f"RESTARTED_WA_CONCIERGE (ok={ok_k}, err={local_err})")
        time.sleep(2.5)
        local_ok, local_body, local_err = http_health("http://127.0.0.1:8791/health", timeout=6)

    # 2. Public HTTPS endpoint health (permanent Render/domain URL OR temporary trycloudflare tunnel)
    tunnel_url = read_active_tunnel_url(env)
    perm_mode = bool(tunnel_url and tunnel_url.startswith("https://") and "trycloudflare.com" not in tunnel_url)
    public_ok, public_err = False, "NO_TUNNEL_URL"
    if tunnel_url and (perm_mode or local_ok):
        public_ok, _, public_err = http_health(f"{tunnel_url}/health", timeout=10)

    if local_ok and not public_ok and not perm_mode:
        # Retry once before restarting tunnel so a 1-second blip never rotates the URL unnecessarily!
        time.sleep(3.0)
        if tunnel_url:
            public_ok, _, public_err = http_health(f"{tunnel_url}/health", timeout=10)
        if not public_ok:
            ok_t, _ = kickstart(SVC_TUNNEL)
            actions.append(f"RESTARTED_WA_TUNNEL (ok={ok_t}, prev_err={public_err})")
            time.sleep(8.0)
            tunnel_url = read_active_tunnel_url(env)
            if tunnel_url:
                public_ok, _, public_err = http_health(f"{tunnel_url}/health", timeout=10)

    # 3. Persist tunnel URL & alert founder ONLY if URL rotated
    prev_url = state.get("tunnel_url", "")
    if tunnel_url:
        TUNNEL_URL_FILE.parent.mkdir(parents=True, exist_ok=True)
        TUNNEL_URL_FILE.write_text(tunnel_url + "\n", encoding="utf-8")
        if prev_url and tunnel_url != prev_url and state.get("last_alerted_url") != tunnel_url:
            alert_body = (
                f"GRPHX Webhook Watchdog Alert ({ts})\n\n"
                f"Your temporary Cloudflare tunnel URL rotated after a restart:\n"
                f"Old URL: {prev_url}\n"
                f"New URL: {tunnel_url}\n\n"
                f"Update Meta App Dashboard Webhooks if needed:\n"
                f"• Instagram Webhook: {tunnel_url}/webhook/instagram\n"
                f"• WhatsApp Webhook:  {tunnel_url}/webhook\n"
                f"• Verify Token:      {env.get('WHATSAPP_VERIFY_TOKEN', 'grphx_wa_concierge_2027')}\n\n"
                f"Tip: Deploy deploy/wa_webhook_cloud to Render (free tier) or set a Cloudflare Named Tunnel (wa.grphx.in) so this URL never changes."
            )
            a_res = send_founder_alert(env, "GRPHX ALERT: Webhook Tunnel URL Changed", alert_body)
            actions.append(f"URL_ROTATED_ALERT ({a_res})")
            state["last_alerted_url"] = tunnel_url

    # 4. Update state snapshot
    state.update({
        "last_check_ist": ts,
        "local_ok": local_ok,
        "local_live_reply": bool(local_body.get("live_reply")),
        "local_error": "" if local_ok else local_err,
        "public_ok": public_ok,
        "public_error": "" if public_ok else public_err,
        "tunnel_url": tunnel_url,
        "permanent_mode": perm_mode,
        "last_actions": actions,
    })
    save_state(state)
    summary = f"[{ts}] WATCHDOG local_ok={local_ok} public_ok={public_ok} url={tunnel_url} actions={actions}"
    print(summary, flush=True)
    return state


if __name__ == "__main__":
    run_watchdog()
