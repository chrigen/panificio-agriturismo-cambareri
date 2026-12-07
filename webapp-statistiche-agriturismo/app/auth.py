"""Accesso: utenti e ruoli, sessioni a stadi, passkey (WebAuthn), codice a 6 cifre (TOTP),
«Accedi come» e registro degli accessi.

Stadi della sessione
- totp  : password giusta, manca il secondo fattore (passkey o codice)
- setup : primo accesso, va cambiata la password e/o registrata la passkey
- full  : dentro
"""
import base64
import datetime as dt
import hashlib
import hmac
import io
import json
import os
import secrets
import string
import struct
import time

import bcrypt
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from webauthn import (generate_authentication_options, generate_registration_options, options_to_json,
                      verify_authentication_response, verify_registration_response)
from webauthn.helpers.structs import (AuthenticatorSelectionCriteria, PublicKeyCredentialDescriptor,
                                      ResidentKeyRequirement, UserVerificationRequirement)

from . import store
from .db import wrun

router = APIRouter()

COOKIE = "ac_s"
ORIG_COOKIE = "ac_o"          # sessione del proprietario mentre usa «Accedi come»
CH_COOKIE = "ac_ch"           # sfida passkey quando non c'è ancora una sessione
FULL_DAYS = 30
STEP_MINUTES = 15
PREVIEW_TOKEN = os.environ.get("PREVIEW_TOKEN", "")
STRONG_ROLES = ("owner", "admin")   # devono avere passkey o codice
_secret = {"v": None}


def secret():
    if _secret["v"] is None:
        def get(db):
            s = store.get_setting(db, "secret")
            if not s:
                s = secrets.token_hex(32)
                store.set_setting(db, "secret", s)
            return s
        _secret["v"] = wrun(get).encode()
    return _secret["v"]


def hash_token(t):
    return hashlib.sha256(t.encode()).hexdigest()


def hash_password(p):
    return bcrypt.hashpw(p.encode(), bcrypt.gensalt(12)).decode()


def check_password(p, h):
    try:
        return bcrypt.checkpw(p.encode(), h.encode())
    except ValueError:
        return False


def temp_password():
    """Password provvisoria facile da dettare: tre gruppi, senza caratteri ambigui."""
    alpha = "abcdefghjkmnpqrstuvwxyz"
    digits = "23456789"
    g = lambda n, a: "".join(secrets.choice(a) for _ in range(n))
    return f"{g(4, alpha).capitalize()}-{g(4, digits)}-{g(4, alpha)}"


def b64u(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def unb64u(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


# ---------------------------------------------------------------- TOTP (RFC 6238)

def totp_code(secret_b32, counter):
    key = base64.b32decode(secret_b32 + "=" * (-len(secret_b32) % 8))
    h = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()
    o = h[-1] & 15
    return f"{(struct.unpack('>I', h[o:o + 4])[0] & 0x7FFFFFFF) % 1000000:06d}"


def totp_ok(secret_b32, code):
    code = "".join(c for c in str(code) if c.isdigit())
    if len(code) != 6 or not secret_b32:
        return False
    now = int(time.time() // 30)
    return any(hmac.compare_digest(totp_code(secret_b32, now + d), code) for d in (-1, 0, 1))


def qr_svg(text):
    import qrcode
    import qrcode.image.svg
    img = qrcode.make(text, image_factory=qrcode.image.svg.SvgPathImage, box_size=8, border=2)
    buf = io.BytesIO()
    img.save(buf)
    return buf.getvalue().decode()


# ---------------------------------------------------------------- utenti

def sections_of(u):
    if u["ruolo"] in ("owner", "admin", "reader"):
        return list(store.SECTION_KEYS)
    return [s for s in store.SECTION_KEYS if s in (u.get("sections") or [])]


def public_user(u):
    return {"id": u["id"], "email": u["email"], "nome": u["nome"], "ruolo": u["ruolo"],
            "sezioni": sections_of(u), "must_change": u["must_change_password"],
            "totp": u["totp_enabled"], "passkeys": u.get("n_passkeys", 0),
            "muted": u.get("push_muted_channels") or []}


USER_SQL = """SELECT u.*, (SELECT count(*) FROM app.passkeys p WHERE p.user_id = u.id) AS n_passkeys
              FROM app.users u"""


def bootstrap_owner(db):
    """Crea Christian (proprietario) al primo avvio. Con OWNER_RESET=<parola nuova> si può
    reimpostare la password iniziale se si perde l'accesso (passkey e codice vengono tolti)."""
    email = os.environ.get("OWNER_EMAIL", "").strip().lower()
    pwd = os.environ.get("OWNER_INITIAL_PASSWORD", "")
    if not email or not pwd:
        return
    owner = db.one("SELECT id FROM app.users WHERE ruolo = 'owner'")
    if not owner:
        db.exec("""INSERT INTO app.users (email, nome, ruolo, password_hash, must_change_password)
                   VALUES (%(e)s, %(n)s, 'owner', %(h)s, true)
                   ON CONFLICT (email) DO UPDATE SET ruolo = 'owner'""",
                {"e": email, "n": os.environ.get("OWNER_NAME", "Christian"), "h": hash_password(pwd)})
        store.log(db, "owner_creato", email=email)
        print(f"[auth] proprietario creato: {email}", flush=True)
        return
    reset = os.environ.get("OWNER_RESET", "").strip()
    if reset and store.get_setting(db, "owner_reset_done") != reset:
        db.exec("""UPDATE app.users SET password_hash = %(h)s, must_change_password = true, totp_enabled = false,
                   totp_secret = NULL, active = true WHERE id = %(id)s""", {"h": hash_password(pwd), "id": owner["id"]})
        db.exec("DELETE FROM app.passkeys WHERE user_id = %(id)s", {"id": owner["id"]})
        db.exec("DELETE FROM app.sessions WHERE user_id = %(id)s", {"id": owner["id"]})
        store.set_setting(db, "owner_reset_done", reset)
        store.log(db, "owner_reset", email=email)
        print("[auth] accesso del proprietario reimpostato", flush=True)


# ---------------------------------------------------------------- sessioni

def _cookie(resp, name, value, seconds):
    resp.set_cookie(name, value, max_age=seconds, httponly=True, secure=True, samesite="lax", path="/")


def new_session(db, user_id, stage, request, impersonator_id=None):
    tok = secrets.token_urlsafe(32)
    life = dt.timedelta(days=FULL_DAYS) if stage == "full" else dt.timedelta(minutes=STEP_MINUTES)
    if impersonator_id:
        life = dt.timedelta(hours=8)
    db.exec("""INSERT INTO app.sessions (token_hash, user_id, stage, expires_at, ip, ua, impersonator_id)
               VALUES (%(h)s, %(u)s, %(s)s, now() + %(l)s, %(ip)s, %(ua)s, %(imp)s)""",
            {"h": hash_token(tok), "u": user_id, "s": stage, "l": life, "ip": store.client_ip(request),
             "ua": request.headers.get("user-agent", "")[:200], "imp": impersonator_id})
    if stage == "full" and not impersonator_id:
        db.exec("UPDATE app.users SET last_login_at = now() WHERE id = %(u)s", {"u": user_id})
    return tok, int(life.total_seconds())


def get_session(db, token):
    if not token:
        return None
    r = db.one(USER_SQL.replace("FROM app.users u", ", s.stage, s.impersonator_id, s.challenge, s.token_hash, "
                                "(SELECT nome FROM app.users i WHERE i.id = s.impersonator_id) AS impersonator_nome "
                                "FROM app.sessions s JOIN app.users u ON u.id = s.user_id")
               + " WHERE s.token_hash = %(h)s AND s.expires_at > now() AND u.active", {"h": hash_token(token)})
    return r


PREVIEW_USER = {"id": 0, "email": "anteprima", "nome": "Anteprima", "ruolo": "owner", "sections": store.SECTION_KEYS,
                "must_change_password": False, "totp_enabled": False, "n_passkeys": 0, "stage": "full",
                "impersonator_id": None, "push_muted_channels": []}


def current(request):
    """Utente della richiesta (o None). Usato dal middleware, gira in un thread."""
    if PREVIEW_TOKEN and hmac.compare_digest(request.headers.get("x-preview-token", ""), PREVIEW_TOKEN):
        return dict(PREVIEW_USER)
    tok = request.cookies.get(COOKIE)
    if not tok:
        return None
    return wrun(get_session, tok)


def next_stage(u):
    """Dopo password (e secondo fattore se già c'è), cosa manca."""
    if u["must_change_password"]:
        return "setup"
    if u["ruolo"] in STRONG_ROLES and not (u["n_passkeys"] or u["totp_enabled"]):
        return "setup"
    return "full"


def _set_stage(db, request, u, stage, resp_data):
    tok, secs = new_session(db, u["id"], stage, request)
    old = request.cookies.get(COOKIE)
    if old:
        db.exec("DELETE FROM app.sessions WHERE token_hash = %(h)s", {"h": hash_token(old)})
    resp = JSONResponse(resp_data)
    _cookie(resp, COOKIE, tok, secs)
    return resp


def need(request, *stages):
    u = getattr(request.state, "sess", None)
    if not u or u.get("stage") not in stages:
        raise HTTPException(401, "accesso scaduto, rientra")
    return u


async def body(request):
    try:
        return await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(400, "richiesta non valida")


# ---------------------------------------------------------------- limiti ai tentativi

_fails = {}


def _too_many(key):
    t = time.time()
    arr = [x for x in _fails.get(key, []) if t - x < 600]
    _fails[key] = arr
    return len(arr) >= 6


def _fail(key):
    _fails.setdefault(key, []).append(time.time())
    if len(_fails) > 5000:
        _fails.clear()


# ---------------------------------------------------------------- endpoint di accesso

@router.get("/api/auth/state")
def auth_state(request: Request):
    u = getattr(request.state, "sess", None)
    if not u:
        return {"stage": None}
    out = {"stage": u["stage"], "user": public_user(u)}
    if u.get("impersonator_id"):
        out["impersonator"] = u.get("impersonator_nome")
    return out


@router.post("/api/auth/login")
async def auth_login(request: Request):
    data = await body(request)
    email = str(data.get("email", "")).strip().lower()[:200]
    pwd = str(data.get("password", ""))[:200]
    ip = store.client_ip(request)
    if _too_many("ip:" + ip) or _too_many("em:" + email):
        time.sleep(1)
        raise HTTPException(429, "Troppi tentativi: riprova tra qualche minuto.")

    def go(db):
        u = db.one(USER_SQL + " WHERE lower(u.email) = %(e)s AND u.active", {"e": email})
        if not u or not check_password(pwd, u["password_hash"]):
            store.log(db, "login_ko", request=request, email=email)
            return None
        if u["n_passkeys"] or u["totp_enabled"]:
            stage = "totp"
        else:
            stage = next_stage(u)
        store.log(db, "password_ok" if stage != "full" else "login", user=u, request=request)
        return _set_stage(db, request, u, stage, {"stage": stage, "user": public_user(u)})

    resp = wrun(go)
    if resp is None:
        _fail("ip:" + ip)
        _fail("em:" + email)
        time.sleep(0.6)
        raise HTTPException(401, "Email o password non corrette.")
    return resp


@router.post("/api/auth/logout")
def auth_logout(request: Request):
    tok = request.cookies.get(COOKIE)
    u = getattr(request.state, "sess", None)

    def go(db):
        if tok:
            db.exec("DELETE FROM app.sessions WHERE token_hash = %(h)s", {"h": hash_token(tok)})
        if u and u.get("id"):
            store.log(db, "logout", user=u, request=request)
    wrun(go)
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(COOKIE, path="/")
    resp.delete_cookie(ORIG_COOKIE, path="/")
    return resp


@router.post("/api/auth/password")
async def auth_password(request: Request):
    u = need(request, "setup", "full")
    data = await body(request)
    new = str(data.get("nuova", ""))
    if len(new) < 10:
        raise HTTPException(400, "La password nuova deve avere almeno 10 caratteri.")
    if u.get("impersonator_id") or not u.get("id"):
        raise HTTPException(403, "Non disponibile in questa modalità.")

    def go(db):
        full = db.one(USER_SQL + " WHERE u.id = %(id)s", {"id": u["id"]})
        if not full["must_change_password"] and not check_password(str(data.get("attuale", "")), full["password_hash"]):
            raise HTTPException(400, "La password attuale non è corretta.")
        if check_password(new, full["password_hash"]):
            raise HTTPException(400, "Scegli una password diversa da quella di prima.")
        db.exec("UPDATE app.users SET password_hash = %(h)s, must_change_password = false WHERE id = %(id)s",
                {"h": hash_password(new), "id": u["id"]})
        tok = request.cookies.get(COOKIE)
        db.exec("DELETE FROM app.sessions WHERE user_id = %(id)s AND token_hash <> %(h)s AND impersonator_id IS NULL",
                {"id": u["id"], "h": hash_token(tok or "")})
        store.log(db, "password_cambiata", user=u, request=request)
        full["must_change_password"] = False
        stage = next_stage(full) if u["stage"] == "setup" else "full"
        if stage != u["stage"]:
            return _set_stage(db, request, full, stage, {"stage": stage, "user": public_user(full)})
        return JSONResponse({"stage": stage, "user": public_user(full)})
    return wrun(go)


# ---- passkey

def _rp(request):
    host = request.url.hostname
    origin = f"{request.url.scheme}://{request.url.netloc}"
    return host, origin


@router.post("/api/auth/passkey/register/options")
def passkey_register_options(request: Request):
    u = need(request, "setup", "full")
    if u.get("impersonator_id") or not u.get("id"):
        raise HTTPException(403, "Non disponibile in questa modalità.")
    if u["stage"] == "setup" and u["must_change_password"]:
        raise HTTPException(400, "Prima cambia la password.")
    rp_id, _ = _rp(request)

    def go(db):
        creds = db.all("SELECT credential_id FROM app.passkeys WHERE user_id = %(u)s", {"u": u["id"]})
        opts = generate_registration_options(
            rp_id=rp_id, rp_name="L'Antico Carro", user_name=u["email"], user_display_name=u["nome"] or u["email"],
            user_id=f"ac-user-{u['id']}".encode(),
            authenticator_selection=AuthenticatorSelectionCriteria(
                resident_key=ResidentKeyRequirement.REQUIRED, user_verification=UserVerificationRequirement.PREFERRED),
            exclude_credentials=[PublicKeyCredentialDescriptor(id=bytes(c["credential_id"])) for c in creds])
        db.exec("UPDATE app.sessions SET challenge = %(c)s WHERE token_hash = %(h)s",
                {"c": b64u(opts.challenge), "h": u["token_hash"]})
        return json.loads(options_to_json(opts))
    return wrun(go)


@router.post("/api/auth/passkey/register/verify")
async def passkey_register_verify(request: Request):
    u = need(request, "setup", "full")
    data = await body(request)
    rp_id, origin = _rp(request)
    if not u.get("challenge"):
        raise HTTPException(400, "Sfida scaduta, riprova.")
    try:
        v = verify_registration_response(credential=data.get("credential"), expected_challenge=unb64u(u["challenge"]),
                                         expected_rp_id=rp_id, expected_origin=origin)
    except Exception as e:  # noqa: BLE001 - la libreria usa varie eccezioni
        raise HTTPException(400, f"Passkey non valida ({e.__class__.__name__}).")
    nome = str(data.get("nome") or "").strip()[:60] or _device_name(request)
    transports = (data.get("credential") or {}).get("response", {}).get("transports") or []

    def go(db):
        db.exec("""INSERT INTO app.passkeys (user_id, credential_id, public_key, sign_count, transports, nome)
                   VALUES (%(u)s, %(c)s, %(k)s, %(n)s, %(t)s, %(nome)s)""",
                {"u": u["id"], "c": v.credential_id, "k": v.credential_public_key, "n": v.sign_count,
                 "t": [str(t) for t in transports][:6], "nome": nome})
        db.exec("UPDATE app.sessions SET challenge = NULL WHERE token_hash = %(h)s", {"h": u["token_hash"]})
        store.log(db, "passkey_aggiunta", user=u, request=request, detail=nome)
        full = db.one(USER_SQL + " WHERE u.id = %(id)s", {"id": u["id"]})
        if u["stage"] == "setup":
            stage = next_stage(full)
            return _set_stage(db, request, full, stage, {"stage": stage, "user": public_user(full)})
        return JSONResponse({"stage": "full", "user": public_user(full)})
    return wrun(go)


def _device_name(request):
    ua = request.headers.get("user-agent", "")
    for k, n in (("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android"), ("Macintosh", "Mac"), ("Windows", "Windows")):
        if k in ua:
            return n
    return "Passkey"


def _sign_ch(ch, exp):
    return hmac.new(secret(), f"{ch}.{exp}".encode(), hashlib.sha256).hexdigest()


@router.post("/api/auth/passkey/login/options")
def passkey_login_options(request: Request):
    """Senza sessione: «Accedi con passkey» (il telefono propone le passkey salvate).
    Con sessione in stadio totp: secondo fattore dopo la password."""
    rp_id, _ = _rp(request)
    u = getattr(request.state, "sess", None)

    def go(db):
        allow = None
        if u and u.get("stage") == "totp":
            creds = db.all("SELECT credential_id, transports FROM app.passkeys WHERE user_id = %(u)s", {"u": u["id"]})
            allow = [PublicKeyCredentialDescriptor(id=bytes(c["credential_id"])) for c in creds]
        opts = generate_authentication_options(rp_id=rp_id, allow_credentials=allow,
                                               user_verification=UserVerificationRequirement.PREFERRED)
        ch = b64u(opts.challenge)
        resp = JSONResponse(json.loads(options_to_json(opts)))
        exp = int(time.time()) + 300
        _cookie(resp, CH_COOKIE, f"{ch}.{exp}.{_sign_ch(ch, exp)}", 300)
        return resp
    return wrun(go)


@router.post("/api/auth/passkey/login/verify")
async def passkey_login_verify(request: Request):
    data = await body(request)
    cred = data.get("credential") or {}
    rp_id, origin = _rp(request)
    try:
        ch, exp, sig = request.cookies.get(CH_COOKIE, "").split(".")
        assert int(exp) > time.time() and hmac.compare_digest(sig, _sign_ch(ch, int(exp)))
    except (ValueError, AssertionError):
        raise HTTPException(400, "Sfida scaduta, riprova.")
    sess = getattr(request.state, "sess", None)
    ip = store.client_ip(request)
    if _too_many("ip:" + ip):
        raise HTTPException(429, "Troppi tentativi: riprova tra qualche minuto.")

    def go(db):
        try:
            raw_id = unb64u(str(cred.get("rawId") or cred.get("id") or ""))
        except (ValueError, TypeError):
            raw_id = b""
        pk = db.one("SELECT * FROM app.passkeys WHERE credential_id = %(c)s", {"c": raw_id})
        if not pk:
            store.log(db, "passkey_sconosciuta", request=request)
            return None
        if sess and sess.get("stage") == "totp" and sess["id"] != pk["user_id"]:
            return None
        try:
            v = verify_authentication_response(
                credential=cred, expected_challenge=unb64u(ch), expected_rp_id=rp_id, expected_origin=origin,
                credential_public_key=bytes(pk["public_key"]), credential_current_sign_count=pk["sign_count"])
        except Exception:  # noqa: BLE001
            store.log(db, "passkey_ko", request=request, detail=str(pk["user_id"]))
            return None
        u = db.one(USER_SQL + " WHERE u.id = %(id)s AND u.active", {"id": pk["user_id"]})
        if not u:
            return None
        db.exec("UPDATE app.passkeys SET sign_count = %(n)s, last_used_at = now() WHERE id = %(id)s",
                {"n": v.new_sign_count, "id": pk["id"]})
        stage = "setup" if u["must_change_password"] else "full"
        store.log(db, "login_passkey", user=u, request=request, detail=pk["nome"])
        resp = _set_stage(db, request, u, stage, {"stage": stage, "user": public_user(u)})
        resp.delete_cookie(CH_COOKIE, path="/")
        return resp

    resp = wrun(go)
    if resp is None:
        _fail("ip:" + ip)
        raise HTTPException(401, "Passkey non riconosciuta.")
    return resp


@router.get("/api/auth/passkeys")
def passkeys_list(request: Request):
    u = need(request, "full")
    return wrun(lambda db: db.all("SELECT id, nome, created_at, last_used_at FROM app.passkeys WHERE user_id = %(u)s ORDER BY id",
                                  {"u": u["id"]}))


@router.post("/api/auth/passkeys/delete")
async def passkeys_delete(request: Request):
    u = need(request, "full")
    data = await body(request)

    def go(db):
        n = db.one("SELECT count(*) AS n FROM app.passkeys WHERE user_id = %(u)s", {"u": u["id"]})["n"]
        if u["ruolo"] in STRONG_ROLES and n <= 1 and not u["totp_enabled"]:
            raise HTTPException(400, "È la tua unica passkey: aggiungine un'altra (o attiva il codice) prima di toglierla.")
        db.exec("DELETE FROM app.passkeys WHERE id = %(id)s AND user_id = %(u)s", {"id": int(data.get("id", 0)), "u": u["id"]})
        store.log(db, "passkey_tolta", user=u, request=request)
        return {"ok": True}
    return wrun(go)


# ---- codice a 6 cifre (app Authenticator)

@router.post("/api/auth/totp/setup")
def totp_setup(request: Request):
    u = need(request, "setup", "full")
    if u.get("impersonator_id") or (u["stage"] == "setup" and u["must_change_password"]):
        raise HTTPException(400, "Prima cambia la password.")
    sec = base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")

    def go(db):
        db.exec("UPDATE app.sessions SET challenge = %(c)s WHERE token_hash = %(h)s", {"c": "totp:" + sec, "h": u["token_hash"]})
    wrun(go)
    uri = f"otpauth://totp/Antico%20Carro:{u['email']}?secret={sec}&issuer=Antico%20Carro&digits=6&period=30"
    return {"secret": sec, "uri": uri, "qr": qr_svg(uri)}


@router.post("/api/auth/totp/enable")
async def totp_enable(request: Request):
    u = need(request, "setup", "full")
    data = await body(request)
    ch = u.get("challenge") or ""
    if not ch.startswith("totp:") or not totp_ok(ch[5:], data.get("code")):
        raise HTTPException(400, "Codice non corretto: controlla l'ora del telefono e riprova.")

    def go(db):
        db.exec("UPDATE app.users SET totp_secret = %(s)s, totp_enabled = true WHERE id = %(id)s", {"s": ch[5:], "id": u["id"]})
        db.exec("UPDATE app.sessions SET challenge = NULL WHERE token_hash = %(h)s", {"h": u["token_hash"]})
        store.log(db, "codice_attivato", user=u, request=request)
        full = db.one(USER_SQL + " WHERE u.id = %(id)s", {"id": u["id"]})
        if u["stage"] == "setup":
            stage = next_stage(full)
            return _set_stage(db, request, full, stage, {"stage": stage, "user": public_user(full)})
        return JSONResponse({"stage": "full", "user": public_user(full)})
    return wrun(go)


@router.post("/api/auth/totp/verify")
async def totp_verify(request: Request):
    u = need(request, "totp")
    data = await body(request)
    key = f"totp:{u['id']}"
    if _too_many(key):
        raise HTTPException(429, "Troppi tentativi: riprova tra qualche minuto.")

    def go(db):
        full = db.one(USER_SQL + " WHERE u.id = %(id)s", {"id": u["id"]})
        if not full["totp_enabled"] or not totp_ok(full["totp_secret"], data.get("code")):
            store.log(db, "codice_ko", user=u, request=request)
            return None
        stage = "setup" if full["must_change_password"] else "full"
        store.log(db, "login_codice", user=u, request=request)
        return _set_stage(db, request, full, stage, {"stage": stage, "user": public_user(full)})
    resp = wrun(go)
    if resp is None:
        _fail(key)
        raise HTTPException(401, "Codice non corretto.")
    return resp


@router.post("/api/auth/totp/disable")
def totp_disable(request: Request):
    u = need(request, "full")

    def go(db):
        if u["ruolo"] in STRONG_ROLES and not u["n_passkeys"]:
            raise HTTPException(400, "Aggiungi prima una passkey: serve almeno un secondo fattore.")
        db.exec("UPDATE app.users SET totp_enabled = false, totp_secret = NULL WHERE id = %(id)s", {"id": u["id"]})
        store.log(db, "codice_disattivato", user=u, request=request)
        return {"ok": True}
    return wrun(go)


# ---------------------------------------------------------------- utenti e permessi (solo proprietario)

def need_owner(request):
    u = need(request, "full")
    if u["ruolo"] != "owner" or u.get("impersonator_id"):
        raise HTTPException(403, "Solo il proprietario.")
    return u


@router.get("/api/users")
def users_list(request: Request):
    need_owner(request)
    return wrun(lambda db: {"utenti": [
        {**public_user(r), "attivo": r["active"], "ultimo_accesso": r["last_login_at"], "creato": r["created_at"],
         "sezioni_scelte": r["sections"]}
        for r in db.all(USER_SQL + " ORDER BY (u.ruolo = 'owner') DESC, u.active DESC, u.nome")],
        "sezioni": [{"k": k, "nome": n} for k, n in store.SECTIONS], "ruoli": store.ROLES[1:]})


@router.post("/api/users/save")
async def users_save(request: Request):
    me = need_owner(request)
    data = await body(request)
    ruolo = data.get("ruolo")
    if ruolo not in ("admin", "reader", "viewer"):
        raise HTTPException(400, "Ruolo non valido.")
    sez = [s for s in (data.get("sezioni") or []) if s in store.SECTION_KEYS]
    email = str(data.get("email", "")).strip().lower()[:200]
    nome = str(data.get("nome", "")).strip()[:80]
    if "@" not in email:
        raise HTTPException(400, "Email non valida.")
    uid = data.get("id")

    def go(db):
        if uid:
            t = db.one("SELECT * FROM app.users WHERE id = %(id)s", {"id": int(uid)})
            if not t or t["ruolo"] == "owner":
                raise HTTPException(400, "Utente non modificabile.")
            db.exec("""UPDATE app.users SET email = %(e)s, nome = %(n)s, ruolo = %(r)s, sections = %(s)s, active = %(a)s
                       WHERE id = %(id)s""", {"e": email, "n": nome, "r": ruolo, "s": sez, "a": bool(data.get("attivo", True)), "id": t["id"]})
            if not data.get("attivo", True):
                db.exec("DELETE FROM app.sessions WHERE user_id = %(id)s", {"id": t["id"]})
            store.log(db, "utente_modificato", user=me, request=request, detail=email)
            return {"ok": True}
        if db.one("SELECT 1 FROM app.users WHERE lower(email) = %(e)s", {"e": email}):
            raise HTTPException(400, "Esiste già un utente con questa email.")
        pwd = temp_password()
        db.exec("""INSERT INTO app.users (email, nome, ruolo, sections, password_hash, must_change_password)
                   VALUES (%(e)s, %(n)s, %(r)s, %(s)s, %(h)s, true)""",
                {"e": email, "n": nome, "r": ruolo, "s": sez, "h": hash_password(pwd)})
        store.log(db, "utente_creato", user=me, request=request, detail=email)
        return {"ok": True, "password": pwd}
    try:
        return wrun(go)
    except Exception as e:  # email doppia per gara
        if isinstance(e, HTTPException):
            raise
        raise HTTPException(400, "Impossibile salvare l'utente.")


@router.post("/api/users/reset")
async def users_reset(request: Request):
    me = need_owner(request)
    data = await body(request)

    def go(db):
        t = db.one("SELECT * FROM app.users WHERE id = %(id)s", {"id": int(data.get("id", 0))})
        if not t or t["ruolo"] == "owner":
            raise HTTPException(400, "Utente non modificabile.")
        pwd = temp_password()
        db.exec("""UPDATE app.users SET password_hash = %(h)s, must_change_password = true, totp_enabled = false,
                   totp_secret = NULL WHERE id = %(id)s""", {"h": hash_password(pwd), "id": t["id"]})
        db.exec("DELETE FROM app.passkeys WHERE user_id = %(id)s", {"id": t["id"]})
        db.exec("DELETE FROM app.sessions WHERE user_id = %(id)s", {"id": t["id"]})
        store.log(db, "utente_reset", user=me, request=request, detail=t["email"])
        return {"ok": True, "password": pwd}
    return wrun(go)


@router.post("/api/users/impersonate")
async def users_impersonate(request: Request):
    me = need_owner(request)
    data = await body(request)

    def go(db):
        t = db.one("SELECT * FROM app.users WHERE id = %(id)s AND active", {"id": int(data.get("id", 0))})
        if not t or t["id"] == me["id"]:
            raise HTTPException(400, "Utente non valido.")
        tok, secs = new_session(db, t["id"], "full", request, impersonator_id=me["id"])
        store.log(db, "accedi_come", user=me, request=request, detail=t["email"])
        resp = JSONResponse({"ok": True})
        _cookie(resp, ORIG_COOKIE, request.cookies.get(COOKIE, ""), secs)
        _cookie(resp, COOKIE, tok, secs)
        return resp
    return wrun(go)


@router.post("/api/users/impersonate/stop")
def users_impersonate_stop(request: Request):
    u = need(request, "full")
    orig = request.cookies.get(ORIG_COOKIE, "")

    def go(db):
        db.exec("DELETE FROM app.sessions WHERE token_hash = %(h)s AND impersonator_id IS NOT NULL",
                {"h": hash_token(request.cookies.get(COOKIE, ""))})
        back = get_session(db, orig)
        if u.get("impersonator_id"):
            store.log(db, "accedi_come_fine", user={"id": u["impersonator_id"], "email": None}, request=request, detail=u["email"])
        return back
    back = wrun(go)
    resp = JSONResponse({"ok": True, "login": not back})
    resp.delete_cookie(ORIG_COOKIE, path="/")
    if back:
        _cookie(resp, COOKIE, orig, FULL_DAYS * 86400)
    else:
        resp.delete_cookie(COOKIE, path="/")
    return resp


@router.get("/api/access-log")
def access_log(request: Request):
    need_owner(request)
    return wrun(lambda db: db.all("""SELECT l.created_at, l.action, l.ip, l.ua, l.detail, COALESCE(u.nome, l.email) AS chi
        FROM app.access_log l LEFT JOIN app.users u ON u.id = l.user_id ORDER BY l.id DESC LIMIT 200"""))
