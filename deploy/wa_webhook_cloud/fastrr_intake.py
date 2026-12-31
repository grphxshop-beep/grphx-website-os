"""Staged Fastrr event detector. A notification can only trigger a later read.
No provider event, body, consent or recipient can authorize a reminder here.
"""
import hashlib, hmac, json, re, sqlite3, os, socket, threading
from contextlib import closing

PATH = '/webhook/fastrr/cart'

def unique(items):
    result=dict(items)
    if len(items)!=len(result):
        raise ValueError()
    return result

def invalid(*_):
    raise ValueError()

def observation_db(host):
    if not host.mounted() or not host.DB.is_file() or host.DB.is_symlink():
        raise RuntimeError()
    path=host.ROOT/'cart-events-v1.sqlite3'
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise RuntimeError()
    con=sqlite3.connect(path, timeout=3)
    try:
        con.execute('PRAGMA synchronous=FULL')
        con.execute('PRAGMA max_page_count=1024')
        return con
    except BaseException:
        con.close()
        raise

def attach(host):
    original=host.Held.do_POST
    class Receiver(host.Held):
        timeout=15
        def do_POST(self):
            if self.path.partition('?')[0]!=PATH:
                return original(self)
            self.close_connection=True
            if self.path!=PATH or host.cfg('ENABLE_FASTRR_OBSERVE')!='1':
                return self.answer(404)
            try:
                self.connection.settimeout(8)
                def single(name):
                    values=self.headers.get_all(name,[])
                    if len(values)!=1:raise ValueError()
                    return values[0]
                verifier=host.cfg('FASTRR_CART_SHA256')
                if not re.fullmatch('[0-9a-f]{64}',verifier):
                    return self.answer(503)
                token=single('X-GRPHX-Cart-Token')
                if not re.fullmatch('[0-9a-f]{64}',token) or not hmac.compare_digest(
                        hashlib.sha256(token.encode()).hexdigest(),verifier):
                    return self.answer(403)
                index=hmac.digest(bytes.fromhex(token),b'GRPHX cart observation index v1','sha256')
                if 'Transfer-Encoding' in self.headers or 'Content-Encoding' in self.headers:
                    return self.answer(400)
                if not re.fullmatch(r'application/json(?:[ \t]*;[ \t]*charset[ \t]*=[ \t]*(?:utf-8|"utf-8"))?',single('Content-Type').lower()):
                    return self.answer(415)
                length=single('Content-Length')
                if not re.fullmatch('[1-9][0-9]{0,5}',length) or int(length)>65536:
                    return self.answer(413)
                def expire():
                    try: self.connection.shutdown(socket.SHUT_RD)
                    except OSError: pass
                timer=threading.Timer(10,expire)
                timer.daemon=True
                timer.start()
                try: raw=self.rfile.read(int(length))
                finally: timer.cancel()
                if len(raw)!=int(length):return self.answer(400)
                doc=json.loads(raw.decode(),object_pairs_hook=unique,parse_constant=invalid)
                if type(doc) is not dict or not doc: return self.answer(400)
                # Only retain a bit mask of known fields, never arbitrary keys or values.
                known=('cart_id','customer_email','customer_phone','items','status','abandoned_at',
                       'checkout_id','checkout_url','payment_status','updated_at','consent','data')
                mask=sum(1<<i for i,k in enumerate(known) if k in doc)
                tag=hmac.digest(index,b'cart-observe-v1\0'+host.encode(doc),'sha256')
                try: connection=observation_db(host)
                except Exception:return self.answer(503)
                with closing(connection) as db,db:
                    db.execute("BEGIN IMMEDIATE")
                    db.execute("CREATE TABLE IF NOT EXISTS cart_observation(tag BLOB PRIMARY KEY, received INTEGER NOT NULL, shape INTEGER NOT NULL)")
                    # Expire only transient keyed notification digests. Never prune send claims.
                    now=int(host.time.time())
                    db.execute("DELETE FROM cart_observation WHERE received<?",(now-7*86400,))
                    if not db.execute("SELECT 1 FROM cart_observation WHERE tag=?",(tag,)).fetchone():
                        if db.execute("SELECT COUNT(*) FROM cart_observation").fetchone()[0]>=10000:
                            raise RuntimeError()
                        db.execute("INSERT INTO cart_observation VALUES(?,?,?)",(tag,now,mask))
            except (ValueError,RecursionError,OverflowError):
                return self.answer(400)
            except Exception:
                return self.answer(503)
            return self.answer(200,b'{"status":"held"}')
    return Receiver

def serve(host):
    host.setup()
    host.http.server.ThreadingHTTPServer(("0.0.0.0",int(os.getenv("PORT","8791"))),attach(host)).serve_forever()

if __name__=="__main__":
    import held_ingress
    serve(held_ingress)
