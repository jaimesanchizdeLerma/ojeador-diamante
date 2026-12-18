# -*- coding: utf-8 -*-
"""Ojeador AI — busca ofertas, las puntúa y prepara tu candidatura paso a paso.

Módulos:
    config    carga de configuración
    sources   conectores a bolsas de empleo con API pública
    rank      puntuación determinista y explicable de cada oferta
    llm       cliente de Ollama con modo offline
    tailor    generación de carta, viñetas y preguntas de entrevista
    db        SQLite: ofertas, candidaturas, eventos
    web       panel local (FastAPI)
"""
__version__ = "1.0.0"
