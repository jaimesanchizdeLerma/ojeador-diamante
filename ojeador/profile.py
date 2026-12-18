# -*- coding: utf-8 -*-
"""Material de candidatura opcional, cargado desde el directorio local ignorado."""
from pathlib import Path


RUTA_DATOS = Path(__file__).resolve().parent.parent / "data"


def _leer_local(nombre: str, defecto: str) -> str:
    ruta = RUTA_DATOS / nombre
    if not ruta.is_file():
        return defecto
    return ruta.read_text(encoding="utf-8").strip()


PERFIL = _leer_local(
    "perfil.md",
    "No hay un perfil local configurado. No afirmes datos personales, "
    "experiencia, formación, idiomas ni resultados que no estén documentados.",
)
CASOS = _leer_local(
    "casos.md",
    "No hay casos de estudio locales configurados. No inventes proyectos ni resultados.",
)
HISTORIAS_ENTREVISTA = _leer_local(
    "historias_entrevista.md",
    "No hay ejemplos de entrevista locales configurados. No inventes experiencias.",
)
VOZ = _leer_local(
    "voz.md",
    "Usa un tono claro, conciso y profesional. Distingue los hechos de las propuestas.",
)
