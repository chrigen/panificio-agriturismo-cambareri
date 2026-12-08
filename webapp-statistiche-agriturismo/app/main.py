"""Webapp statistiche dell'Agriturismo L'Antico Carro (dati Easyfatt, sola lettura)."""
import datetime as dt
import decimal
import json
import os
import time
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool

from . import auth, notify, store
from . import queries as Q
from .db import pool, run, wrun

TZ = ZoneInfo("Europe/Rome")
STATIC = Path(__file__).parent / "static"
APP_VERSION = (Path(__file__).parent / "VERSION").read_text().strip()
BUILD = (os.environ.get("RAILWAY_GIT_COMMIT_SHA") or "dev")[:7]
VERSION_ID = f"{APP_VERSION}-{BUILD}"   # cambia a ogni deploy: i telefoni ricaricano l'app

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(auth.router)
app.include_router(notify.router)


@app.on_event("startup")
def _open():
    pool.open(wait=True, timeout=60)
    wrun(store.migrate)
    wrun(auth.bootstrap_owner)
    notify.vapid()
    if os.environ.get("ALERTS", "1") == "1":
        notify.start_scheduler(APP_VERSION)
    if os.environ.get("SELFTEST") == "1":
        import threading
        threading.Thread(target=_selftest, daemon=True).start()


def _selftest():
    """Controllo all'avvio sui dati veri: riepiloghi nei log con prefisso [selftest]."""
    def out(name, val, t0):
        print(f"[selftest] {name} {time.time() - t0:.2f}s " + json.dumps(val, default=_default, ensure_ascii=False)[:4000], flush=True)
    try:
        pool.wait(30)
        today = dt.datetime.now(TZ).date()
        nov = (dt.date(2026, 11, 1), dt.date(2026, 11, 30))
        rsum = lambda r: {k: (r[k]["tot"], r[k].get("coperti"), r[k]["conti"], [(x["nome"], x["tot"], x["conti"], x["coperti"]) for x in r[k]["sub"]]) for k in ("ristorante", "pizzeria", "asporto", "feste", "eventi", "camere")} | {"totale": r["totale"], "ditte": {k: v for k, v in r["ditte"].items() if k != "banco"}, "ditte_banco": [(b["cliente"], b["n"], round(b["tot"])) for b in r["ditte"]["banco"][:15]]}
        checks = [
            ("rip_anno", lambda db: rsum(Q.ripartizione(db, dt.date(2026, 1, 1), today))),
            ("rip_eventi", lambda db: (lambda r: {"ev": {k: r["eventi"][k] for k in ("tot", "pizzeria", "ristorante", "coperti_pizzeria", "coperti_ristorante", "adulti", "bambini", "conti")}, "lista": [(e["giorno"], e["nome"], e["gruppo"], e["tot"], e["adulti"], e["bambini"], e["coperti"], e["pizzeria"]) for e in r["eventi_lista"][:12]], "camere": [(c["nome"], c["struttura"], c["conti"], c["tot"], c["mezza_pensione"], c["extra"]) for c in r["camere_lista"][:12]]})(Q.ripartizione(db, dt.date(2026, 1, 1), today))),
            ("rid_21nov", lambda db: {k: v for k, v in Q.riduzioni(db, dt.date(2026, 11, 21), dt.date(2026, 11, 21)).items() if k != "conti_offerti"} | {"oggi": Q.kpi(db, dt.date(2026, 11, 21), dt.date(2026, 11, 21))["incasso"]}),
            ("rid_anno", lambda db: (lambda r: {k: r[k] for k in ("omaggi", "sconti", "arrotondamenti")} | {"offerti": [(o["giorno"], o["cliente"], o["tot"], o["lordo"]) for o in r["conti_offerti"][:10]]})(Q.riduzioni(db, dt.date(2026, 1, 1), today))),
            ("rip_feste", lambda db: [(f["nome"], [str(g) for g in f["giorni"]], f["conti"], f["coperti"], f["adulti"], f["bambini"], f["tot"]) for f in Q.ripartizione(db, dt.date(2026, 1, 1), today)["feste_lista"]]),
            ("rip_nov", lambda db: rsum(Q.ripartizione(db, dt.date(2026, 11, 1), dt.date(2026, 11, 30)))),
            ("rip_7dic", lambda db: rsum(Q.ripartizione(db, dt.date(2026, 12, 7), dt.date(2026, 12, 7)))),
            ("kpi_anno", lambda db: Q.kpi(db, dt.date(2026, 1, 1), today)["incasso"]),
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


# ---------------------------------------------------------------- accesso e permessi

PUBLIC = ("/login", "/manifest.webmanifest", "/sw.js", "/healthz", "/api/version", "/favicon.ico")
# sezioni che danno accesso a ciascuna API dei dati (basta averne una)
API_SECTIONS = {
    "/api/oggi": {"oggi"},
    "/api/andamento": {"andamento"},
    "/api/reparti": {"andamento"},
    "/api/grafici": {"grafici"},
    "/api/menu": {"vendite"},
    "/api/vendite": {"vendite"},
    "/api/conti": {"oggi", "andamento", "vendite", "altro"},
    "/api/conto/": {"oggi", "andamento", "vendite", "altro", "fatture"},
    "/api/fatture": {"fatture"},
    "/api/ricevute": {"fatture"},
    "/api/fornitore": {"fatture"},
    "/api/costi": {"fatture"},
    "/api/fornitori/": {"fatture"},
    "/api/altro": {"altro"},
}


def _allowed(path, u):
    for prefix, secs in API_SECTIONS.items():
        if path == prefix or path.startswith(prefix if prefix.endswith("/") else prefix + "/"):
            return bool(secs & set(auth.sections_of(u)))
    return True


def _same_origin(request):
    origin = request.headers.get("origin")
    if not origin:
        return True
    return origin == f"{request.url.scheme}://{request.url.netloc}"


@app.middleware("http")
async def guard(request: Request, call_next):
    path = request.url.path
    if path.startswith("/static/") or path in ("/healthz", "/api/version"):
        return await call_next(request)
    if request.method not in ("GET", "HEAD"):
        # difesa CSRF: solo JSON e solo dalla stessa origine
        if not request.headers.get("content-type", "").startswith("application/json") or not _same_origin(request):
            return JSONResponse({"error": "richiesta non consentita"}, status_code=403)
    try:
        u = await run_in_threadpool(auth.current, request)
    except Exception as e:  # noqa: BLE001 - DB non raggiungibile
        print(f"[guard] {e!r}", flush=True)
        return JSONResponse({"error": "servizio non disponibile"}, status_code=503)
    request.state.sess = u
    public = path in PUBLIC or path.startswith("/api/auth/")
    if not public:
        if not u or u.get("stage") != "full":
            if path.startswith("/api/"):
                return JSONResponse({"error": "login"}, status_code=401)
            return RedirectResponse("/login", status_code=303)
        if path.startswith("/api/") and not _allowed(path, u):
            return JSONResponse({"error": "Sezione non disponibile per il tuo utente."}, status_code=403)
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
def login_page(request: Request):
    u = getattr(request.state, "sess", None)
    if u and u.get("stage") == "full":
        return RedirectResponse("/", status_code=303)
    return HTMLResponse(LOGIN_HTML, headers=NO_CACHE)


@app.get("/logout")
def logout(request: Request):
    tok = request.cookies.get(auth.COOKIE)
    if tok:
        wrun(lambda db: db.exec("DELETE FROM app.sessions WHERE token_hash = %(h)s", {"h": auth.hash_token(tok)}))
    resp = RedirectResponse("/login", status_code=303)
    resp.delete_cookie(auth.COOKIE, path="/")
    resp.delete_cookie(auth.ORIG_COOKIE, path="/")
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
    return Response(SW_JS, media_type="text/javascript", headers={**NO_CACHE, "Service-Worker-Allowed": "/"})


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
    return js(cached(f"oggi:{g}", lambda: run(lambda db: {**Q.oggi(db, g), "ripartizione": Q.ripartizione(db, g, g), "riduzioni": Q.riduzioni(db, g, g)})))


@app.get("/api/reparti")
def api_reparti(anno: int = None):
    """Quadro per reparto di un anno (fino a oggi se è l'anno in corso), con lo stesso periodo dell'anno prima."""
    oggi = dt.datetime.now(TZ).date()
    y = anno or oggi.year
    if y < 2000 or y > oggi.year:
        raise HTTPException(400, "anno non valido")
    dal, al = dt.date(y, 1, 1), min(dt.date(y, 12, 31), oggi)
    pdal = dt.date(y - 1, 1, 1)
    pal = al.replace(year=y - 1) if not (al.month == 2 and al.day == 29) else dt.date(y - 1, 2, 28)

    def build(db):
        cur = Q.ripartizione(db, dal, al)
        prev = Q.ripartizione(db, pdal, pal)
        for r in (cur, prev):
            r.pop("eventi_lista", None)
            r.pop("camere_lista", None)
            r["ditte"].pop("banco", None)
        return {"anno": y, "dal": dal, "al": al, "prev_dal": pdal, "prev_al": pal, "cur": cur, "prev": prev,
                "kpi": Q.kpi(db, dal, al), "kpi_prev": Q.kpi(db, pdal, pal)}
    return js(cached(f"reparti:{y}:{al}", lambda: run(build)))


@app.get("/api/andamento")
def api_andamento(dal: str = None, al: str = None):
    d, a = _range(dal, al)

    def build(db):
        return {
            "dal": d, "al": a,
            "kpi": Q.kpi_with_prev(db, d, a),
            "iva": Q.iva(db, d, a),
            "ripartizione": Q.ripartizione(db, d, a),
            "riduzioni": Q.riduzioni(db, d, a),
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
    return js(cached(f"vendite:{d}:{a}", lambda: run(lambda db: {**Q.vendite(db, d, a), "ripartizione": Q.ripartizione(db, d, a), "riduzioni": Q.riduzioni(db, d, a)})))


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
