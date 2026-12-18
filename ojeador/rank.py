# -*- coding: utf-8 -*-
"""Puntuación de ofertas: determinista, explicable y gratis.

No usa el modelo de lenguaje a propósito. Filtrar 3.000 ofertas con un LLM cuesta
minutos y dinero; filtrarlas con reglas cuesta milisegundos y siempre da la misma
respuesta. El LLM entra después, solo con las 10 o 20 que de verdad importan.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone


def _casa(texto: str, patrones: list[str]) -> str | None:
    """Busca patrones con límites de palabra: que «uk» no case dentro de «Luke»."""
    for p in patrones:
        if re.search(r"(?<![a-záéíóúñ])" + re.escape(p) + r"(?![a-záéíóúñ])", texto):
            return p
    return None


RE_CODIGO_US = re.compile(r"remote\s*[-–—(]\s*[a-z]{2}\b", re.I)


def _es_eeuu(ubicacion: str, reglas: dict) -> str | None:
    """Detecta si la ubicación es de Estados Unidos.

    Los portales escriben «Remote - TX; Remote - OK» con códigos de dos letras, y
    buscar «tx» como palabra suelta daría falsos positivos. Se busca el patrón.
    """
    if RE_CODIGO_US.search(ubicacion):
        return "estados de EE. UU."
    for estado in reglas.get("geo_ko_estados", []):
        if re.search(r"(?<![a-z])" + re.escape(estado) + r"(?![a-z])", ubicacion):
            return estado
    return None


def _dias_desde(iso: str | None) -> int | None:
    if not iso:
        return None
    try:
        limpio = iso.replace("Z", "+00:00")
        if len(limpio) == 10:
            limpio += "T00:00:00+00:00"
        fecha = datetime.fromisoformat(limpio)
        if fecha.tzinfo is None:
            fecha = fecha.replace(tzinfo=timezone.utc)
        return max(0, (datetime.now(timezone.utc) - fecha).days)
    except Exception:
        return None


def puntuar(oferta: dict, cfg: dict) -> tuple[float, list[str]]:
    """Devuelve (0-100, lista de motivos legibles)."""
    reglas = cfg.get("search", cfg)
    titulo = (oferta.get("title") or "").lower()
    cuerpo = (oferta.get("description") or "").lower()
    ubicacion = (oferta.get("location") or "").lower()
    motivos: list[str] = []
    puntos = 5.0

    if not titulo:
        return 0.0, ["sin título"]

    for malo in reglas.get("exclude_title", []):
        if malo in titulo:
            return 0.0, [f"descartada: el título contiene «{malo}»"]

    # 1. encaje de título (lo que más pesa)
    acierto_titulo = next((k for k in reglas.get("include_title", []) if k in titulo), None)
    if acierto_titulo:
        puntos += 45
        motivos.append(f"título encaja en «{acierto_titulo}» (+45)")
    else:
        en_cuerpo = next((k for k in reglas.get("include_title", []) if k in cuerpo), None)
        if not en_cuerpo:
            return 0.0, ["no es un puesto de preventa, soluciones ni soporte técnico"]
        puntos += 12
        motivos.append(f"aparece «{en_cuerpo}» solo en el texto (+12)")

    # 2. palabras que suman en este perfil
    extras = [k for k in reglas.get("boost_keywords", []) if k in cuerpo or k in titulo]
    suma = min(25, 2 * len(extras))
    if suma:
        puntos += suma
        motivos.append(f"{len(extras)} palabras clave del perfil (+{suma}): "
                       + ", ".join(extras[:6]))

    # 3. ubicación: primero lo que descarta, luego lo que penaliza, luego lo que suma
    remoto = bool(oferta.get("remote")) or "remote" in ubicacion or "remoto" in ubicacion
    ko = _es_eeuu(ubicacion, reglas) or _casa(ubicacion, reglas.get("geo_ko", []))
    medio = None if ko else _casa(ubicacion, reglas.get("geo_medio", []))
    ok = None if (ko or medio) else _casa(ubicacion, reglas.get("geo_ok", []))
    if ko:
        puntos -= 40
        motivos.append(f"fuera de alcance geográfico «{ko}» (-40)")
    elif medio:
        puntos -= 14
        motivos.append(f"mercado exterior «{medio}»: exige residencia o idioma local (-14)")
    elif ok:
        puntos += 18
        motivos.append(f"ubicación válida: {oferta.get('location') or 'remoto'} (+18)")
    elif not ubicacion:
        puntos += 4
        motivos.append("sin ubicación indicada (+4)")
    if remoto:
        puntos += 5
        motivos.append("permite remoto (+5)")

    # 3b. seniority: al puesto se entra por abajo, no por arriba
    for palabra, castigo in (reglas.get("title_penalty") or {}).items():
        if palabra in titulo:
            puntos -= castigo
            motivos.append(f"el título pide «{palabra.strip()}» (-{castigo})")

    # 4. requisitos que este candidato no cumple
    for frase, castigo in (reglas.get("penalty_keywords") or {}).items():
        if frase in cuerpo:
            puntos -= castigo
            motivos.append(f"pide «{frase}» (-{castigo})")

    # 5. frescura
    dias = _dias_desde(oferta.get("posted_at"))
    if dias is not None:
        if dias <= 7:
            puntos += 8
            motivos.append(f"publicada hace {dias} días (+8)")
        elif dias <= 14:
            puntos += 5
            motivos.append(f"publicada hace {dias} días (+5)")
        elif dias <= 30:
            puntos += 2
            motivos.append(f"publicada hace {dias} días (+2)")

    puntos = max(0.0, min(100.0, puntos))
    return round(puntos, 1), motivos


def etiqueta(score: float) -> str:
    if score >= 70:
        return "prioridad alta"
    if score >= 50:
        return "merece la pena"
    if score >= 35:
        return "posible"
    return "descartar"


def rankear(ofertas: list[dict], cfg: dict) -> list[tuple[dict, float, list[str]]]:
    salida = [(o, *puntuar(o, cfg)) for o in ofertas]
    salida.sort(key=lambda t: t[1], reverse=True)
    return salida
