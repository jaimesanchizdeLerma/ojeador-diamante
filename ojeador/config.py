# -*- coding: utf-8 -*-
"""Configuración: un único JSON, sin magia."""
import json
import os
from dataclasses import dataclass, field
from typing import Any

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUTA_POR_DEFECTO = os.path.join(RAIZ, "config.json")


@dataclass
class Config:
    datos: dict = field(default_factory=dict)
    ruta: str = RUTA_POR_DEFECTO

    # accesos cómodos -------------------------------------------------
    def __getitem__(self, clave):
        return self.datos[clave]

    def get(self, clave, defecto=None):
        return self.datos.get(clave, defecto)

    @property
    def buscar(self) -> dict:
        return self.datos.get("search", {})

    @property
    def candidato(self) -> dict:
        return self.datos.get("candidate", {})

    @property
    def ollama(self) -> dict:
        return self.datos.get("ollama", {})

    @property
    def limites(self) -> dict:
        return self.datos.get("limits", {})

    def ruta_abs(self, relativa: str) -> str:
        """Resuelve rutas relativas a la raíz del proyecto."""
        if os.path.isabs(relativa):
            return relativa
        return os.path.join(RAIZ, relativa)

    @property
    def db_path(self) -> str:
        return self.ruta_abs(self.datos.get("db_path", "data/ojeador.db"))

    @property
    def out_dir(self) -> str:
        d = self.ruta_abs(self.datos.get("out_dir", "out"))
        os.makedirs(d, exist_ok=True)
        return d


def cargar(ruta: str | None = None) -> Config:
    ruta = ruta or os.environ.get("OJEADOR_CONFIG") or RUTA_POR_DEFECTO
    with open(ruta, "r", encoding="utf-8") as f:
        datos: Any = json.load(f)
    if not isinstance(datos, dict):
        raise ValueError("La configuración debe ser un objeto JSON")
    return Config(datos=datos, ruta=ruta)
