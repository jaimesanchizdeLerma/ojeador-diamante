# -*- coding: utf-8 -*-
"""Salida a ficheros: Markdown para leer, DOCX para enviar."""
from __future__ import annotations

import os
from datetime import datetime

from docx import Document
from docx.shared import Pt, Cm, RGBColor

from .tailor import limpiar_nombre

AZUL = RGBColor(0x1F, 0x3A, 0x5F)


def a_markdown(oferta: dict, cand: dict) -> str:
    e = cand.get("encaje", {})
    lineas = [
        f"# {oferta.get('company', '')} — {oferta.get('title', '')}",
        "",
        f"**Ubicación:** {oferta.get('location') or 'no indicada'} · "
        f"**Remoto:** {'sí' if oferta.get('remote') else 'no indicado'} · "
        f"**Puntuación:** {oferta.get('score', '—')}",
        f"**Enlace:** {oferta.get('url', '')}",
        f"**Generado:** {datetime.now().strftime('%d/%m/%Y %H:%M')} · {cand.get('modo', '')}",
        "",
        f"## Encaje: {e.get('nivel', '—')}",
        "",
    ]
    lineas += [f"- {m}" for m in e.get("motivos", [])]
    lineas.append("")
    lineas.append("### Lo que te van a objetar")
    lineas += [f"- {r}" for r in e.get("riesgos", [])]
    lineas += ["", "---", "", "## Carta de presentación", "",
               f"**Asunto:** {cand.get('asunto', '')}", "", cand.get("carta", ""), "",
               "---", "", "## Viñetas para el CV", ""]
    for v in cand.get("vinetas_cv", []):
        pref = f"**{v['titulo']}:** " if v.get("titulo") else ""
        lineas.append(f"- {pref}{v['texto']}")
    lineas += ["", "---", "", "## Preguntas probables y respuesta", ""]
    for p in cand.get("preguntas", []):
        lineas.append(f"### «{p.get('pregunta', '')}»")
        if p.get("mide"):
            lineas.append(f"*Evalúan: {p['mide']}*")
        lineas += ["", p.get("respuesta", ""), ""]
    lineas += ["---", "", "## Demo de 5 minutos", ""]
    for d in cand.get("demo", []):
        lineas.append(f"- **{d.get('minuto', '')}** — {d.get('accion', '')}")
    lineas += ["", "---", "", "## Preguntas que haces tú", ""]
    lineas += [f"- {q}" for q in cand.get("preguntas_para_ellos", [])]
    lineas += ["", "---", "", f"**Siguiente paso:** {cand.get('siguiente_paso', '')}", ""]
    if cand.get("aviso"):
        lineas += ["", f"> {cand['aviso']}"]
    return "\n".join(lineas)


def guardar_markdown(out_dir: str, oferta: dict, cand: dict) -> str:
    nombre = f"{limpiar_nombre(oferta.get('company', ''))}__{limpiar_nombre(oferta.get('title', ''))}.md"
    ruta = os.path.join(out_dir, nombre)
    with open(ruta, "w", encoding="utf-8") as f:
        f.write(a_markdown(oferta, cand))
    return ruta


def carta_docx(out_dir: str, oferta: dict, cand: dict, candidato: dict) -> str:
    doc = Document()
    s = doc.sections[0]
    s.top_margin = Cm(2.2); s.bottom_margin = Cm(2.2)
    s.left_margin = Cm(2.4); s.right_margin = Cm(2.4)
    st = doc.styles["Normal"]
    st.font.name = "Calibri"; st.font.size = Pt(10.5)
    st.paragraph_format.space_after = Pt(8)
    st.paragraph_format.line_spacing = 1.15

    p = doc.add_paragraph()
    r = p.add_run(candidato.get("name", ""))
    r.bold = True; r.font.size = Pt(15); r.font.color.rgb = AZUL
    p.paragraph_format.space_after = Pt(0)

    p = doc.add_paragraph()
    r = p.add_run(f"{candidato.get('email', '')} · {candidato.get('phone', '')} · "
                  f"{candidato.get('location', '')}")
    r.font.size = Pt(8.5)

    doc.add_paragraph(f"{datetime.now().strftime('%d/%m/%Y')}")
    p = doc.add_paragraph()
    r = p.add_run(f"Ref.: {oferta.get('title', '')} — {oferta.get('company', '')}")
    r.bold = True
    doc.add_paragraph(
        f"Estimado equipo de selección de {oferta.get('company', '')}:")
    for bloque in (cand.get("carta") or "").split("\n\n"):
        doc.add_paragraph(bloque.strip())
    doc.add_paragraph("Atentamente,")
    doc.add_paragraph(candidato.get("name", ""))

    nombre = f"Carta__{limpiar_nombre(oferta.get('company', ''))}__{limpiar_nombre(oferta.get('title', ''))}.docx"
    ruta = os.path.join(out_dir, nombre)
    doc.save(ruta)
    return ruta
