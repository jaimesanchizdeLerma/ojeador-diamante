# -*- coding: utf-8 -*-
"""Conectores a bolsas de empleo con API pública.

Regla del proyecto: solo APIs públicas y documentadas, y páginas que el usuario
puede ver sin iniciar sesión. Nada de scraping de LinkedIn autenticado: además de
romper sus condiciones, te bloquean la cuenta en dos días y te quedas sin la vía
que más te interesa.
"""
from __future__ import annotations

import hashlib
import html
import re
from datetime import datetime, timezone
from typing import Iterable

import requests

UA = {"User-Agent": "OjeadorAI/1.0 (buscador de empleo personal; uso individual)"}
TIMEOUT = 20

ETIQUETAS = re.compile(r"<(script|style)[^>]*>.*?</\1>", re.I | re.S)
SALTOS = re.compile(r"<(br|/p|/li|/div|/h[1-6])[^>]*>", re.I)
RESTO = re.compile(r"<[^>]+>")


def texto_plano(sucio: str, limite: int = 12000) -> str:
    """HTML -> texto legible. Sin dependencias."""
    if not sucio:
        return ""
    # Greenhouse devuelve el HTML escapado (&lt;p&gt;): hay que desescapar ANTES
    # de quitar etiquetas, o quedan etiquetas visibles en el texto.
    s = html.unescape(sucio)
    s = ETIQUETAS.sub(" ", s)
    s = SALTOS.sub("\n", s)
    s = RESTO.sub(" ", s)
    s = html.unescape(s)
    s = re.sub(r"[ \t\xa0]+", " ", s)
    s = re.sub(r"\n\s*\n\s*\n+", "\n\n", s)
    s = s.strip()
    # Recortar SIEMPRE al final: si se recorta antes de quitar etiquetas, el corte
    # parte una etiqueta por la mitad y queda un «<a href="...» visible.
    return s[:limite]


def _id(fuente: str, externo: str) -> str:
    return hashlib.sha1(f"{fuente}:{externo}".encode("utf-8")).hexdigest()[:16]


def _bonito(handle: str) -> str:
    """«gocardless» -> «Gocardless»; «big-corp» -> «Big Corp»."""
    return (handle or "").replace("-", " ").replace("_", " ").title()


def _oferta(fuente, externo, empresa, puesto, ubicacion, url, descripcion,
            publicado=None, remoto=False, salario="") -> dict:
    return {
        "id": _id(fuente, externo),
        "source": fuente,
        "external_id": str(externo),
        "company": _bonito(empresa),
        "title": (puesto or "").strip(),
        "location": (ubicacion or "").strip(),
        "url": url or "",
        "description": texto_plano(descripcion),
        "posted_at": publicado,
        "remote": bool(remoto),
        "salary_text": salario or "",
    }


# ─────────────────────────── Greenhouse ───────────────────────────
def greenhouse(empresa: str) -> list[dict]:
    url = f"https://boards-api.greenhouse.io/v1/boards/{empresa}/jobs?content=true"
    r = requests.get(url, headers=UA, timeout=TIMEOUT)
    r.raise_for_status()
    datos = r.json()
    salida = []
    for j in datos.get("jobs", []):
        loc = (j.get("location") or {}).get("name", "")
        salida.append(_oferta(
            "greenhouse", j.get("id"), empresa, j.get("title"), loc,
            j.get("absolute_url"), j.get("content", ""),
            j.get("updated_at"), "remote" in loc.lower(),
        ))
    return salida


# ─────────────────────────── Ashby ───────────────────────────
def ashby(empresa: str) -> list[dict]:
    url = f"https://api.ashbyhq.com/posting-api/job-board/{empresa}"
    r = requests.get(url, headers=UA, timeout=TIMEOUT)
    r.raise_for_status()
    datos = r.json()
    salida = []
    for j in datos.get("jobs", []):
        loc = j.get("location", "") or ""
        remoto = bool(j.get("isRemote")) or "remote" in loc.lower()
        salida.append(_oferta(
            "ashby", j.get("id") or j.get("jobUrl"), empresa, j.get("title"), loc,
            j.get("jobUrl") or j.get("applyUrl"),
            j.get("descriptionHtml") or j.get("descriptionPlain") or "",
            j.get("publishedAt"), remoto,
            j.get("compensationTierSummary") or "",
        ))
    return salida


# ─────────────────────────── Lever ───────────────────────────
def lever(empresa: str) -> list[dict]:
    url = f"https://api.lever.co/v0/postings/{empresa}?mode=json"
    r = requests.get(url, headers=UA, timeout=TIMEOUT)
    r.raise_for_status()
    datos = r.json()
    if not isinstance(datos, list):
        return []
    salida = []
    for j in datos:
        cats = j.get("categories") or {}
        loc = cats.get("location", "") or ""
        salida.append(_oferta(
            "lever", j.get("id"), empresa, j.get("text"), loc,
            j.get("hostedUrl"), j.get("descriptionPlain") or j.get("description", ""),
            None, "remote" in loc.lower(),
        ))
    return salida


# ─────────────────────────── Arbeitnow (EU, remoto) ───────────────────────────
def arbeitnow(max_pages: int = 3) -> list[dict]:
    salida = []
    for pagina in range(1, max_pages + 1):
        try:
            r = requests.get(f"https://www.arbeitnow.com/api/job-board-api?page={pagina}",
                             headers=UA, timeout=TIMEOUT)
            r.raise_for_status()
            datos = r.json().get("data", [])
        except Exception:
            break
        if not datos:
            break
        for j in datos:
            creado = j.get("created_at")
            iso = (datetime.fromtimestamp(creado, tz=timezone.utc).isoformat()
                   if isinstance(creado, (int, float)) else None)
            salida.append(_oferta(
                "arbeitnow", j.get("slug"), j.get("company_name"), j.get("title"),
                j.get("location"), j.get("url"), j.get("description"),
                iso, bool(j.get("remote")),
            ))
    return salida


# ─────────────────────────── URL suelta (manual) ───────────────────────────
def desde_url(url: str, empresa: str = "manual", puesto: str = "") -> dict:
    """Trae una oferta pegando su enlace público."""
    r = requests.get(url, headers=UA, timeout=TIMEOUT)
    r.raise_for_status()
    return _oferta("manual", hashlib.sha1(url.encode()).hexdigest()[:12],
                   empresa if empresa != "manual" else (puesto or url),
                   puesto or url.rstrip("/").split("/")[-1].replace("-", " "),
                   "", url, r.text)


# ─────────────────────────── orquestador ───────────────────────────
CONECTORES = {
    "greenhouse": greenhouse,
    "ashby": ashby,
    "lever": lever,
}


def recolectar(cfg, progreso=None) -> tuple[list[dict], list[dict]]:
    """Ejecuta todas las fuentes activas. Devuelve (ofertas, incidencias)."""
    ofertas: list[dict] = []
    incidencias: list[dict] = []
    fuentes = cfg.get("sources", {}) or {}

    for nombre, fn in CONECTORES.items():
        conf = fuentes.get(nombre) or {}
        if not conf.get("enabled"):
            continue
        for empresa in conf.get("companies", []):
            if progreso:
                progreso(f"{nombre}: {empresa}")
            try:
                lote = fn(empresa)
                ofertas.extend(lote)
                if progreso:
                    progreso(f"   -> {len(lote)} ofertas")
            except Exception as e:  # una fuente caída no puede tumbar el proceso
                incidencias.append({"fuente": f"{nombre}/{empresa}", "error": str(e)[:180]})

    conf_an = fuentes.get("arbeitnow") or {}
    if conf_an.get("enabled"):
        if progreso:
            progreso("arbeitnow: bolsa general UE")
        try:
            lote = arbeitnow(int(conf_an.get("max_pages", 3)))
            ofertas.extend(lote)
            if progreso:
                progreso(f"   -> {len(lote)} ofertas")
        except Exception as e:
            incidencias.append({"fuente": "arbeitnow", "error": str(e)[:180]})

    # deduplicar por id conservando el primero
    vistos, unicas = set(), []
    for o in ofertas:
        if o["id"] in vistos:
            continue
        vistos.add(o["id"])
        unicas.append(o)
    return unicas, incidencias


def guardar_ofertas(db, ofertas: Iterable[dict]) -> int:
    n = 0
    for o in ofertas:
        if db.insertar_oferta(o):
            n += 1
    return n
