"""Copia tutte le tabelle di un archivio Easyfatt (.eft, database Firebird) in Postgres.

Gira in un processo a sé, perché la libreria Firebird da caricare dipende dalla
versione del file (ODS 11 = Firebird 2.5, ODS 12 = Firebird 3).

Le tabelle finiscono nello schema `easyfatt_new`; solo se la copia riesce per
intero lo schema viene scambiato con `easyfatt` in un'unica transazione, così la
webapp vede sempre o i dati vecchi o quelli nuovi, mai una copia a metà.

Uso: python -m sync.mirror <file.eft> <ods>   (stampa una riga JSON col riepilogo)
"""
import datetime as dt
import decimal
import json
import os
import sys
import time

import psycopg
from psycopg import sql

from .engine import load_firebird

TARGET = "easyfatt"
STAGING = "easyfatt_new"
OLD = "easyfatt_old"


def pg_type(ftype, sub_type, scale, precision, length):
    """Tipo Postgres per un campo Firebird (codici RDB$FIELD_TYPE)."""
    if ftype in (7, 8, 16) and scale and scale < 0:
        p = precision or 18
        return f"numeric({max(p, -scale)},{-scale})"
    return {
        7: "smallint",
        8: "integer",
        16: "bigint",
        10: "real",
        27: "double precision",
        11: "double precision",
        12: "date",
        13: "time",
        35: "timestamp",
        14: "text",
        37: "text",
        40: "text",
        23: "boolean",
        261: "text" if sub_type == 1 else "bytea",
    }.get(ftype, "text")


def clean(value, is_char, is_text=True):
    if value is None:
        return None
    if isinstance(value, str):
        value = value.replace("\x00", "")
        return value.rstrip(" ") if is_char else value
    if isinstance(value, (bytes, bytearray)):
        if is_text:
            value = value.decode("cp1252", errors="replace").replace("\x00", "")
            return value.rstrip(" ") if is_char else value
        return bytes(value)
    if isinstance(value, (int, float, decimal.Decimal, dt.date, dt.time, dt.datetime, bool)):
        return value
    if hasattr(value, "read"):  # BlobReader
        data = value.read()
        value.close()
        return clean(data, False, is_text)
    return str(value)


def read_schema(fbcur):
    fbcur.execute(
        """
        SELECT TRIM(r.RDB$RELATION_NAME)
        FROM RDB$RELATIONS r
        WHERE COALESCE(r.RDB$SYSTEM_FLAG, 0) = 0 AND r.RDB$VIEW_BLR IS NULL
        ORDER BY 1
        """
    )
    tables = [row[0] for row in fbcur.fetchall()]
    schema = {}
    for t in tables:
        fbcur.execute(
            """
            SELECT TRIM(rf.RDB$FIELD_NAME), f.RDB$FIELD_TYPE, f.RDB$FIELD_SUB_TYPE,
                   f.RDB$FIELD_SCALE, f.RDB$FIELD_PRECISION, f.RDB$FIELD_LENGTH
            FROM RDB$RELATION_FIELDS rf
            JOIN RDB$FIELDS f ON f.RDB$FIELD_NAME = rf.RDB$FIELD_SOURCE
            WHERE rf.RDB$RELATION_NAME = ?
              AND f.RDB$COMPUTED_BLR IS NULL
            ORDER BY rf.RDB$FIELD_POSITION
            """,
            (t,),
        )
        schema[t] = [
            {
                "name": r[0],
                "fb_type": r[1],
                "pg_type": pg_type(r[1], r[2], r[3], r[4], r[5]),
                "is_char": r[1] == 14,
            }
            for r in fbcur.fetchall()
        ]
    return schema


def read_primary_keys(fbcur):
    fbcur.execute(
        """
        SELECT TRIM(rc.RDB$RELATION_NAME), TRIM(s.RDB$FIELD_NAME)
        FROM RDB$RELATION_CONSTRAINTS rc
        JOIN RDB$INDEX_SEGMENTS s ON s.RDB$INDEX_NAME = rc.RDB$INDEX_NAME
        WHERE rc.RDB$CONSTRAINT_TYPE = 'PRIMARY KEY'
        ORDER BY rc.RDB$RELATION_NAME, s.RDB$FIELD_POSITION
        """
    )
    pks = {}
    for table, col in fbcur.fetchall():
        pks.setdefault(table, []).append(col)
    return pks


def db_charset(fdb, path):
    """Codifica predefinita dell'archivio: leggere in UTF8 moltiplica per 4 la
    dimensione dei campi di testo e le tabelle larghe superano il limite di 64 KB."""
    con = fdb.connect(database=path, user="SYSDBA", password="masterkey")
    cur = con.cursor()
    cur.execute("SELECT TRIM(RDB$CHARACTER_SET_NAME) FROM RDB$DATABASE")
    name = (cur.fetchone()[0] or "NONE").strip()
    con.close()
    return "WIN1252" if name in ("NONE", "OCTETS", "") else name


def mirror(path, ods, database_url):
    fdb = load_firebird(ods)
    started = time.time()
    charset = os.environ.get("FB_CHARSET") or db_charset(fdb, path)
    con = fdb.connect(database=path, user="SYSDBA", password="masterkey", charset=charset)
    # Transazione di sola lettura con snapshot: vediamo l'archivio così com'è.
    con.default_tpb = bytes([fdb.isc_tpb_version3, fdb.isc_tpb_read, fdb.isc_tpb_concurrency])
    fbcur = con.cursor()
    schema = read_schema(fbcur)
    pks = read_primary_keys(fbcur)

    summary = {"charset": charset, "ods": ods, "tables": 0, "rows": 0, "per_table": {}}
    with psycopg.connect(database_url, autocommit=False) as pg:
        with pg.cursor() as cur:
            cur.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(STAGING)))
            cur.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(STAGING)))
            cur.execute(
                sql.SQL(
                    "CREATE TABLE {}._columns (table_name text, column_name text, position int, "
                    "fb_type int, pg_type text, is_primary_key boolean)"
                ).format(sql.Identifier(STAGING))
            )
            for table, cols in schema.items():
                if not cols:
                    continue
                tname = table.lower()
                coldefs = sql.SQL(", ").join(
                    sql.SQL("{} {}").format(sql.Identifier(c["name"].lower()), sql.SQL(c["pg_type"]))
                    for c in cols
                )
                cur.execute(
                    sql.SQL("CREATE TABLE {}.{} ({})").format(
                        sql.Identifier(STAGING), sql.Identifier(tname), coldefs
                    )
                )
                pk = set(pks.get(table, []))
                for i, c in enumerate(cols):
                    cur.execute(
                        sql.SQL("INSERT INTO {}._columns VALUES (%s,%s,%s,%s,%s,%s)").format(
                            sql.Identifier(STAGING)
                        ),
                        (tname, c["name"].lower(), i, c["fb_type"], c["pg_type"], c["name"] in pk),
                    )

                select = 'SELECT {} FROM "{}"'.format(
                    ", ".join('"{}"'.format(c["name"].replace('"', '""')) for c in cols),
                    table.replace('"', '""'),
                )
                try:
                    fbcur.execute(select)
                except Exception as e:
                    raise RuntimeError(f"tabella {table} ({len(cols)} colonne): {e}") from e
                is_char = [c["is_char"] for c in cols]
                is_text = [c["pg_type"] == "text" for c in cols]
                n = 0
                copy_sql = sql.SQL("COPY {}.{} ({}) FROM STDIN").format(
                    sql.Identifier(STAGING),
                    sql.Identifier(tname),
                    sql.SQL(", ").join(sql.Identifier(c["name"].lower()) for c in cols),
                )
                with cur.copy(copy_sql) as copy:
                    while True:
                        rows = fbcur.fetchmany(2000)
                        if not rows:
                            break
                        for row in rows:
                            copy.write_row([clean(v, is_char[i], is_text[i]) for i, v in enumerate(row)])
                        n += len(rows)
                if pk:
                    cols_pk = [c["name"].lower() for c in cols if c["name"] in pk]
                    if cols_pk:
                        cur.execute(
                            sql.SQL("CREATE INDEX ON {}.{} ({})").format(
                                sql.Identifier(STAGING),
                                sql.Identifier(tname),
                                sql.SQL(", ").join(sql.Identifier(x) for x in cols_pk),
                            )
                        )
                # indici utili alle statistiche (collegamenti fra documenti, righe e articoli)
                for c in cols:
                    cn = c["name"].lower()
                    if cn in ("iddoc", "idarticoloscaricato", "idanagr", "data") and c["name"] not in pk:
                        cur.execute(
                            sql.SQL("CREATE INDEX ON {}.{} ({})").format(
                                sql.Identifier(STAGING), sql.Identifier(tname), sql.Identifier(cn)
                            )
                        )
                summary["per_table"][tname] = n
                summary["tables"] += 1
                summary["rows"] += n

            # Scambio atomico: la webapp passa dai dati vecchi ai nuovi in un colpo.
            cur.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(OLD)))
            cur.execute(
                "SELECT 1 FROM information_schema.schemata WHERE schema_name = %s", (TARGET,)
            )
            if cur.fetchone():
                cur.execute(
                    sql.SQL("ALTER SCHEMA {} RENAME TO {}").format(
                        sql.Identifier(TARGET), sql.Identifier(OLD)
                    )
                )
            cur.execute(
                sql.SQL("ALTER SCHEMA {} RENAME TO {}").format(
                    sql.Identifier(STAGING), sql.Identifier(TARGET)
                )
            )
            cur.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(OLD)))
        pg.commit()
    con.close()
    summary["seconds"] = round(time.time() - started, 1)
    return summary


if __name__ == "__main__":
    path, ods = sys.argv[1], int(sys.argv[2])
    result = mirror(path, ods, os.environ["DATABASE_URL"])
    print("MIRROR_RESULT " + json.dumps(result))
