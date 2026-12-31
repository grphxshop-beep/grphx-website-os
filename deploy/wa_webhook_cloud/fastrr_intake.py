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

COD_PATHS={'/webhook/fastrr/transaction':'TRANSACTION','/webhook/fastrr/refund':'REFUND'}
def observation_db(host,kind=None):
    if not host.mounted() or not host.DB.is_file() or host.DB.is_symlink():
        raise RuntimeError()
    path=host.ROOT/('cod-observation-v1.sqlite3' if kind else 'cart-events-v1.sqlite3')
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

def observe_payment(db, doc, index, tag, now):
    import datetime as dt
    db.execute("CREATE TABLE IF NOT EXISTS convert_status(k BLOB PRIMARY KEY, state TEXT NOT NULL, updated INTEGER NOT NULL, seen INTEGER NOT NULL)")
    db.execute("DELETE FROM convert_status WHERE seen<?",(now-30*86400,))
    state='UNMAPPED'
    stamp=0
    k=hmac.digest(index,b'unmapped-v1\0'+tag,'sha256')
    try:
        data=doc.get('data',doc)
        if type(data) is not dict or (data is not doc and any(x in doc for x in ('transaction_id','payment_status','updated_at'))):raise ValueError()
        if any(x in scope for x in ('refund_id','test','is_test','sandbox') for scope in (doc,data)):raise ValueError()
        ref=data['transaction_id']
        if type(ref) not in (str,int) or not re.fullmatch('[A-Za-z0-9_-]{1,128}',str(ref)):raise ValueError()
        raw=data['updated_at']
        if type(raw)!=str or len(raw)>40 or 'T' not in raw:raise ValueError()
        when=dt.datetime.fromisoformat(raw.replace('Z','+00:00'))
        if when.tzinfo is None or not now-30*86400<=when.timestamp()<=now+60:raise ValueError()
        candidate=data['payment_status']
        if type(candidate)!=str:raise ValueError()
        candidate=candidate.strip().upper()
        state=candidate if candidate in ('SUCCESS','FAILED','PENDING') else 'UNKNOWN'
        stamp=int(when.timestamp()*1000000)
        k=hmac.digest(index,b'convert-payment-v1\0'+str(ref).encode(),'sha256')
    except (ValueError,KeyError,OverflowError,OSError):
        pass
    old=db.execute("SELECT state,updated FROM convert_status WHERE k=?",(k,)).fetchone()
    if old:
        if stamp<old[1] or (stamp==old[1] and old[0]==state):return
        if stamp==old[1] or (old[0] in ('SUCCESS','FAILED','CONFLICT') and old[0]!=state):
            state='CONFLICT'
    elif db.execute("SELECT count(*) FROM convert_status").fetchone()[0]>=10000:
        raise RuntimeError()
    db.execute("INSERT OR REPLACE INTO convert_status VALUES(?,?,?,?)",(k,state,stamp,now))

def attach(host):
    original=host.Held.do_POST
    class Receiver(host.Held):
        timeout=15
        def do_POST(self):
            route=self.path.partition('?')[0]
            kind=COD_PATHS.get(route)
            if not kind and route!=PATH:
                return original(self)
            self.close_connection=True
            if self.path!=route or host.cfg('ENABLE_COD_OBSERVE' if kind else 'ENABLE_FASTRR_OBSERVE')!='1':
                return self.answer(404)
            try:
                self.connection.settimeout(8)
                def single(name):
                    values=self.headers.get_all(name,[])
                    if len(values)!=1:raise ValueError()
                    return values[0]
                verifier=host.cfg('FASTRR_'+kind+'_SHA256' if kind else 'FASTRR_CART_SHA256')
                if kind:
                    keys=[host.cfg('FASTRR_'+k+'_SHA256') for k in ('TRANSACTION','REFUND','CART')]
                    if len(set(keys))!=3 or not all(re.fullmatch('[a-f0-9]{64}',v) for v in keys):
                        return self.answer(503)
                if not re.fullmatch('[0-9a-f]{64}',verifier):
                    return self.answer(503)
                token=single('x-auth-token' if kind else 'X-GRPHX-Cart-Token')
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
                if kind:
                    # No payload values or identifiers are stored. Field presence is not payment proof.
                    known=('order_id','shopify_order_id','client_order_id','transaction_id','refund_id',
                           'amount','payment_status','status','currency','created_at','updated_at','data',
                           'invoice_value','shipping_charges','payment_mode','paid_amount','balance_amount')
                    index=hmac.digest(bytes.fromhex(token),b'GRPHX observation v1 '+kind.encode(),'sha256')
                mask=sum(1<<i for i,k in enumerate(known) if k in doc)
                tag=hmac.digest(index,b'cart-observe-v1\0'+host.encode(doc),'sha256')
                if kind:
                    mask|=1<<(20 if kind=='TRANSACTION' else 21)
                try: connection=observation_db(host,kind)
                except Exception:return self.answer(503)
                with closing(connection) as db,db:
                    db.execute("BEGIN IMMEDIATE")
                    db.execute("CREATE TABLE IF NOT EXISTS cart_observation(tag BLOB PRIMARY KEY, received INTEGER NOT NULL, shape INTEGER NOT NULL)")
                    # Expire only transient keyed notification digests. Never prune send claims.
                    now=int(host.time.time())
                    db.execute("DELETE FROM cart_observation WHERE received<?",(now-7*86400,))
                    if kind=="TRANSACTION":observe_payment(db,doc,index,tag,now)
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
