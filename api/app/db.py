"""Databasekobling (psycopg 3) og automatisk fylling av syntetiske data ved oppstart."""
from __future__ import annotations

import logging
import os
import time

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .generator import lag_datasett, til_sql

log = logging.getLogger("kontoscript")

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://konto:konto@localhost:5432/konto")


class Database:
    def __init__(self, url: str = DATABASE_URL):
        self.pool = ConnectionPool(url, min_size=1, max_size=5, kwargs={"row_factory": dict_row}, open=False)

    def apne(self, forsok: int = 30):
        for i in range(forsok):
            try:
                self.pool.open(wait=True, timeout=5)
                return
            except Exception as e:  # databasen starter fortsatt
                log.info("Venter på database (%s/%s): %s", i + 1, forsok, e)
                time.sleep(2)
        raise RuntimeError("Fikk ikke kontakt med databasen")

    def lukk(self):
        self.pool.close()

    def hent(self, sql: str, params: tuple = ()) -> list[dict]:
        with self.pool.connection() as conn:
            return conn.execute(sql, params).fetchall()

    def fyll_hvis_tom(self):
        with self.pool.connection() as conn:
            antall = conn.execute("SELECT count(*) AS n FROM person").fetchone()["n"]
            if antall:
                log.info("Databasen har allerede %s personer, hopper over seeding", antall)
                return
            log.info("Fyller databasen med syntetiske data ...")
            conn.execute(til_sql(lag_datasett()).replace("BEGIN;", "").replace("COMMIT;", ""))
            log.info("Ferdig")


def koble_til() -> Database:
    db = Database()
    db.apne()
    db.fyll_hvis_tom()
    return db


__all__ = ["Database", "koble_til", "psycopg"]
