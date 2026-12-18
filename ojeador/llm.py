# -*- coding: utf-8 -*-
"""Cliente de Ollama. Local, gratis y sin mandar tu CV a ninguna nube.

Si Ollama no está levantado, el sistema NO se cae: usa el generador de plantillas
(mode='offline'), que produce un resultado peor pero real y revisable. Así puedes
probar todo el flujo antes de descargar un modelo de 4 GB.
"""
from __future__ import annotations

import json
import re

import requests


class LLMError(RuntimeError):
    pass


class Ollama:
    def __init__(self, url: str = "http://localhost:11434", modelo: str = "qwen2.5:7b",
                 timeout: int = 240, num_predict: int = 1400):
        self.url = url.rstrip("/")
        self.modelo = modelo
        self.timeout = timeout
        self.num_predict = num_predict

    # ── estado ────────────────────────────────────────────────────
    def disponible(self) -> bool:
        try:
            r = requests.get(f"{self.url}/api/tags", timeout=3)
            return r.status_code == 200
        except Exception:
            return False

    def modelos(self) -> list[str]:
        try:
            r = requests.get(f"{self.url}/api/tags", timeout=5)
            r.raise_for_status()
            return [m.get("name", "") for m in r.json().get("models", [])]
        except Exception:
            return []

    # ── generación ────────────────────────────────────────────────
    def generar(self, prompt: str, sistema: str = "", json_mode: bool = False) -> str:
        if not self.disponible():
            raise LLMError(
                "Ollama no responde en %s. Arráncalo con `ollama serve` o usa --offline."
                % self.url)
        cuerpo = {
            "model": self.modelo,
            "prompt": prompt,
            "system": sistema,
            "stream": False,
            "options": {"temperature": 0.4, "num_predict": self.num_predict},
        }
        if json_mode:
            cuerpo["format"] = "json"
        r = requests.post(f"{self.url}/api/generate", json=cuerpo, timeout=self.timeout)
        if r.status_code >= 400:
            raise LLMError(f"Ollama devolvió {r.status_code}: {r.text[:300]}")
        return (r.json().get("response") or "").strip()


def extraer_json(texto: str) -> dict:
    """Los modelos a veces envuelven el JSON en ```json ... ```. Se tolera."""
    if not texto:
        raise LLMError("respuesta vacía")
    limpio = texto.strip()
    limpio = re.sub(r"^```(?:json)?", "", limpio).strip()
    limpio = re.sub(r"```$", "", limpio).strip()
    try:
        return json.loads(limpio)
    except json.JSONDecodeError:
        pass
    # segundo intento: recortar desde la primera { hasta la última }
    ini, fin = limpio.find("{"), limpio.rfind("}")
    if ini != -1 and fin > ini:
        try:
            return json.loads(limpio[ini:fin + 1])
        except json.JSONDecodeError as e:
            raise LLMError(f"JSON inválido: {e}") from e
    raise LLMError("no se encontró JSON en la respuesta")
