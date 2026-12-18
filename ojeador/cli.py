# -*- coding: utf-8 -*-
"""Línea de comandos: el proceso paso a paso.

    python -m ojeador fetch            # 1. trae ofertas de las fuentes
    python -m ojeador rank             # 2. puntúa y ordena
    python -m ojeador tailor --top 5   # 3. prepara las 5 mejores
    python -m ojeador list             # 4. mira la lista
    python -m ojeador send ID          # 5. marca como enviada
    python -m ojeador serve            # 6. panel web
"""
from __future__ import annotations

import argparse
import json
import sys

from . import config, export, rank, sources, tailor
from .db import DB


def _db(cfg) -> DB:
    return DB(cfg.db_path)


def _print(msg=""):
    print(msg, flush=True)


# ─────────────────────────── comandos ───────────────────────────
def cmd_fetch(cfg, args):
    db = _db(cfg)
    _print("Buscando ofertas en las fuentes activas...\n")
    ofertas, errores = sources.recolectar(cfg, progreso=_print)
    nuevas = sources.guardar_ofertas(db, ofertas)
    db.log("fetch", f"{len(ofertas)} encontradas, {nuevas} nuevas")
    _print(f"\nTotal encontradas: {len(ofertas)}  ·  nuevas: {nuevas}")
    if errores:
        _print(f"Fuentes con problemas: {len(errores)}")
        for e in errores[:8]:
            _print(f"  · {e['fuente']}: {e['error']}")
    return 0


def cmd_rank(cfg, args):
    db = _db(cfg)
    filas = db.ofertas(limite=5000)
    min_score = args.min_score if args.min_score is not None else 0
    n, altas = 0, 0
    for fila in filas:
        o = dict(fila)
        score, motivos = rank.puntuar(o, cfg)
        db.guardar_puntuacion(o["id"], score, motivos)
        n += 1
        if score >= 70:
            altas += 1
    _print(f"Puntuadas {n} ofertas · {altas} con prioridad alta (≥70)")
    umbral = cfg.buscar.get("min_score", 35)
    _print(f"Por encima del umbral ({umbral}): "
           f"{len(db.ofertas(min_score=umbral, limite=5000))}")
    return 0


def cmd_list(cfg, args):
    db = _db(cfg)
    umbral = args.min_score if args.min_score is not None else cfg.buscar.get("min_score", 35)
    filas = db.ofertas(min_score=umbral, limite=args.limit)
    if not filas:
        _print("No hay ofertas. Ejecuta primero: python -m ojeador fetch && "
               "python -m ojeador rank")
        return 0
    _print(f"{'PTS':>4}  {'ESTADO':<10} {'EMPRESA':<22} {'PUESTO':<44} UBICACIÓN")
    _print("─" * 118)
    for f in filas:
        _print(f"{f['score']:>4.0f}  {f['status']:<10} {(f['company'] or '')[:21]:<22} "
               f"{(f['title'] or '')[:43]:<44} {(f['location'] or '')[:26]}")
    _print(f"\n{len(filas)} ofertas · etiqueta: {rank.etiqueta(filas[0]['score'])} la primera")
    return 0


def cmd_show(cfg, args):
    db = _db(cfg)
    fila = db.oferta(args.job_id)
    if not fila:
        _print("No existe esa oferta.")
        return 1
    o = dict(fila)
    _print(f"{o['company']} — {o['title']}\n{o['url']}\nScore {o['score']} · {o['status']}\n")
    for m in json.loads(o["reasons"] or "[]"):
        _print(f"  · {m}")
    cand = db.candidatura(args.job_id)
    if cand:
        _print("\n" + "─" * 70 + "\n")
        _print(export.a_markdown(o, cand["payload"]))
    else:
        _print("\n(sin candidatura preparada: python -m ojeador tailor --job "
               f"{args.job_id})")
    return 0


def _preparar(cfg, db, filas, offline, con_docx=True):
    hechos = 0
    for fila in filas:
        o = dict(fila)
        _print(f"· {o['company']} — {o['title'][:60]}")
        cand = tailor.generar_candidatura(o, cfg, offline=offline)
        db.guardar_candidatura(o["id"], cand, cand.get("modo", ""))
        ruta = export.guardar_markdown(cfg.out_dir, o, cand)
        if con_docx:
            export.carta_docx(cfg.out_dir, o, cand, cfg.candidato)
        _print(f"  guardado en {ruta}")
        hechos += 1
    return hechos


def cmd_tailor(cfg, args):
    db = _db(cfg)
    if args.job:
        fila = db.oferta(args.job)
        if not fila:
            _print("No existe esa oferta.")
            return 1
        filas = [fila]
    else:
        filas = db.ofertas(min_score=args.min_score or 50, limite=args.top)
    if not filas:
        _print("Nada que preparar. Baja el umbral con --min-score o lanza fetch+rank.")
        return 0
    _print(f"Preparando {len(filas)} candidaturas "
           f"({'offline' if args.offline else 'Ollama'})...\n")
    n = _preparar(cfg, db, filas, args.offline, con_docx=not args.sin_docx)
    db.log("tailor", f"{n} candidaturas generadas")
    _print(f"\nListo: {n} candidaturas en {cfg.out_dir}")
    return 0


def cmd_run(cfg, args):
    cmd_fetch(cfg, args)
    _print()
    cmd_rank(cfg, args)
    _print()
    args.top = args.top or cfg.limites.get("max_tailor_per_run", 10)
    args.min_score = args.min_score or 50
    args.job = None
    args.sin_docx = False
    return cmd_tailor(cfg, args)


def cmd_send(cfg, args):
    db = _db(cfg)
    tope = cfg.limites.get("max_per_day", 25)
    if db.enviadas_hoy() >= tope:
        _print(f"Tope diario alcanzado ({tope}). Mañana más: el volumen sin filtro "
               "quema tu nombre en las ATS.")
        return 1
    db.marcar(args.job_id, "enviado")
    db.log("enviada", "marcada a mano por el usuario", args.job_id)
    _print(f"Marcada como enviada. Hoy: {db.enviadas_hoy()}/{tope}")
    return 0


def cmd_export(cfg, args):
    db = _db(cfg)
    if args.job:
        filas = [db.oferta(args.job)]
        filas = [f for f in filas if f]
    else:
        filas = db.ofertas(min_score=args.min_score or 50, limite=args.limit)
    if not filas:
        _print("Nada que exportar.")
        return 0
    carpetas = []
    for fila in filas:
        o = dict(fila)
        cand = db.candidatura(o["id"])
        if not cand:
            continue
        carpeta = cfg.out_dir
        carpetas.append(export.guardar_markdown(carpeta, o, cand["payload"]))
        export.carta_docx(carpeta, o, cand["payload"], cfg.candidato)
    _print(f"Exportados {len(carpetas)} documentos en {cfg.out_dir}")
    return 0


def cmd_stats(cfg, args):
    db = _db(cfg)
    e = db.estadisticas()
    _print(f"Ofertas en base:  {e['ofertas']}")
    _print(f"Puntuadas:        {e['puntuadas']}")
    _print(f"Candidaturas:     {e['preparadas']}")
    _print(f"Enviadas:         {e['enviadas']}  (hoy {e['hoy']}/{cfg.limites.get('max_per_day', 25)})")
    if e["fuentes"]:
        _print("\nPor fuente:")
        for f in e["fuentes"]:
            _print(f"  {f['source']:<12} {f['n']}")
    return 0


def cmd_serve(cfg, args):
    from .web import arrancar
    arrancar(cfg, host=args.host, port=args.port)
    return 0


def cmd_demo(cfg, args):
    """Carga tres ofertas inventadas para probar el flujo sin internet."""
    db = _db(cfg)
    ejemplos = [
        {"id": "demo1", "source": "demo", "external_id": "1",
         "company": "Shiji", "title": "Implementation Specialist — Hotel PMS",
         "location": "Madrid, Spain", "url": "https://example.com/1", "remote": False,
         "posted_at": None, "salary_text": "",
         "description": "Onboarding de PMS en hoteles. Requiere experiencia en operativa "
                        "hotelera, APIs e integraciones, inglés y español fluidos. Demo de "
                        "producto y gestión de expectativas."},
        {"id": "demo2", "source": "demo", "external_id": "2",
         "company": "Datadog", "title": "Solutions Engineer (EMEA, remote)",
         "location": "Remote, Spain", "url": "https://example.com/2", "remote": True,
         "posted_at": None, "salary_text": "",
         "description": "Pre-sales técnica para SaaS de observabilidad. Discovery, demos, "
                        "proof of concept y APIs. Se valora SQL y Python."},
        {"id": "demo3", "source": "demo", "external_id": "3",
         "company": "BigCorp", "title": "Senior Sales Engineer (US only)",
         "location": "New York, USA", "url": "https://example.com/3", "remote": False,
         "posted_at": None, "salary_text": "",
         "description": "8+ years of pre-sales experience required. Security clearance needed."},
    ]
    for o in ejemplos:
        db.insertar_oferta(o)
    _print("3 ofertas de demo cargadas. Ahora: python -m ojeador rank")
    return 0


# ─────────────────────────── parser ───────────────────────────
def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="ojeador", description="Ojeador AI — buscador y "
                                "preparador de candidaturas con Ollama")
    p.add_argument("--config", help="ruta alternativa de config.json")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("fetch", help="trae ofertas de las fuentes").set_defaults(func=cmd_fetch)

    r = sub.add_parser("rank", help="puntúa las ofertas")
    r.add_argument("--min-score", type=float)
    r.set_defaults(func=cmd_rank)

    l = sub.add_parser("list", help="lista las mejores")
    l.add_argument("--min-score", type=float)
    l.add_argument("--limit", type=int, default=30)
    l.set_defaults(func=cmd_list)

    s = sub.add_parser("show", help="detalle de una oferta")
    s.add_argument("job_id")
    s.set_defaults(func=cmd_show)

    t = sub.add_parser("tailor", help="genera candidaturas")
    t.add_argument("--top", type=int, default=5)
    t.add_argument("--job")
    t.add_argument("--min-score", type=float)
    t.add_argument("--offline", action="store_true", help="sin Ollama, con plantillas")
    t.add_argument("--sin-docx", action="store_true")
    t.set_defaults(func=cmd_tailor)

    run = sub.add_parser("run", help="fetch + rank + tailor de una vez")
    run.add_argument("--top", type=int)
    run.add_argument("--min-score", type=float)
    run.add_argument("--offline", action="store_true")
    run.set_defaults(func=cmd_run)

    sd = sub.add_parser("send", help="marca una candidatura como enviada")
    sd.add_argument("job_id")
    sd.set_defaults(func=cmd_send)

    ex = sub.add_parser("export", help="regenera los ficheros")
    ex.add_argument("--job")
    ex.add_argument("--min-score", type=float)
    ex.add_argument("--limit", type=int, default=50)
    ex.set_defaults(func=cmd_export)

    sub.add_parser("stats", help="resumen").set_defaults(func=cmd_stats)

    sv = sub.add_parser("serve", help="panel web")
    sv.add_argument("--host", default="127.0.0.1")
    sv.add_argument("--port", type=int, default=8000)
    sv.set_defaults(func=cmd_serve)

    sub.add_parser("demo", help="carga ofertas de ejemplo").set_defaults(func=cmd_demo)

    args = p.parse_args(argv)
    cfg = config.cargar(args.config)
    return args.func(cfg, args)


if __name__ == "__main__":
    sys.exit(main())
