"""Ciclo principale: controlla B.eft su Drive e, quando cambia, lo ricopia in Postgres.

Variabili d'ambiente:
  DATABASE_URL                 Postgres di destinazione
  GOOGLE_SERVICE_ACCOUNT_JSON  chiave JSON dell'account di servizio (la imposta Christian)
  DRIVE_FILE_ID                id di B.eft su Drive
  DRIVE_FOLDER_ID, DRIVE_FILE_NAME  (facoltative) per ritrovarlo se l'id cambia
  POLL_SECONDS                 ogni quanto controllare (default 300)
  WORK_DIR                     cartella di lavoro (default /tmp/easyfatt)
"""
import json
import os
import shutil
import subprocess
import sys
import time
import traceback

import psycopg

from .drive import Drive
from .engine import lib_path_for, read_ods

POLL = int(os.environ.get("POLL_SECONDS", "300"))
WORK = os.environ.get("WORK_DIR", "/tmp/easyfatt")
DB = os.environ["DATABASE_URL"]


def log(msg):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), msg, flush=True)


def init_meta():
    with psycopg.connect(DB, autocommit=True) as pg:
        pg.execute("CREATE SCHEMA IF NOT EXISTS sync_meta")
        pg.execute(
            """
            CREATE TABLE IF NOT EXISTS sync_meta.runs (
                id bigserial PRIMARY KEY,
                started_at timestamptz NOT NULL DEFAULT now(),
                finished_at timestamptz,
                drive_modified_time timestamptz,
                drive_md5 text,
                size_bytes bigint,
                ods int,
                status text NOT NULL,          -- running | ok | failed
                tables int,
                rows bigint,
                seconds numeric,
                detail jsonb,
                error text
            )
            """
        )


def last_ok_md5():
    with psycopg.connect(DB) as pg:
        row = pg.execute(
            "SELECT drive_md5 FROM sync_meta.runs WHERE status = 'ok' ORDER BY id DESC LIMIT 1"
        ).fetchone()
    return row[0] if row else None


def failed_md5s():
    """md5 già provati e falliti: non li riscarichiamo finché il file non cambia."""
    with psycopg.connect(DB) as pg:
        rows = pg.execute(
            "SELECT DISTINCT drive_md5 FROM sync_meta.runs "
            "WHERE status = 'failed' AND started_at > now() - interval '1 day'"
        ).fetchall()
    return {r[0] for r in rows}


def start_run(meta):
    with psycopg.connect(DB, autocommit=True) as pg:
        return pg.execute(
            "INSERT INTO sync_meta.runs (drive_modified_time, drive_md5, size_bytes, status) "
            "VALUES (%s, %s, %s, 'running') RETURNING id",
            (meta["modifiedTime"], meta.get("md5Checksum"), int(meta.get("size", 0))),
        ).fetchone()[0]


def finish_run(run_id, status, ods=None, summary=None, error=None):
    summary = summary or {}
    with psycopg.connect(DB, autocommit=True) as pg:
        pg.execute(
            "UPDATE sync_meta.runs SET finished_at = now(), status = %s, ods = %s, tables = %s, "
            "rows = %s, seconds = %s, detail = %s, error = %s WHERE id = %s",
            (
                status,
                ods,
                summary.get("tables"),
                summary.get("rows"),
                summary.get("seconds"),
                json.dumps(summary.get("per_table")) if summary else None,
                error,
                run_id,
            ),
        )


def run_mirror(path, ods):
    env = dict(os.environ)
    extra = lib_path_for(ods)
    if extra:
        env["LD_LIBRARY_PATH"] = extra + (":" + env["LD_LIBRARY_PATH"] if env.get("LD_LIBRARY_PATH") else "")
    proc = subprocess.run(
        [sys.executable, "-m", "sync.mirror", path, str(ods)],
        env=env,
        capture_output=True,
        text=True,
        timeout=1800,
        cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    )
    for line in proc.stdout.splitlines():
        if line.startswith("MIRROR_RESULT "):
            return json.loads(line[len("MIRROR_RESULT "):])
    raise RuntimeError((proc.stderr or proc.stdout or "mirror senza output")[-3000:])


def sync_once(drive):
    meta = drive.find_file(
        os.environ.get("DRIVE_FILE_ID"),
        os.environ.get("DRIVE_FOLDER_ID"),
        os.environ.get("DRIVE_FILE_NAME", "B.eft"),
    )
    md5 = meta.get("md5Checksum")
    if md5 and md5 == last_ok_md5():
        return "invariato"
    if md5 and md5 in failed_md5s():
        return "stessa copia già scartata, aspetto il prossimo caricamento"

    os.makedirs(WORK, exist_ok=True)
    download = os.path.join(WORK, "download.eft")
    work = os.path.join(WORK, "work.eft")
    run_id = start_run(meta)
    ods = None
    try:
        log(f"nuova versione su Drive ({meta['modifiedTime']}, {int(meta['size']) // 1024} KB): scarico")
        got = drive.download(meta["id"], download)
        if md5 and got != md5:
            raise RuntimeError("download incompleto: md5 diverso da quello di Drive")
        page_size, ods = read_ods(download)
        if os.path.getsize(download) % page_size:
            raise RuntimeError("dimensione non multipla della pagina: copia troncata")
        # Lavoriamo su una copia: Firebird scrive nell'intestazione quando apre il file.
        shutil.copyfile(download, work)
        summary = run_mirror(work, ods)
        finish_run(run_id, "ok", ods, summary)
        return f"aggiornato: {summary['tables']} tabelle, {summary['rows']} righe in {summary['seconds']} s"
    except Exception as e:
        finish_run(run_id, "failed", ods, error=str(e)[-3000:])
        raise
    finally:
        for p in (download, work):
            if os.path.exists(p):
                os.remove(p)


def main():
    init_meta()
    while not os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON"):
        log("manca GOOGLE_SERVICE_ACCOUNT_JSON: impostala su Railway, intanto aspetto")
        time.sleep(600)
    drive = Drive()
    log(f"avvio: controllo ogni {POLL} s come {drive.email}")
    while True:
        try:
            log(sync_once(drive))
        except Exception:
            log("errore, tengo l'ultima copia buona:\n" + traceback.format_exc())
        time.sleep(POLL)


if __name__ == "__main__":
    main()
