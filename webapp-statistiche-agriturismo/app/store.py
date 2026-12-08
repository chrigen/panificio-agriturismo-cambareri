"""Tabelle proprie della webapp (schema `app`): utenti, sessioni, passkey, registro accessi,
impostazioni, eventi del centro notifiche e iscrizioni push.

Lo schema `easyfatt` resta in sola lettura: viene riscritto dal servizio di sincronizzazione.
"""
import json

SECTIONS = [
    ("oggi", "Oggi"),
    ("andamento", "Andamento"),
    ("grafici", "Grafici"),
    ("vendite", "Vendite"),
    ("fatture", "Fatture"),
    ("altro", "Altro"),
]
SECTION_KEYS = [k for k, _ in SECTIONS]

# canali degli avvisi -> sezione che un viewer deve avere per vederli
CHANNELS = {
    "riepilogo": ("Riepilogo giornata", "oggi"),
    "fatture": ("Fatture emesse", "fatture"),
    "fornitori": ("Fatture fornitori", "fatture"),
    "sistema": ("Aggiornamento dati", "altro"),
    "comande": ("Comande e conti chiusi", "vendite"),
    "app": ("Nuove versioni dell'app", None),   # per tutti
}

ROLES = ["owner", "admin", "reader", "viewer"]

MIGRATIONS = """
CREATE SCHEMA IF NOT EXISTS app;
CREATE TABLE IF NOT EXISTS app.users (
  id serial PRIMARY KEY,
  email text NOT NULL UNIQUE,
  nome text NOT NULL DEFAULT '',
  ruolo text NOT NULL CHECK (ruolo IN ('owner','admin','reader','viewer')),
  password_hash text NOT NULL,
  must_change_password boolean NOT NULL DEFAULT true,
  totp_secret text,
  totp_enabled boolean NOT NULL DEFAULT false,
  active boolean NOT NULL DEFAULT true,
  sections text[] NOT NULL DEFAULT '{}',
  push_muted_channels text[] NOT NULL DEFAULT '{}',
  created_at timestamptz NOT NULL DEFAULT now(),
  last_login_at timestamptz
);
CREATE UNIQUE INDEX IF NOT EXISTS users_one_owner ON app.users ((ruolo)) WHERE ruolo = 'owner';
CREATE TABLE IF NOT EXISTS app.sessions (
  token_hash text PRIMARY KEY,
  user_id int NOT NULL REFERENCES app.users(id) ON DELETE CASCADE,
  stage text NOT NULL CHECK (stage IN ('totp','setup','full')),
  expires_at timestamptz NOT NULL,
  ip text, ua text,
  impersonator_id int REFERENCES app.users(id) ON DELETE CASCADE,
  challenge text,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS sessions_user ON app.sessions (user_id);
CREATE TABLE IF NOT EXISTS app.passkeys (
  id serial PRIMARY KEY,
  user_id int NOT NULL REFERENCES app.users(id) ON DELETE CASCADE,
  credential_id bytea NOT NULL UNIQUE,
  public_key bytea NOT NULL,
  sign_count bigint NOT NULL DEFAULT 0,
  transports text[] NOT NULL DEFAULT '{}',
  nome text NOT NULL DEFAULT 'Passkey',
  created_at timestamptz NOT NULL DEFAULT now(),
  last_used_at timestamptz
);
CREATE TABLE IF NOT EXISTS app.access_log (
  id bigserial PRIMARY KEY,
  user_id int, email text, action text NOT NULL, ip text, ua text, detail text,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS app.settings (key text PRIMARY KEY, value jsonb NOT NULL);
CREATE TABLE IF NOT EXISTS app.events (
  id bigserial PRIMARY KEY,
  channel text NOT NULL, type text NOT NULL, title text NOT NULL, body text NOT NULL DEFAULT '',
  url text, ref text, data jsonb, dedupe_key text UNIQUE,
  admin_only boolean NOT NULL DEFAULT false, owner_only boolean NOT NULL DEFAULT false,
  created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS app.event_reads (
  user_id int NOT NULL REFERENCES app.users(id) ON DELETE CASCADE,
  event_id bigint NOT NULL REFERENCES app.events(id) ON DELETE CASCADE,
  read_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, event_id)
);
CREATE TABLE IF NOT EXISTS app.push_subscriptions (
  id serial PRIMARY KEY,
  user_id int NOT NULL REFERENCES app.users(id) ON DELETE CASCADE,
  endpoint text NOT NULL UNIQUE, p256dh text NOT NULL, auth text NOT NULL,
  ua text, created_at timestamptz NOT NULL DEFAULT now(), last_ok_at timestamptz
);
"""


def migrate(db):
    db.exec("SELECT pg_advisory_xact_lock(424242)")
    db.exec(MIGRATIONS)


def get_setting(db, key, default=None):
    r = db.one("SELECT value FROM app.settings WHERE key = %(k)s", {"k": key})
    return r["value"] if r else default


def set_setting(db, key, value):
    db.exec("INSERT INTO app.settings (key, value) VALUES (%(k)s, %(v)s) "
            "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value", {"k": key, "v": json.dumps(value)})


def log(db, action, user=None, request=None, detail=None, email=None):
    db.exec("INSERT INTO app.access_log (user_id, email, action, ip, ua, detail) VALUES (%(u)s, %(e)s, %(a)s, %(ip)s, %(ua)s, %(d)s)", {
        "u": user["id"] if user else None, "e": email or (user["email"] if user else None), "a": action,
        "ip": client_ip(request) if request else None,
        "ua": (request.headers.get("user-agent", "")[:200] if request else None), "d": detail})


def client_ip(request):
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "")) or ""
