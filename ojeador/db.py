# -*- coding: utf-8 -*-
"""SQLite: ofertas, puntuaciones, candidaturas y registro de actividad.

Un solo fichero. Sin servidor. Si se pierde, se vuelve a lanzar `ojeador fetch`.
"""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone

ESQUEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id           TEXT PRIMARY KEY,
    source       TEXT NOT NULL,
    external_id  TEXT,
    company      TEXT,
    title        TEXT,
    location     TEXT,
    url          TEXT,
    description  TEXT,
    posted_at    TEXT,
    fetched_at   TEXT,
    remote       INTEGER DEFAULT 0,
    salary_text  TEXT,
    score        REAL DEFAULT 0,
    reasons      TEXT,
    status       TEXT DEFAULT 'nuevo'
);
CREATE INDEX IF NOT EXISTS idx_jobs_score ON jobs(score DESC);
CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);

CREATE TABLE IF NOT EXISTS applications (
    job_id      TEXT PRIMARY KEY REFERENCES jobs(id),
    created_at  TEXT,
    model       TEXT,
    payload     TEXT,
    status      TEXT DEFAULT 'borrador'
);

CREATE TABLE IF NOT EXISTS events (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    ts      TEXT,
    job_id  TEXT,
    tipo    TEXT,
    detalle TEXT
);
"""

ESTADOS = ["nuevo", "puntuado", "preparado", "aprobado", "enviado", "descartado"]


def ahora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class DB:
    def __init__(self, ruta: str):
        os.makedirs(os.path.dirname(os.path.abspath(ruta)), exist_ok=True)
        self.ruta = ruta
        self.con = sqlite3.connect(ruta)
        self.con.row_factory = sqlite3.Row
        self.con.executescript(ESQUEMA)
        self.con.commit()

    # ── ofertas ───────────────────────────────────────────────────
    def insertar_oferta(self, o: dict) -> bool:
        """True si era nueva."""
        cur = self.con.execute(
            """INSERT OR IGNORE INTO jobs
               (id, source, external_id, company, title, location, url, description,
                posted_at, fetched_at, remote, salary_text)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (o["id"], o["source"], o.get("external_id"), o.get("company"),
             o.get("title"), o.get("location"), o.get("url"), o.get("description"),
             o.get("posted_at"), ahora(), 1 if o.get("remote") else 0,
             o.get("salary_text")))
        self.con.commit()
        return cur.rowcount > 0

    def guardar_puntuacion(self, job_id: str, score: float, motivos: list[str]):
        self.con.execute(
            "UPDATE jobs SET score=?, reasons=?, status=CASE WHEN status='nuevo' "
            "THEN 'puntuado' ELSE status END WHERE id=?",
            (score, json.dumps(motivos, ensure_ascii=False), job_id))
        self.con.commit()

    def ofertas(self, estado: str | None = None, min_score: float = 0,
                limite: int = 500) -> list[sqlite3.Row]:
        sql = "SELECT * FROM jobs WHERE score >= ?"
        args: list = [min_score]
        if estado:
            sql += " AND status = ?"
            args.append(estado)
        sql += " ORDER BY score DESC LIMIT ?"
        args.append(limite)
        return self.con.execute(sql, args).fetchall()

    def oferta(self, job_id: str) -> sqlite3.Row | None:
        return self.con.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()

    def marcar(self, job_id: str, estado: str):
        if estado not in ESTADOS:
            raise ValueError(f"Estado no válido: {estado}")
        self.con.execute("UPDATE jobs SET status=? WHERE id=?", (estado, job_id))
        self.con.commit()

    # ── candidaturas ──────────────────────────────────────────────
    def guardar_candidatura(self, job_id: str, payload: dict, modelo: str):
        self.con.execute(
            """INSERT INTO applications (job_id, created_at, model, payload, status)
               VALUES (?,?,?,?, 'borrador')
               ON CONFLICT(job_id) DO UPDATE SET
                 created_at=excluded.created_at, model=excluded.model,
                 payload=excluded.payload""",
            (job_id, ahora(), modelo, json.dumps(payload, ensure_ascii=False)))
        self.con.execute("UPDATE jobs SET status='preparado' WHERE id=?", (job_id,))
        self.con.commit()

    def candidatura(self, job_id: str) -> dict | None:
        fila = self.con.execute("SELECT * FROM applications WHERE job_id=?",
                                (job_id,)).fetchone()
        if not fila:
            return None
        d = dict(fila)
        d["payload"] = json.loads(d["payload"])
        return d

    def candidaturas(self) -> list[sqlite3.Row]:
        return self.con.execute(
            "SELECT a.*, j.company, j.title, j.url, j.score FROM applications a "
            "JOIN jobs j ON j.id = a.job_id ORDER BY j.score DESC").fetchall()

    # ── actividad y límites ───────────────────────────────────────
    def log(self, tipo: str, detalle: str = "", job_id: str | None = None):
        self.con.execute("INSERT INTO events (ts, job_id, tipo, detalle) VALUES (?,?,?,?)",
                         (ahora(), job_id, tipo, detalle))
        self.con.commit()

    def enviadas_hoy(self) -> int:
        hoy = datetime.now(timezone.utc).date().isoformat()
        return self.con.execute(
            "SELECT COUNT(*) c FROM events WHERE tipo='enviada' AND ts LIKE ?",
            (hoy + "%",)).fetchone()["c"]

    def estadisticas(self) -> dict:
        c = self.con.execute
        return {
            "ofertas": c("SELECT COUNT(*) n FROM jobs").fetchone()["n"],
            "puntuadas": c("SELECT COUNT(*) n FROM jobs WHERE score>0").fetchone()["n"],
            "preparadas": c("SELECT COUNT(*) n FROM applications").fetchone()["n"],
            "enviadas": c("SELECT COUNT(*) n FROM jobs WHERE status='enviado'").fetchone()["n"],
            "hoy": self.enviadas_hoy(),
            "fuentes": [dict(r) for r in c(
                "SELECT source, COUNT(*) n FROM jobs GROUP BY source ORDER BY n DESC")],
        }
