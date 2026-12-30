"""Receive-only Meta ingress during the E07 cutover. No outbound dispatcher."""
import hashlib, hmac, json, os, sqlite3, time, urllib.parse, http.server
from contextlib import closing
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ROUTES = {"/webhook": "whatsapp_business_account", "/webhook/instagram": "instagram"}
ROOT = Path("/var/data")
DB = ROOT / "dm-intake.sqlite3"

def cfg(k):
    return os.getenv(k,"").strip().strip('"').strip("'")

def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",",":"), allow_nan=False).encode()

def require(x):
    if not x:
        raise ValueError("invalid input")

def events(channel, body):
    require(body["object"] == channel and isinstance(body["entry"],list) and body["entry"])
    for entry in body["entry"]:
        if channel == "instagram":
            owner = cfg("IG_USER_ID")
            require(owner and str(entry["id"]) == owner)
            for change in entry.get("changes", []):
                if change.get("field") == "comments":
                    comment = change["value"]
                    yield (channel,owner,"comment",str(comment["id"])),comment
            for ev in entry.get("messaging", []):
                msg = ev.get("message") or ev.get("postback") or {}
                if msg.get("is_echo") or str(ev.get("sender",{}).get("id")) == owner:
                    continue
                require(str(ev["recipient"]["id"]) == owner)
                if not msg:
                    for kind in ("read","delivery","reaction"):
                        if kind in ev:
                            stamp=hashlib.sha256(encode(ev)).hexdigest()
                            yield (channel,owner,kind,stamp), ev
                    continue
                sender = str(ev["sender"]["id"])
                require(sender.isdigit())
                yield (channel,owner,"in",msg["mid"]), [sender,ev["timestamp"],msg]
        else:
            waba = cfg("WHATSAPP_WABA_ID")
            require(waba and str(entry["id"]) == waba)
            for change in entry["changes"]:
                if change.get("field") != "messages":
                    continue
                val = change["value"]
                owner = cfg("WHATSAPP_PHONE_NUMBER_ID")
                require(owner and str(val["metadata"]["phone_number_id"]) == owner)
                for msg in val.get("messages",[]):
                    require(str(msg["from"]).isdigit() and msg["timestamp"])
                    yield (channel,owner,"in",msg["id"]), msg
                for status in val.get("statuses",[]):
                    require(status["status"] and status["recipient_id"])
                    yield (channel,owner,"status",status["status"],status["id"]),status

def mounted():
    return os.path.ismount(ROOT) or any(line.split()[4]==str(ROOT) for line in Path("/proc/self/mountinfo").read_text().splitlines())

def connect():
    require(mounted() and DB.is_file() and not DB.is_symlink())
    con=sqlite3.connect(DB.as_uri()+"?mode=rw",uri=True,timeout=6)
    con.execute("PRAGMA synchronous=FULL")
    return con

def setup():
    global cipher, index_key
    os.umask(0o077)
    require(mounted() and cfg("GRPHX_KILL_SWITCH")=="1" and cfg("ENABLE_EMBEDDED_IG_POLLER")=="0")
    seed=cfg("DM_STORAGE_KEY").encode()
    require(len(seed)>=32 and cfg("META_APP_SECRET") and cfg("IG_USER_ID") and cfg("WHATSAPP_PHONE_NUMBER_ID") and cfg("WHATSAPP_WABA_ID"))
    cipher=AESGCM(hmac.digest(seed,b"encryption-v1","sha256"))
    index_key=hmac.digest(seed,b"index-v1","sha256")
    marker=ROOT/"dm-initialized"
    if not DB.exists():
        require(not marker.exists())
        DB.touch(mode=0o600,exist_ok=False)
    with closing(connect()) as con,con:
        require(con.execute("PRAGMA quick_check").fetchall()==[("ok",)])
        con.execute("BEGIN IMMEDIATE")
        con.execute("CREATE TABLE IF NOT EXISTS journal (id BLOB PRIMARY KEY, fingerprint BLOB NOT NULL, received INTEGER NOT NULL, encrypted BLOB NOT NULL)")
        con.execute("CREATE TABLE IF NOT EXISTS identity (id INTEGER PRIMARY KEY CHECK(id=1), pin BLOB NOT NULL)")
        pin=hmac.digest(index_key,b"storage-v1","sha256")
        if not marker.exists():
            con.execute("INSERT OR IGNORE INTO identity VALUES(1,?)",(pin,))
        require(con.execute("SELECT pin FROM identity").fetchone()==(pin,))
    marker.touch(mode=0o600)

def record(channel,raw,signature):
    secret=cfg("IG_APP_SECRET") if channel=="instagram" and "IG_APP_SECRET" in os.environ else cfg("META_APP_SECRET")
    if not secret or not hmac.compare_digest(signature.encode(),b"sha256="+hmac.digest(secret.encode(),raw,"sha256").hex().encode()):
        raise PermissionError()
    with closing(connect()) as con, con:
        con.execute("BEGIN IMMEDIATE")
        for key,doc in events(channel,json.loads(raw)):
            require(isinstance(key[-1],str) and key[-1].strip())
            ref=hmac.digest(index_key,encode(key),"sha256")
            data=encode([key,doc])
            fp=hmac.digest(index_key,data,"sha256")
            prior=con.execute("SELECT fingerprint FROM journal WHERE id=?",(ref,)).fetchone()
            if prior:
                if prior[0]!=fp:
                    raise RuntimeError("conflicting replay")
                continue
            nonce=os.urandom(12)
            con.execute("INSERT INTO journal VALUES(?,?,?,?)",(ref,fp,int(time.time()),nonce+cipher.encrypt(nonce,data,ref)))

class Held(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def answer(self,status,data=b""):
        self.send_response(status)
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Type","text/plain" if data.isdigit() else "application/json")
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        path,_,query=self.path.partition("?")
        if path=="/health":
            try:
                with closing(connect()) as con:
                    con.execute("SELECT id FROM journal LIMIT 1").fetchone()
                return self.answer(200,encode(dict(status="OK",service="grphx-whatsapp-concierge",mode="receive-only",live_reply=False,kill_switch_active=True,cloud_inbox_mount_ready=True)))
            except Exception:
                return self.answer(503)
        if path not in ROUTES: return self.answer(404)
        q=urllib.parse.parse_qs(query,keep_blank_values=True)
        expected=cfg("DM_VERIFY_TOKEN").encode()
        if (expected and q.get("hub.mode")==["subscribe"] and len(q.get("hub.verify_token",[]))==1
            and hmac.compare_digest(expected,q["hub.verify_token"][0].encode()) and len(q.get("hub.challenge",[]))==1
            and q["hub.challenge"][0].encode().isdigit()):
            return self.answer(200,q["hub.challenge"][0].encode())
        self.answer(403)
    def do_POST(self):
        path=self.path.partition("?")[0]
        if path in {"/webhook/delhivery","/webhook/shopify"}: return self.answer(503)
        if path not in ROUTES: return self.answer(404)
        try:
            self.connection.settimeout(10)
            require(len(self.headers.get_all("Content-Length",[]))==1 and "Transfer-Encoding" not in self.headers)
            size=int(self.headers["Content-Length"])
            if not 0<size<=262144: return self.answer(413)
            raw=self.rfile.read(size)
            require(len(raw)==size and len(self.headers.get_all("X-Hub-Signature-256",[]))==1)
            record(ROUTES[path],raw,self.headers["X-Hub-Signature-256"])
        except PermissionError: return self.answer(403)
        except (ValueError,TypeError,AttributeError,KeyError): return self.answer(400)
        except Exception: return self.answer(503)
        self.answer(200,b'{"status":"held"}')

if __name__=="__main__":
    class Maintenance(Held):
        def do_GET(self):
            if self.path=="/health": return self.answer(200,b'{"mode":"maintenance","live_reply":false,"kill_switch_active":true}')
            self.answer(503)
        def do_POST(self): self.answer(503)
    Held=Maintenance
    http.server.ThreadingHTTPServer(("0.0.0.0",int(os.getenv("PORT","8791"))),Held).serve_forever()
