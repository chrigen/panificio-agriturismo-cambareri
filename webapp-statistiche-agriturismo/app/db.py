"""Connessioni al database.

- `run(fn)`: transazione di SOLA LETTURA, per i dati di Easyfatt (schema `easyfatt`).
- `wrun(fn)`: transazione di scrittura, solo per le tabelle della webapp (schema `app`).
"""
import os

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

pool = ConnectionPool(os.environ["DATABASE_URL"], min_size=1, max_size=6, open=False,
                      kwargs={"row_factory": dict_row, "autocommit": False})


class DB:
    def __init__(self, conn):
        self.c = conn

    def all(self, sql, params=None):
        with self.c.cursor() as cur:
            cur.execute(sql, params or {})
            return [dict(r) for r in cur.fetchall()] if cur.description else []

    def one(self, sql, params=None):
        rows = self.all(sql, params)
        return rows[0] if rows else None

    def exec(self, sql, params=None):
        with self.c.cursor() as cur:
            cur.execute(sql, params or {})
            return cur.rowcount


def run(fn, *args):
    with pool.connection() as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        conn.execute("SET LOCAL statement_timeout = '20s'")
        try:
            return fn(DB(conn), *args)
        finally:
            conn.rollback()


def wrun(fn, *args):
    with pool.connection() as conn:
        conn.execute("SET LOCAL statement_timeout = '10s'")
        try:
            r = fn(DB(conn), *args)
            conn.commit()
            return r
        except BaseException:
            conn.rollback()
            raise
