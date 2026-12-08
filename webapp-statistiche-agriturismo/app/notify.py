"""Notifiche push (Web Push con chiavi VAPID salvate nel DB), centro notifiche e avvisi automatici.

Avvisi
- riepilogo  : riepilogo della giornata precedente, ogni mattina (solo proprietario)
- fatture    : fattura /A scartata dallo SdI
- fornitori  : nuova fattura da un fornitore seguito
- sistema    : l'archivio di Easyfatt non si aggiorna da più di 30 ore (proprietario e amministratori)
- app        : nuova versione dell'app con le novità (tutti)
"""
import base64
import datetime as dt
import json
import os
import threading
import time
from zoneinfo import ZoneInfo

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi import APIRouter, HTTPException, Request

from . import queries as Q
from . import store
from .auth import body, need, sections_of
from .db import run, wrun

router = APIRouter()
TZ = ZoneInfo("Europe/Rome")
# contatto per i servizi push (Apple/Google): un indirizzo https o mailto, da variabile d'ambiente
VAPID_SUBJECT = os.environ.get("VAPID_SUBJECT") or "https://webapp-statistiche-production.up.railway.app"
RIEPILOGO_ORA = os.environ.get("RIEPILOGO_ORA", "07:30")
STALE_HOURS = 30
_vapid = {}


# ---------------------------------------------------------------- chiavi VAPID (create una volta, mai rigenerate)

def vapid():
    if _vapid:
        return _vapid

    def get(db):
        v = store.get_setting(db, "vapid")
        if not v:
            key = ec.generate_private_key(ec.SECP256R1())
            pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                    serialization.NoEncryption()).decode()
            pub = key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
            v = {"private_pem": pem, "public": base64.urlsafe_b64encode(pub).rstrip(b"=").decode()}
            store.set_setting(db, "vapid", v)
        return v
    _vapid.update(wrun(get))
    return _vapid


# ---------------------------------------------------------------- visibilità

def channels_for(u):
    secs = set(sections_of(u))
    return [c for c, (_, s) in store.CHANNELS.items() if s is None or s in secs]


VIS_SQL = """(%(ruolo)s = 'owner' OR (NOT e.owner_only AND (%(ruolo)s = 'admin'
             OR (NOT e.admin_only AND e.channel = ANY(%(chs)s)))))"""


def vis_params(u):
    return {"ruolo": u["ruolo"], "chs": channels_for(u), "uid": u["id"]}


def can_see(u, ev):
    if u["ruolo"] == "owner":
        return True
    if ev["owner_only"]:
        return False
    if u["ruolo"] == "admin":
        return True
    return not ev["admin_only"] and ev["channel"] in channels_for(u)


# ---------------------------------------------------------------- eventi e invio push

def emit(channel, type_, title, body_, url="/#notifiche", dedupe=None, admin_only=False, owner_only=False, data=None):
    """Crea l'evento (una sola volta per dedupe) e lo manda ai telefoni iscritti."""
    def go(db):
        return db.one("""INSERT INTO app.events (channel, type, title, body, url, dedupe_key, admin_only, owner_only, data)
                         VALUES (%(c)s, %(t)s, %(ti)s, %(b)s, %(u)s, %(d)s, %(ao)s, %(oo)s, %(data)s)
                         ON CONFLICT (dedupe_key) DO NOTHING RETURNING *""",
                      {"c": channel, "t": type_, "ti": title, "b": body_, "u": url, "d": dedupe, "ao": admin_only,
                       "oo": owner_only, "data": json.dumps(data) if data is not None else None})
    ev = wrun(go)
    if ev:
        print(f"[avvisi] {channel}: {title}", flush=True)
        push_event(ev)
    return ev


def push_event(ev, only_user=None):
    from py_vapid import Vapid01
    from pywebpush import WebPushException, webpush

    key = Vapid01.from_pem(vapid()["private_pem"].encode())

    def subs(db):
        return db.all("""SELECT s.*, u.ruolo, u.sections, u.push_muted_channels FROM app.push_subscriptions s
                         JOIN app.users u ON u.id = s.user_id WHERE u.active AND NOT u.must_change_password""")
    sent, gone = 0, []
    for s in wrun(subs):
        if only_user and s["user_id"] != only_user:
            continue
        if not only_user and (not can_see(s, ev) or ev["channel"] in (s["push_muted_channels"] or [])):
            continue
        payload = json.dumps({"title": ev["title"], "body": ev["body"], "url": ev.get("url") or "/#notifiche",
                              "tag": f"ev-{ev['id']}", "id": ev["id"]})
        try:
            webpush({"endpoint": s["endpoint"], "keys": {"p256dh": s["p256dh"], "auth": s["auth"]}}, data=payload,
                    vapid_private_key=key, vapid_claims={"sub": VAPID_SUBJECT}, ttl=86400, timeout=10,
                    headers={"Urgency": "high"})
            sent += 1
            wrun(lambda db: db.exec("UPDATE app.push_subscriptions SET last_ok_at = now() WHERE id = %(id)s", {"id": s["id"]}))
        except WebPushException as e:
            code = getattr(e.response, "status_code", None)
            if code in (404, 410):
                gone.append(s["id"])
            print(f"[push] errore {code} per iscrizione {s['id']}", flush=True)
        except Exception as e:  # noqa: BLE001 - rete
            print(f"[push] errore {e.__class__.__name__}", flush=True)
    if gone:
        wrun(lambda db: db.exec("DELETE FROM app.push_subscriptions WHERE id = ANY(%(ids)s)", {"ids": gone}))
    return sent


# ---------------------------------------------------------------- API

@router.get("/api/push/key")
def push_key(request: Request):
    need(request, "full")
    return {"key": vapid()["public"]}


@router.post("/api/push/subscribe")
async def push_subscribe(request: Request):
    u = need(request, "full")
    if not u["id"] or u.get("impersonator_id"):
        raise HTTPException(403, "Non disponibile in questa modalità.")
    d = await body(request)
    keys = d.get("keys") or {}
    ep = str(d.get("endpoint", ""))
    if not ep.startswith("https://") or not keys.get("p256dh") or not keys.get("auth"):
        raise HTTPException(400, "Iscrizione non valida.")
    wrun(lambda db: db.exec("""INSERT INTO app.push_subscriptions (user_id, endpoint, p256dh, auth, ua)
        VALUES (%(u)s, %(e)s, %(p)s, %(a)s, %(ua)s)
        ON CONFLICT (endpoint) DO UPDATE SET user_id = EXCLUDED.user_id, p256dh = EXCLUDED.p256dh, auth = EXCLUDED.auth""",
        {"u": u["id"], "e": ep[:1000], "p": keys["p256dh"][:200], "a": keys["auth"][:200],
         "ua": request.headers.get("user-agent", "")[:200]}))
    return {"ok": True}


@router.post("/api/push/unsubscribe")
async def push_unsubscribe(request: Request):
    u = need(request, "full")
    d = await body(request)
    wrun(lambda db: db.exec("DELETE FROM app.push_subscriptions WHERE endpoint = %(e)s AND user_id = %(u)s",
                            {"e": str(d.get("endpoint", "")), "u": u["id"]}))
    return {"ok": True}


@router.post("/api/push/test")
def push_test(request: Request):
    u = need(request, "full")
    n = push_event({"id": 0, "title": "Prova notifica", "body": "Le notifiche dell'Antico Carro arrivano su questo telefono.",
                    "url": "/#notifiche", "channel": "sistema", "owner_only": False, "admin_only": False}, only_user=u["id"])
    if not n:
        raise HTTPException(400, "Nessun dispositivo iscritto: attiva prima le notifiche su questo telefono.")
    return {"inviate": n}


def _canali(u):
    out = []
    for c in channels_for(u):
        if c == "riepilogo" and u["ruolo"] != "owner":
            continue
        if c == "sistema" and u["ruolo"] not in ("owner", "admin"):
            continue
        out.append({"k": c, "nome": store.CHANNELS[c][0]})
    return out


@router.get("/api/notifiche")
def notifiche(request: Request, limit: int = 60):
    u = need(request, "full")
    if not u["id"]:
        return {"eventi": [], "non_letti": 0, "canali": [], "muted": []}
    p = vis_params(u)
    p["lim"] = max(1, min(limit, 200))

    def go(db):
        rows = db.all(f"""SELECT e.id, e.channel, e.type, e.title, e.body, e.url, e.created_at, r.read_at IS NOT NULL AS letto
                          FROM app.events e LEFT JOIN app.event_reads r ON r.event_id = e.id AND r.user_id = %(uid)s
                          WHERE {VIS_SQL} ORDER BY e.id DESC LIMIT %(lim)s""", p)
        n = db.one(f"""SELECT count(*) AS n FROM app.events e WHERE {VIS_SQL}
                       AND NOT EXISTS (SELECT 1 FROM app.event_reads r WHERE r.event_id = e.id AND r.user_id = %(uid)s)
                       AND e.created_at > now() - interval '30 days'""", p)["n"]
        return {"eventi": rows, "non_letti": n, "canali": _canali(u), "muted": u.get("push_muted_channels") or []}
    return wrun(go)


@router.post("/api/notifiche/letto")
async def notifiche_letto(request: Request):
    u = need(request, "full")
    d = await body(request)
    if u.get("impersonator_id") or not u["id"]:
        return {"ok": True}
    p = vis_params(u)
    p["ids"] = [int(i) for i in (d.get("ids") or [])][:500]
    p["all"] = bool(d.get("tutte"))
    wrun(lambda db: db.exec(f"""INSERT INTO app.event_reads (user_id, event_id)
        SELECT %(uid)s, e.id FROM app.events e WHERE {VIS_SQL} AND (%(all)s OR e.id = ANY(%(ids)s))
        ON CONFLICT DO NOTHING""", p))
    return {"ok": True}


@router.post("/api/notifiche/silenzia")
async def notifiche_silenzia(request: Request):
    u = need(request, "full")
    d = await body(request)
    if not u["id"] or u.get("impersonator_id"):
        raise HTTPException(403, "Non disponibile in questa modalità.")
    muted = [c for c in (d.get("muted") or []) if c in store.CHANNELS]
    wrun(lambda db: db.exec("UPDATE app.users SET push_muted_channels = %(m)s WHERE id = %(id)s", {"m": muted, "id": u["id"]}))
    return {"ok": True, "muted": muted}


# ---- fornitori seguiti (avviso a ogni nuova fattura)

def _followed(db):
    return store.get_setting(db, "fornitori_seguiti", {}) or {}


@router.get("/api/fornitori/seguiti")
def fornitori_seguiti(request: Request):
    need(request, "full")
    return wrun(lambda db: {"seguiti": list(_followed(db).keys())})


@router.post("/api/fornitori/segui")
async def fornitori_segui(request: Request):
    u = need(request, "full")
    if u["ruolo"] not in ("owner", "admin"):
        raise HTTPException(403, "Solo proprietario e amministratori.")
    d = await body(request)
    key = str(d.get("key", "")).strip()[:200]
    if not key:
        raise HTTPException(400, "Fornitore mancante.")

    def go(db):
        f = _followed(db)
        if d.get("on"):
            f[key] = dt.datetime.now(TZ).replace(tzinfo=None).isoformat(timespec="seconds")
        else:
            f.pop(key, None)
        store.set_setting(db, "fornitori_seguiti", f)
        if u["id"]:
            store.log(db, "fornitore_seguito" if d.get("on") else "fornitore_non_seguito", user=u, request=request, detail=key)
        return {"seguiti": list(f.keys())}
    return wrun(go)


# ---------------------------------------------------------------- avvisi automatici

GIORNI = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
MESI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"]


def eur(v):
    v = float(v or 0)
    if abs(v) >= 100:
        s = f"{v:,.0f}".replace(",", ".")
    else:
        s = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{s} €"


def _baseline():
    def go(db):
        b = store.get_setting(db, "alerts_baseline")
        if not b:
            b = dt.datetime.now(TZ).replace(tzinfo=None).isoformat(timespec="seconds")
            store.set_setting(db, "alerts_baseline", b)
        return b
    return dt.datetime.fromisoformat(wrun(go))


def check_scartate(base):
    rows = run(lambda db: db.all(r"""
        SELECT upper(btrim(numdoc)) AS numdoc, datadoc, regexp_replace(btrim(COALESCE(nome, '')), '\s+', ' ', 'g') AS nome,
               COALESCE(totdovuto, 0)::float8 AS totale, descstato, dataorastato
        FROM easyfatt.tagyo
        WHERE acq = 0 AND numdoc ~* '/A$' AND stato = 'SCARTATO' AND dataorastato >= %(b)s
        ORDER BY dataorastato""", {"b": base}))
    for r in rows:
        motivo = (r["descstato"] or "").strip()
        emit("fatture", "fattura_scartata", f"Fattura {r['numdoc']} scartata dallo SdI",
             f"{r['nome']} · {eur(r['totale'])}" + (f" · {motivo[:140]}" if motivo else ""),
             url="/#fatture", dedupe=f"scart:{r['numdoc']}:{r['datadoc']}:{r['dataorastato']}")


def check_fornitori(base):
    followed = wrun(_followed)
    if not followed:
        return
    rows = run(lambda db: db.all(r"""
        WITH a AS (
          SELECT upper(btrim(numdoc)) AS numdoc, datadoc,
                 regexp_replace(btrim(COALESCE(nome, 'Senza nome')), '\s+', ' ', 'g') AS nome,
                 NULLIF(btrim(codicefiscale), '') AS piva, COALESCE(totdovuto, 0)::float8 AS totale,
                 COALESCE(dataorastato, dataricezione::timestamp, datadoc::timestamp) AS ts, tipodocfe
          FROM easyfatt.tagyo WHERE acq = 1 AND datadoc IS NOT NULL)
        SELECT DISTINCT ON (numdoc, datadoc, piva) *, COALESCE(piva, upper(nome)) AS key FROM a
        WHERE COALESCE(piva, upper(nome)) = ANY(%(k)s) AND ts >= %(b)s
        ORDER BY numdoc, datadoc, piva, ts""", {"k": list(followed.keys()), "b": base}))
    for r in rows:
        since = max(base, dt.datetime.fromisoformat(followed[r["key"]]))
        if r["ts"] < since:
            continue
        nota = " (nota di credito)" if r["tipodocfe"] in ("TD04", "TD08") else ""
        emit("fornitori", "fattura_fornitore", f"Nuova fattura da {r['nome']}",
             f"n. {r['numdoc']} del {r['datadoc'].strftime('%d/%m/%Y')} · {eur(r['totale'])}{nota}",
             url="/#fatture", dedupe=f"ric:{r['numdoc']}:{r['datadoc']}:{r['key']}")


def check_riepilogo(now):
    h, m = (int(x) for x in RIEPILOGO_ORA.split(":"))
    if not (dt.time(h, m) <= now.time() < dt.time(13, 0)):
        return
    day = now.date() - dt.timedelta(days=1)
    key = f"riep:{day}"
    if wrun(lambda db: db.one("SELECT 1 AS x FROM app.events WHERE dedupe_key = %(k)s", {"k": key})):
        return

    def build(db):
        return Q.kpi(db, day, day), Q.riduzioni(db, day, day), Q.meta(db)
    k, off, meta = run(build)
    if not k["conti"]:
        ver = meta.get("versione_archivio")
        if not ver or ver.astimezone(TZ).date() <= day:
            return  # archivio non ancora arrivato: se resta fermo scatta l'avviso «dati non aggiornati»
        body_ = "Nessun conto registrato: giorno di chiusura."
    else:
        parts = [f"Incasso {eur(k['incasso'])}", f"{k['conti']} conti"]
        if k["coperti"]:
            parts.append(f"{int(k['coperti'])} coperti")
        if k["pranzo"] and k["cena"]:
            parts.append(f"pranzo {eur(k['pranzo'])}, cena {eur(k['cena'])}")
        if off["offerti"]["tot"]:
            parts.append(f"conti offerti {eur(off['offerti']['tot'])}")
        if off["arrotondamenti"]["tot"]:
            parts.append(f"arrotondamenti {eur(off['arrotondamenti']['tot'])}")
        body_ = " · ".join(parts)
    emit("riepilogo", "riepilogo", f"Riepilogo di {GIORNI[day.weekday()]} {day.day} {MESI[day.month - 1]}", body_,
         url="/#oggi", dedupe=key, owner_only=True, data={"giorno": day.isoformat()})


def check_stale(now):
    if not (9 <= now.hour < 21):
        return
    ver = run(Q.meta).get("versione_archivio")
    if not ver:
        return
    v = ver.astimezone(TZ)
    age = (now - v).total_seconds() / 3600
    if age > STALE_HOURS:
        emit("sistema", "dati_vecchi", "Dati non aggiornati",
             f"L'archivio di Easyfatt non arriva su Drive da {int(age)} ore (ultima copia {v.strftime('%d/%m %H:%M')}). "
             "Controlla che il computer del locale sia acceso e che Google Drive sia attivo.",
             url="/#altro", dedupe=f"stale:{ver.isoformat()}", admin_only=True)


def announce_version(version):
    """A ogni versione nuova: un avviso per tutti con le novità scritte in app/NOVITA.json."""
    from pathlib import Path
    try:
        notes = json.loads((Path(__file__).parent / "NOVITA.json").read_text())
    except (OSError, ValueError):
        notes = {}
    commit = (os.environ.get("RAILWAY_GIT_COMMIT_MESSAGE") or "").strip().splitlines()
    testo = notes.get(version) or (commit[0][:300] if commit else "L'app è stata aggiornata.")
    emit("app", "versione", f"Nuova versione {version}", testo, url="/#notifiche", dedupe=f"ver:{version}")


def check_comande():
    """Una notifica quando compare una nuova comanda (tavolo aperto) e quando il conto viene chiuso.
    Parte dai conti creati dopo l'attivazione di questo avviso, solo della giornata in corso."""
    def base_id(db):
        b = store.get_setting(db, "comande_base_iddoc")
        if b is None:
            m = run(lambda r: r.one("SELECT COALESCE(max(iddoc), 0) AS m FROM easyfatt.tdoctestate WHERE tipodoc = 'B'"))["m"]
            store.set_setting(db, "comande_base_iddoc", int(m))
            return int(m)
        return int(b)
    base = wrun(base_id)
    rows = run(lambda db: db.all(Q.with_(Q.DOCS_TUTTI) + r"""
        SELECT d.iddoc, d.num, d.cliente, d.tot, d.in_corso, d.offerto, d.pagamento, d.ts,
               (SELECT COALESCE(sum(r.qta), 0) FROM easyfatt.tdocrighe r
                 WHERE r.iddoc = d.iddoc AND upper(COALESCE(r."desc", '')) LIKE 'COPERT%%')::int AS coperti
        FROM docs d
        WHERE d.iddoc > %(b)s AND d.data >= ((now() AT TIME ZONE 'Europe/Rome') - interval '29 hours')::date
        ORDER BY d.iddoc""", {"b": base}))
    for r in rows:
        nome = r["cliente"] or f"Conto n. {r['num']}"
        cop = f" · {r['coperti']} coperti" if r["coperti"] else ""
        if r["in_corso"]:
            emit("comande", "comanda", f"Nuova comanda: {nome}", f"{eur(r['tot'])}{cop} · tavolo aperto",
                 url="/#vendite", dedupe=f"com:{r['iddoc']}")
        else:
            stato = "offerto, non incassato" if r["offerto"] else r["pagamento"]
            ora = f" alle {r['ts'].strftime('%H:%M')}" if r["ts"] else ""
            emit("comande", "conto_chiuso", f"Conto chiuso: {nome}", f"{eur(r['tot'])}{cop} · {stato}{ora}",
                 url="/#vendite", dedupe=f"chi:{r['iddoc']}")


def tick():
    now = dt.datetime.now(TZ)
    base = _baseline()
    for name, fn in (("scartate", lambda: check_scartate(base)), ("fornitori", lambda: check_fornitori(base)),
                     ("riepilogo", lambda: check_riepilogo(now)), ("dati", lambda: check_stale(now)),
                     ("comande", check_comande)):
        try:
            fn()
        except Exception as e:  # noqa: BLE001 - un avviso rotto non deve fermare gli altri
            print(f"[avvisi] {name}: {e!r}", flush=True)


def start_scheduler(version=None, every=60):
    def loop():
        time.sleep(20)
        if version:
            try:
                announce_version(version)
            except Exception as e:  # noqa: BLE001
                print(f"[avvisi] versione: {e!r}", flush=True)
        while True:
            tick()
            time.sleep(every)
    threading.Thread(target=loop, daemon=True, name="avvisi").start()
