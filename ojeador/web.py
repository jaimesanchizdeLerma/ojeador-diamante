# -*- coding: utf-8 -*-
"""Panel web local: ver ofertas, preparar candidaturas y marcarlas como enviadas.

Todo el HTML y el CSS van embebidos: sin CDN, sin fuentes externas, sin sorpresas.
Funciona igual en localhost que detrás del proxy de un sandbox.
"""
from __future__ import annotations

import html
import json
from urllib.parse import quote

from fastapi import FastAPI, Form
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

from . import export, rank, tailor
from .db import DB

CSS = """
*{box-sizing:border-box}
body{margin:0;font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;
 background:#F4F6FA;color:#1E242B;font-size:15px;line-height:1.5}
header{background:#1F3A5F;color:#fff;padding:18px 26px;display:flex;
 align-items:baseline;gap:16px;flex-wrap:wrap}
header h1{margin:0;font-size:19px;letter-spacing:.3px}
header .tag{font-size:12px;color:#B9C9DC}
nav{margin-left:auto;display:flex;gap:14px;font-size:13px}
nav a{color:#DCE6F2;text-decoration:none;border-bottom:1px solid transparent}
nav a:hover{border-color:#8FA9C6}
main{max-width:1180px;margin:0 auto;padding:22px 20px 60px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;
 margin-bottom:22px}
.kpi{background:#fff;border:1px solid #DDE4EE;border-radius:10px;padding:14px 16px}
.kpi b{display:block;font-size:24px;color:#1F3A5F}
.kpi span{font-size:11.5px;color:#5B6675;text-transform:uppercase;letter-spacing:.6px}
table{width:100%;border-collapse:collapse;background:#fff;border:1px solid #DDE4EE;
 border-radius:10px;overflow:hidden}
th{background:#EAF0F7;color:#1F3A5F;font-size:11.5px;text-transform:uppercase;
 letter-spacing:.5px;text-align:left;padding:9px 12px}
td{padding:10px 12px;border-top:1px solid #EDF1F7;vertical-align:top;font-size:14px}
tr:hover td{background:#FAFCFF}
.pts{font-weight:700;color:#1F3A5F;font-size:16px;white-space:nowrap}
.alta{color:#1F6F4A}.media{color:#8A5A00}.baja{color:#7A2E2E}
.meta{color:#5B6675;font-size:12.5px}
.pill{display:inline-block;font-size:11px;padding:2px 8px;border-radius:20px;
 background:#EAF0F7;color:#1F3A5F;margin-right:6px}
.pill.env{background:#E4F3EA;color:#1F6F4A}
.pill.prep{background:#FFF3D6;color:#8A5A00}
.btn{display:inline-block;background:#1F3A5F;color:#fff;border:0;border-radius:7px;
 padding:8px 14px;font-size:13px;cursor:pointer;text-decoration:none}
.btn:hover{background:#2A4E7E}
.btn.ghost{background:#fff;color:#1F3A5F;border:1px solid #C9D3E0}
.btn.ghost:hover{background:#EAF0F7}
.card{background:#fff;border:1px solid #DDE4EE;border-radius:10px;padding:20px 22px;
 margin-bottom:16px}
.card h2{margin:0 0 4px;font-size:18px;color:#1F3A5F}
.card h3{margin:20px 0 8px;font-size:13px;color:#1F3A5F;text-transform:uppercase;
 letter-spacing:.6px;border-bottom:1px solid #E3E9F2;padding-bottom:5px}
pre{background:#F7F9FC;border-left:3px solid #1F3A5F;padding:12px 14px;border-radius:6px;
 white-space:pre-wrap;font-family:inherit;font-size:14px;margin:0}
.q{background:#F7F9FC;border-left:3px solid #1F3A5F;padding:10px 14px;border-radius:6px;
 margin-bottom:10px}
.q b{color:#1F3A5F}
.ok{background:#E4F3EA;border-left:3px solid #1F6F4A}
.warn{background:#FFF8E6;border-left:3px solid #8A5A00}
footer{color:#8A96A6;font-size:12px;text-align:center;padding:20px}
a{color:#2A4E7E}
"""


def _e(t) -> str:
    return html.escape(str(t or ""))


def _pagina(titulo: str, cuerpo: str, db: DB | None = None) -> HTMLResponse:
    stats = db.estadisticas() if db else {}
    nav = (f'<nav><a href="/">Ofertas</a><a href="/preparadas">Preparadas</a>'
           f'<a href="/stats">Stats</a></nav>')
    return HTMLResponse(f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{_e(titulo)} · Ojeador AI</title><style>{CSS}</style></head><body>
<header><h1>Ojeador AI</h1>
<span class="tag">preventa técnica · Madrid · Ollama local</span>{nav}</header>
<main>{cuerpo}</main>
<footer>Los datos no salen de tu ordenador. Ninguna candidatura se envía sola:
el último clic lo das tú.</footer></body></html>""")


def crear_app(cfg) -> FastAPI:
    app = FastAPI(title="Ojeador AI", docs_url="/api/docs")

    def db() -> DB:
        return DB(cfg.db_path)

    # ── panel ────────────────────────────────────────────────────
    @app.get("/", response_class=HTMLResponse)
    def panel(min_score: float | None = None):
        d = db()
        umbral = min_score if min_score is not None else cfg.buscar.get("min_score", 35)
        filas = d.ofertas(min_score=umbral, limite=120)
        e = d.estadisticas()
        kpis = "".join(
            f'<div class="kpi"><b>{v}</b><span>{k}</span></div>' for k, v in [
                (e["ofertas"], "ofertas"), (e["puntuadas"], "puntuadas"),
                (e["preparadas"], "preparadas"),
                (f"{e['enviadas']}", "enviadas"),
                (f"{e['hoy']}/{cfg.limites.get('max_per_day', 25)}", "hoy"),
            ])
        if not filas:
            cuerpo = (f'<div class="kpis">{kpis}</div><div class="card">'
                      '<h2>No hay ofertas todavía</h2>'
                      '<p>Ejecuta en la terminal:</p>'
                      '<pre>python -m ojeador fetch\npython -m ojeador rank</pre>'
                      '<p class="meta">O carga tres de ejemplo con '
                      '<code>python -m ojeador demo</code>.</p></div>')
            return _pagina("Panel", cuerpo, d)

        filas_html = []
        for f in filas:
            clases = "alta" if f["score"] >= 70 else ("media" if f["score"] >= 50 else "baja")
            pill = ""
            if f["status"] == "preparado":
                pill = '<span class="pill prep">preparada</span>'
            elif f["status"] == "enviado":
                pill = '<span class="pill env">enviada</span>'
            filas_html.append(f"""<tr>
<td class="pts {clases}">{f['score']:.0f}</td>
<td>{pill}<b>{_e(f['title'])}</b><br><span class="meta">{_e(f['company'])}
 · {_e(f['location'] or 'sin ubicación')}{' · remoto' if f['remote'] else ''}</span></td>
<td><a class="btn ghost" href="/oferta/{f['id']}">abrir</a></td></tr>""")
        cuerpo = f"""<div class="kpis">{kpis}</div>
<div class="card" style="padding:0;overflow:hidden">
<table><thead><tr><th style="width:60px">Pts</th><th>Puesto</th><th style="width:90px"></th>
</tr></thead><tbody>{''.join(filas_html)}</tbody></table></div>
<p class="meta">Umbral {umbral}. Cambia con <code>?min_score=60</code>.</p>"""
        return _pagina("Panel", cuerpo, d)

    # ── detalle ──────────────────────────────────────────────────
    @app.get("/oferta/{job_id}", response_class=HTMLResponse)
    def detalle(job_id: str):
        d = db()
        fila = d.oferta(job_id)
        if not fila:
            return _pagina("No encontrada", "<div class='card'><h2>Esa oferta no existe</h2>"
                                           "<p><a href='/'>Volver</a></p></div>", d)
        o = dict(fila)
        motivos = json.loads(o["reasons"] or "[]")
        cand = d.candidatura(job_id)

        bloque_cand = ""
        if cand:
            p = cand["payload"]
            enc = p.get("encaje", {})
            preg = "".join(
                f'<div class="q"><b>«{_e(x.get("pregunta"))}»</b><br>'
                f'<span class="meta">evalúan: {_e(x.get("mide"))}</span><br><br>'
                f'{_e(x.get("respuesta"))}</div>' for x in p.get("preguntas", []))
            demo = "".join(f'<li><b>{_e(x.get("minuto"))}</b> — {_e(x.get("accion"))}</li>'
                           for x in p.get("demo", []))
            vinetas = "".join(f'<li>{_e(v.get("texto"))}</li>' for v in p.get("vinetas_cv", []))
            para_ellos = "".join(f"<li>{_e(q)}</li>" for q in p.get("preguntas_para_ellos", []))
            riesgos = "".join(f"<li>{_e(r)}</li>" for r in enc.get("riesgos", []))
            motivos_enc = "".join(f"<li>{_e(r)}</li>" for r in enc.get("motivos", []))
            aviso = (f'<div class="q warn">{_e(p["aviso"])}</div>' if p.get("aviso") else "")
            bloque_cand = f"""<div class="card">
<h2>Candidatura preparada <span class="pill">nivel: {_e(enc.get('nivel'))}</span></h2>
<p class="meta">Generada con {_e(cand['model'])} · {_e(cand['created_at'][:16])}</p>
{aviso}
<h3>Por qué encajas</h3><ul>{motivos_enc}</ul>
<h3>Lo que te van a objetar</h3><ul>{riesgos}</ul>
<h3>Asunto y carta</h3>
<p><b>Asunto:</b> {_e(p.get('asunto'))}</p>
<pre>{_e(p.get('carta'))}</pre>
<h3>Viñetas para el CV</h3><ul>{vinetas}</ul>
<h3>Preguntas probables</h3>{preg}
<h3>Demo de 5 minutos</h3><ol>{demo}</ol>
<h3>Preguntas que haces tú</h3><ul>{para_ellos}</ul>
<h3>Siguiente paso</h3><pre class="ok">{_e(p.get('siguiente_paso'))}</pre>
<div style="margin-top:18px;display:flex;gap:10px;flex-wrap:wrap">
<a class="btn" href="/exportar/{job_id}">Descargar DOCX + Markdown</a>
<form method="post" action="/estado/{job_id}">
<input type="hidden" name="estado" value="enviado">
<button class="btn ghost" type="submit">Marcar como enviada</button></form>
</div></div>"""
        else:
            bloque_cand = f"""<div class="card">
<h2>Sin candidatura preparada</h2>
<p>Genérala con el modelo local, o con plantillas si aún no tienes Ollama:</p>
<div style="display:flex;gap:10px;flex-wrap:wrap">
<form method="post" action="/preparar/{job_id}">
<input type="hidden" name="offline" value="">
<button class="btn" type="submit">Preparar con Ollama</button></form>
<form method="post" action="/preparar/{job_id}">
<input type="hidden" name="offline" value="1">
<button class="btn ghost" type="submit">Preparar con plantillas (sin modelo)</button></form>
</div></div>"""

        cuerpo = f"""<div class="card">
<h2>{_e(o['title'])}</h2>
<p class="meta">{_e(o['company'])} · {_e(o['location'] or 'sin ubicación')}
 · puntuación {o['score']:.0f} ({_e(rank.etiqueta(o['score']))})
 · {_e(o['status'])}</p>
<p><a class="btn" href="{_e(o['url'])}" target="_blank" rel="noopener">
Abrir la oferta original</a></p>
<h3>Por qué puntúa así</h3><ul>{''.join(f'<li>{_e(m)}</li>' for m in motivos)}</ul>
<h3>Descripción</h3><pre>{_e((o['description'] or '')[:5000])}</pre>
</div>{bloque_cand}"""
        return _pagina(o["title"], cuerpo, d)

    # ── acciones ─────────────────────────────────────────────────
    @app.post("/preparar/{job_id}")
    def preparar(job_id: str, offline: str = Form(default="")):
        d = db()
        fila = d.oferta(job_id)
        if not fila:
            return RedirectResponse("/", status_code=303)
        o = dict(fila)
        cand = tailor.generar_candidatura(o, cfg, offline=bool(offline))
        d.guardar_candidatura(job_id, cand, cand.get("modo", ""))
        export.guardar_markdown(cfg.out_dir, o, cand)
        export.carta_docx(cfg.out_dir, o, cand, cfg.candidato)
        d.log("tailor", cand.get("modo", ""), job_id)
        return RedirectResponse(f"/oferta/{job_id}", status_code=303)

    @app.post("/estado/{job_id}")
    def estado(job_id: str, estado: str = Form(...)):
        d = db()
        if estado == "enviado" and d.enviadas_hoy() >= cfg.limites.get("max_per_day", 25):
            return RedirectResponse(f"/oferta/{job_id}" + quote("?tope=1"), status_code=303)
        d.marcar(job_id, estado)
        if estado == "enviado":
            d.log("enviada", "marcada desde el panel", job_id)
        return RedirectResponse(f"/oferta/{job_id}", status_code=303)

    @app.get("/exportar/{job_id}")
    def exportar(job_id: str):
        d = db()
        fila = d.oferta(job_id)
        cand = d.candidatura(job_id)
        if not fila or not cand:
            return RedirectResponse(f"/oferta/{job_id}", status_code=303)
        o = dict(fila)
        md = export.guardar_markdown(cfg.out_dir, o, cand["payload"])
        dx = export.carta_docx(cfg.out_dir, o, cand["payload"], cfg.candidato)
        return _pagina("Exportado", f"""<div class="card"><h2>Ficheros generados</h2>
<p>Están en tu carpeta <code>{_e(cfg.out_dir)}</code>:</p>
<pre>{_e(md)}\n{_e(dx)}</pre>
<p><a class="btn" href="/oferta/{job_id}">Volver</a></p></div>""", d)

    # ── listados ─────────────────────────────────────────────────
    @app.get("/preparadas", response_class=HTMLResponse)
    def preparadas():
        d = db()
        filas = d.candidaturas()
        if not filas:
            cuerpo = '<div class="card"><h2>Aún no hay candidaturas</h2><p>Abre una oferta y pulsa «preparar».</p></div>'
            return _pagina("Preparadas", cuerpo, d)
        trs = "".join(
            f"<tr><td class='pts'>{f['score']:.0f}</td><td><b>{_e(f['title'])}</b><br>"
            f"<span class='meta'>{_e(f['company'])}</span></td>"
            f"<td><span class='pill'>{_e(f['model'])}</span></td>"
            f"<td><a class='btn ghost' href='/oferta/{f['job_id']}'>abrir</a></td></tr>"
            for f in filas)
        cuerpo = (f'<div class="card" style="padding:0;overflow:hidden"><table><thead><tr>'
                  f'<th>Pts</th><th>Puesto</th><th>Modelo</th><th></th></tr></thead>'
                  f'<tbody>{trs}</tbody></table></div>')
        return _pagina("Preparadas", cuerpo, d)

    @app.get("/stats", response_class=HTMLResponse)
    def stats():
        d = db()
        e = d.estadisticas()
        fuentes = "".join(f"<li>{_e(f['source'])}: {f['n']}</li>" for f in e["fuentes"])
        cuerpo = f"""<div class="card"><h2>Resumen</h2>
<ul><li>Ofertas: {e['ofertas']}</li><li>Puntuadas: {e['puntuadas']}</li>
<li>Candidaturas preparadas: {e['preparadas']}</li>
<li>Enviadas: {e['enviadas']} (hoy {e['hoy']}/{cfg.limites.get('max_per_day', 25)})</li></ul>
<h3>Por fuente</h3><ul>{fuentes or '<li>—</li>'}</ul></div>"""
        return _pagina("Stats", cuerpo, d)

    @app.get("/api/jobs")
    def api_jobs(min_score: float = 0, limite: int = 100):
        d = db()
        return JSONResponse([dict(f) for f in d.ofertas(min_score=min_score, limite=limite)])

    return app


def arrancar(cfg, host: str = "0.0.0.0", port: int = 8000):
    import uvicorn
    uvicorn.run(crear_app(cfg), host=host, port=port, log_level="warning")
