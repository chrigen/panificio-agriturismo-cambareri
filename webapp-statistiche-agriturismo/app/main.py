"""Webapp statistiche dell'Agriturismo L'Antico Carro (dati Easyfatt, sola lettura)."""
import datetime as dt
import decimal
import hashlib
import hmac
import json
import os
import time
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from . import queries as Q

TZ = ZoneInfo("Europe/Rome")
STATIC = Path(__file__).parent / "static"
APP_PASSWORD = os.environ.get("APP_PASSWORD", "")
PREVIEW_TOKEN = os.environ.get("PREVIEW_TOKEN", "")
SECRET = (os.environ.get("SECRET_KEY") or hashlib.sha256(("ac:" + APP_PASSWORD).encode()).hexdigest()).encode()
COOKIE = "ac_sess"
APP_VERSION = (Path(__file__).parent / "VERSION").read_text().strip()
BUILD = (os.environ.get("RAILWAY_GIT_COMMIT_SHA") or "dev")[:7]
VERSION_ID = f"{APP_VERSION}-{BUILD}"   # cambia a ogni deploy: i telefoni ricaricano l'app
SESSION_DAYS = 90

pool = ConnectionPool(os.environ["DATABASE_URL"], min_size=1, max_size=4, open=False,
                      kwargs={"row_factory": dict_row, "autocommit": False})
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.on_event("startup")
def _open():
    pool.open(wait=False)
    if os.environ.get("SELFTEST") == "1":
        import threading
        threading.Thread(target=_selftest, daemon=True).start()


def _selftest():
    """Controllo all'avvio sui dati veri: riepiloghi nei log con prefisso [selftest]."""
    def out(name, val, t0):
        print(f"[selftest] {name} {time.time() - t0:.2f}s " + json.dumps(val, default=_default, ensure_ascii=False)[:2500], flush=True)
    try:
        pool.wait(30)
        today = dt.datetime.now(TZ).date()
        nov = (dt.date(2026, 11, 1), dt.date(2026, 11, 30))
        checks = [
            ("ultimo_giorno", lambda db: Q.ultimo_giorno_con_vendite(db, today)),
            ("grafici_anni", lambda db: Q.grafici(db, today)["anni"]),
            ("fatture_anno", lambda db: {k: v for k, v in Q.fatture(db, dt.date(today.year, 1, 1), today).items() if k in ("cur", "prev")}),
            ("fatture_clienti", lambda db: [(r["k"], r["fatture"], round(r["totale"])) for r in Q.fatture(db, dt.date(today.year, 1, 1), today)["clienti"][:12]]),
            ("fornitori_storico", lambda db: [(f["k"], f["idanagr"], (lambda h: (len(h["registrate"]), len(h["sdi"]), [(a["anno"], round(a["sdi"]), round(a["registrate"])) for a in h["anni"]]))(Q.fornitore(db, f["idanagr"], f["k"]))) for f in Q.costi(db, dt.date(today.year, 1, 1), today)["fornitori"][:4]]),
            ("ricevute_anno", lambda db: (lambda r: {"cur": r["cur"], "top": [(f["k"], f["fatture"], round(f["totale"]), f["senza_imponibile"]) for f in r["fornitori"][:8]]})(Q.ricevute(db, dt.date(today.year, 1, 1), today))),
            ("vendite_oggi", lambda db: (lambda v: {"kpi": {k: v["kpi"][k] for k in ("conti", "incasso", "netto", "coperti")}, "top": [(r["k"], r["qta"], round(r["totale"], 2)) for r in v["prodotti"][:10]], "conti": len(v["conti"])})(Q.vendite(db, Q.ultimo_giorno_con_vendite(db, today), Q.ultimo_giorno_con_vendite(db, today)))),
            ("fatture_scartate", lambda db: len(Q.fatture(db, dt.date(today.year, 1, 1), today)["scartate"])),
            ("kpi_nov", lambda db: Q.kpi_with_prev(db, *nov)),
            ("serie_nov", lambda db: [(p["b"], round(p["incasso"]), p["coperti"]) for p in Q.series(db, *nov)["points"]][:31]),
            ("settimana_anno", lambda db: Q.weekdays(db, dt.date(2026, 1, 1), today)),
            ("servizi_anno", lambda db: Q.breakdown(db, dt.date(2026, 1, 1), today, "servizio")),
            ("canali_anno", lambda db: Q.breakdown(db, dt.date(2026, 1, 1), today, "canale")),
            ("categorie_anno", lambda db: Q.categorie(db, dt.date(2026, 1, 1), today)),
            ("piatti_anno", lambda db: [(r["k"], r["categoria"], r["qta"], round(r["incasso"])) for r in Q.piatti(db, dt.date(2026, 1, 1), today)[:40]]),
            ("non_venduti", lambda db: Q.non_venduti(db, dt.date(2026, 1, 1), today)[:30]),
            ("costi_anno", lambda db: {k: v for k, v in Q.costi(db, dt.date(2026, 1, 1), today).items() if k in ("cur", "prev", "incassi_netto")}),
            ("da_pagare", lambda db: len(Q.costi(db, today, today)["da_pagare"])),
            ("crediti", lambda db: [(r["giorno"], r["cliente"], r["dasaldare"]) for r in Q.crediti(db)[:15]]),
            ("eventi_anno", lambda db: [(r["giorno"], r["cliente"], r["tot"], r["coperti"]) for r in Q.eventi(db, dt.date(2026, 1, 1), today)[:15]]),
            ("oggi", lambda db: {k: v for k, v in Q.oggi(db, Q.ultimo_giorno_con_vendite(db, today)).items() if k in ("giorno", "kpi", "mtd", "ytd", "ytd_prev")}),
        ]
        for name, fn in checks:
            t0 = time.time()
            out(name, run(fn), t0)
    except Exception as e:
        print(f"[selftest] ERRORE {e!r}", flush=True)


class DB:
    """Connessione in transazione di sola lettura."""

    def __init__(self, conn):
        self.c = conn

    def all(self, sql, params):
        with self.c.cursor() as cur:
            cur.execute(sql, params)
            return [dict(r) for r in cur.fetchall()]

    def one(self, sql, params):
        rows = self.all(sql, params)
        return rows[0] if rows else None


def run(fn, *args):
    with pool.connection() as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        conn.execute("SET LOCAL statement_timeout = '20s'")
        try:
            return fn(DB(conn), *args)
        finally:
            conn.rollback()


# ---------------------------------------------------------------- cache

_cache = {}
_version = {"v": None, "checked": 0.0}


def data_version():
    """Cambia a ogni sincronizzazione riuscita: invalida la cache."""
    now = time.time()
    if now - _version["checked"] > 30:
        def q(db):
            r = db.one("SELECT max(id) AS v FROM sync_meta.runs WHERE status = 'ok'", {})
            return r["v"]
        _version["v"] = run(q)
        _version["checked"] = now
    return _version["v"]


def cached(key, fn):
    v = data_version()
    hit = _cache.get(key)
    if hit and hit[0] == v:
        return hit[1]
    val = fn()
    if len(_cache) > 500:
        _cache.clear()
    _cache[key] = (v, val)
    return val


# ---------------------------------------------------------------- json

def _default(o):
    if isinstance(o, decimal.Decimal):
        return float(o)
    if isinstance(o, (dt.date, dt.datetime)):
        return o.isoformat()
    raise TypeError(type(o))


def js(data):
    return Response(json.dumps(data, default=_default, ensure_ascii=False), media_type="application/json",
                    headers={"Cache-Control": "no-store"})


# ---------------------------------------------------------------- accesso

def _sign(exp):
    return hmac.new(SECRET, f"ok:{exp}".encode(), hashlib.sha256).hexdigest()


def authorized(request: Request):
    if PREVIEW_TOKEN and hmac.compare_digest(request.headers.get("x-preview-token", ""), PREVIEW_TOKEN):
        return True
    raw = request.cookies.get(COOKIE, "")
    try:
        exp, sig = raw.split(".", 1)
        return int(exp) > time.time() and hmac.compare_digest(sig, _sign(exp))
    except ValueError:
        return False


@app.middleware("http")
async def guard(request: Request, call_next):
    path = request.url.path
    public = path in ("/login", "/manifest.webmanifest", "/sw.js", "/healthz", "/api/version") or path.startswith("/static/")
    if not public and not authorized(request):
        if path.startswith("/api/"):
            return JSONResponse({"error": "login"}, status_code=401)
        return RedirectResponse("/login", status_code=303)
    resp = await call_next(request)
    resp.headers["X-Robots-Tag"] = "noindex, nofollow"
    return resp


def _page(name):
    return (STATIC / name).read_text(encoding="utf-8").replace("{{V}}", VERSION_ID).replace("{{VERSION}}", APP_VERSION).replace("{{BUILD}}", BUILD)


LOGIN_HTML = _page("login.html")
INDEX_HTML = _page("index.html")
SW_JS = _page("sw.js")
NO_CACHE = {"Cache-Control": "no-cache, no-store, must-revalidate"}


@app.get("/login", response_class=HTMLResponse)
def login_page(err: int = 0):
    msg = ""
    if not APP_PASSWORD:
        msg = "Accesso non ancora configurato: imposta la variabile APP_PASSWORD su Railway."
    elif err:
        msg = "Password non corretta."
    return HTMLResponse(LOGIN_HTML.replace("{{MSG}}", msg), headers=NO_CACHE)


_fails = {"n": 0, "until": 0.0}


@app.post("/login")
def login(password: str = Form("")):
    if time.time() < _fails["until"]:
        time.sleep(1)
        return RedirectResponse("/login?err=1", status_code=303)
    if APP_PASSWORD and hmac.compare_digest(password.encode(), APP_PASSWORD.encode()):
        _fails["n"] = 0
        exp = str(int(time.time()) + SESSION_DAYS * 86400)
        resp = RedirectResponse("/", status_code=303)
        resp.set_cookie(COOKIE, f"{exp}.{_sign(exp)}", max_age=SESSION_DAYS * 86400,
                        httponly=True, secure=True, samesite="lax")
        return resp
    _fails["n"] += 1
    if _fails["n"] >= 5:
        _fails["until"] = time.time() + 60
        _fails["n"] = 0
    time.sleep(0.5)
    return RedirectResponse("/login?err=1", status_code=303)


@app.get("/logout")
def logout():
    resp = RedirectResponse("/login", status_code=303)
    resp.delete_cookie(COOKIE)
    return resp


# ---------------------------------------------------------------- pagine

@app.get("/healthz")
def healthz():
    return {"ok": True}


@app.get("/")
def index():
    return HTMLResponse(INDEX_HTML, headers=NO_CACHE)


@app.get("/api/version")
def api_version():
    return JSONResponse({"version": APP_VERSION, "build": BUILD, "id": VERSION_ID}, headers=NO_CACHE)


@app.get("/manifest.webmanifest")
def manifest():
    return FileResponse(STATIC / "manifest.webmanifest", media_type="application/manifest+json", headers=NO_CACHE)


@app.get("/sw.js")
def sw():
    return Response(SW_JS, media_type="text/javascript", headers=NO_CACHE)


app.mount("/static", StaticFiles(directory=STATIC), name="static")


# ---------------------------------------------------------------- api

def _date(s, default):
    if not s:
        return default
    try:
        return dt.date.fromisoformat(s)
    except ValueError:
        raise HTTPException(400, "data non valida")


def _range(dal, al):
    today = dt.datetime.now(TZ).date()
    a = _date(al, today)
    d = _date(dal, a - dt.timedelta(days=29))
    if d > a:
        d, a = a, d
    if (a - d).days > 366 * 8:
        raise HTTPException(400, "periodo troppo lungo")
    return d, a


@app.get("/api/meta")
def api_meta():
    def build(db):
        r = dict(Q.meta(db))
        r["primo_anno"] = Q.primo_anno(db)
        return r
    return js(cached("meta", lambda: run(build)))


@app.get("/api/oggi")
def api_oggi(giorno: str = None):
    today = dt.datetime.now(TZ).date()
    if giorno:
        g = _date(giorno, today)
    else:
        g = cached(f"last:{today}", lambda: run(Q.ultimo_giorno_con_vendite, today)) or today
    return js(cached(f"oggi:{g}", lambda: run(Q.oggi, g)))


@app.get("/api/andamento")
def api_andamento(dal: str = None, al: str = None):
    d, a = _range(dal, al)

    def build(db):
        return {
            "dal": d, "al": a,
            "kpi": Q.kpi_with_prev(db, d, a),
            "serie": Q.series(db, d, a),
            "settimana": Q.weekdays(db, d, a),
            "heatmap": Q.heatmap(db, d, a),
            "servizi": Q.breakdown(db, d, a, "servizio"),
            "canali": Q.breakdown(db, d, a, "canale"),
            "pagamenti": Q.breakdown(db, d, a, "pagamento"),
            "top_giorni": Q.top_days(db, d, a),
        }
    return js(cached(f"and:{d}:{a}", lambda: run(build)))


@app.get("/api/menu")
def api_menu(dal: str = None, al: str = None, categoria: str = None):
    d, a = _range(dal, al)

    def build(db):
        return {"dal": d, "al": a, "categorie": Q.categorie(db, d, a),
                "piatti": Q.piatti(db, d, a, categoria), "non_venduti": Q.non_venduti(db, d, a)}
    return js(cached(f"menu:{d}:{a}:{categoria}", lambda: run(build)))


@app.get("/api/costi")
def api_costi(dal: str = None, al: str = None):
    d, a = _range(dal, al)
    return js(cached(f"costi:{d}:{a}", lambda: run(Q.costi, d, a)))


@app.get("/api/conti")
def api_conti(dal: str = None, al: str = None, q: str = None, canale: str = None):
    d, a = _range(dal, al)
    q = (q or "").strip()[:60] or None
    return js(run(Q.conti, d, a, q, canale))


@app.get("/api/conto/{iddoc}")
def api_conto(iddoc: int):
    r = run(Q.conto, iddoc)
    if not r:
        raise HTTPException(404, "conto non trovato")
    return js(r)


@app.get("/api/fatture")
def api_fatture(dal: str = None, al: str = None):
    d, a = _range(dal, al)
    return js(cached(f"fatture:{d}:{a}", lambda: run(Q.fatture, d, a)))


@app.get("/api/fatture/cliente")
def api_fatture_cliente(key: str):
    key = key.strip()[:200]
    return js(cached(f"fattcli:{key}", lambda: run(Q.fatture_cliente, key)))


@app.get("/api/fornitore")
def api_fornitore(id: int = None, nome: str = None):
    if id is None and not nome:
        raise HTTPException(400, "fornitore mancante")
    nome = (nome or "").strip()[:200] or None
    return js(cached(f"forn:{id}:{nome}", lambda: run(Q.fornitore, id, nome)))


@app.get("/api/ricevute")
def api_ricevute(dal: str = None, al: str = None):
    d, a = _range(dal, al)
    return js(cached(f"ricevute:{d}:{a}", lambda: run(Q.ricevute, d, a)))


@app.get("/api/ricevute/fornitore")
def api_ricevute_fornitore(key: str):
    key = key.strip()[:200]
    return js(cached(f"ricforn:{key}", lambda: run(Q.ricevute_fornitore, key)))


@app.get("/api/vendite")
def api_vendite(dal: str = None, al: str = None):
    d, a = _range(dal, al)
    return js(cached(f"vendite:{d}:{a}", lambda: run(Q.vendite, d, a)))


@app.get("/api/vendite/prodotto")
def api_vendite_prodotto(nome: str, dal: str = None, al: str = None):
    d, a = _range(dal, al)
    nome = nome[:300]
    return js(cached(f"vprod:{d}:{a}:{nome}", lambda: run(Q.vendite_prodotto, d, a, nome)))


@app.get("/api/grafici")
def api_grafici():
    today = dt.datetime.now(TZ).date()
    return js(cached(f"grafici:{today}", lambda: run(Q.grafici, today)))


@app.get("/api/altro")
def api_altro(dal: str = None, al: str = None):
    d, a = _range(dal, al)

    def build(db):
        return {"dal": d, "al": a, "eventi": Q.eventi(db, d, a), "camere": Q.camere(db, d, a),
                "crediti": Q.crediti(db), "meta": Q.meta(db)}
    return js(cached(f"altro:{d}:{a}", lambda: run(build)))
