# -*- coding: utf-8 -*-
"""Pruebas del núcleo. No tocan la red: los conectores se prueban con dobles."""
import json
import os
import sys
import tempfile

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ojeador import config, profile, rank, tailor  # noqa: E402
from ojeador.db import DB  # noqa: E402
from ojeador.llm import LLMError, extraer_json  # noqa: E402
from ojeador.sources import texto_plano  # noqa: E402


@pytest.fixture()
def cfg(tmp_path):
    with open(config.RUTA_POR_DEFECTO, encoding="utf-8") as f:
        datos = json.load(f)
    datos["db_path"] = str(tmp_path / "t.db")
    datos["out_dir"] = str(tmp_path / "out")
    return config.Config(datos=datos)


@pytest.fixture()
def db(cfg):
    return DB(cfg.db_path)


OFERTA_BUENA = {
    "id": "a1", "source": "test", "company": "Acme", "remote": False,
    "title": "Solutions Engineer - Hospitality",
    "location": "Madrid, Spain",
    "posted_at": None, "salary_text": "",
    "description": ("Pre-sales role for our PMS and channel manager product. You will run "
                    "discovery, product demos, proof of concept and API integrations. "
                    "SQL and Python valued."),
}

OFERTA_MALA = {
    "id": "b1", "source": "test", "company": "BigCo", "remote": False,
    "title": "Senior Sales Engineer", "location": "New York, USA",
    "posted_at": None, "salary_text": "",
    "description": "8+ years of pre-sales experience. Security clearance required.",
}

OFERTA_RUIDO = {
    "id": "c1", "source": "test", "company": "Otro", "remote": False,
    "title": "Software Engineer Backend", "location": "Madrid, Spain",
    "posted_at": None, "salary_text": "",
    "description": "Buscamos desarrollador backend con Java.",
}


# ─────────────────────────── rank ───────────────────────────
def test_rank_buena_supera_umbral(cfg):
    score, motivos = rank.puntuar(OFERTA_BUENA, {"search": cfg.buscar})
    assert score >= 60, motivos
    assert any("título encaja" in m for m in motivos)


def test_rank_penaliza_requisitos_imposibles(cfg):
    buena, _ = rank.puntuar(OFERTA_BUENA, {"search": cfg.buscar})
    mala, motivos = rank.puntuar(OFERTA_MALA, {"search": cfg.buscar})
    assert mala < buena
    assert any("8+ years" in m for m in motivos)
    assert any("fuera de alcance" in m for m in motivos)


def test_rank_descarta_puesto_irrelevante(cfg):
    score, motivos = rank.puntuar(OFERTA_RUIDO, {"search": cfg.buscar})
    assert score == 0
    assert "no es un puesto" in motivos[0]


def test_rank_excluye_becarios(cfg):
    o = dict(OFERTA_BUENA, title="Solutions Engineer Intern")
    score, motivos = rank.puntuar(o, {"search": cfg.buscar})
    assert score == 0


def test_rank_determinista(cfg):
    a = rank.puntuar(OFERTA_BUENA, {"search": cfg.buscar})
    b = rank.puntuar(OFERTA_BUENA, {"search": cfg.buscar})
    assert a == b


def test_etiquetas():
    assert rank.etiqueta(85) == "prioridad alta"
    assert rank.etiqueta(55) == "merece la pena"
    assert rank.etiqueta(10) == "descartar"


# ─────────────────────────── db ───────────────────────────
def test_db_inserta_y_deduplica(db):
    o = dict(OFERTA_BUENA)
    assert db.insertar_oferta(o) is True
    assert db.insertar_oferta(o) is False
    assert len(db.ofertas()) == 1


def test_db_puntuacion_y_orden(db):
    db.insertar_oferta(dict(OFERTA_BUENA))
    db.insertar_oferta(dict(OFERTA_MALA))
    db.guardar_puntuacion("a1", 82, ["ok"])
    db.guardar_puntuacion("b1", 20, ["no"])
    filas = db.ofertas()
    assert filas[0]["id"] == "a1"
    assert filas[0]["status"] == "puntuado"


def test_db_candidatura_ida_y_vuelta(db, cfg):
    db.insertar_oferta(dict(OFERTA_BUENA))
    cand = tailor.generar_candidatura(dict(OFERTA_BUENA), cfg, offline=True)
    db.guardar_candidatura("a1", cand, "offline")
    leida = db.candidatura("a1")
    assert leida["payload"]["carta"]
    assert db.oferta("a1")["status"] == "preparado"


def test_db_tope_diario(db):
    db.insertar_oferta(dict(OFERTA_BUENA))
    db.marcar("a1", "enviado")
    db.log("enviada", "x", "a1")
    assert db.enviadas_hoy() == 1


def test_db_estado_invalido(db):
    db.insertar_oferta(dict(OFERTA_BUENA))
    with pytest.raises(ValueError):
        db.marcar("a1", "inventado")


def test_db_estadisticas(db):
    db.insertar_oferta(dict(OFERTA_BUENA))
    e = db.estadisticas()
    assert e["ofertas"] == 1 and e["preparadas"] == 0
    assert e["fuentes"][0]["source"] == "test"


# ─────────────────────────── tailor ───────────────────────────
def test_offline_genera_todo_lo_necesario(cfg):
    cand = tailor.generar_candidatura(dict(OFERTA_BUENA), cfg, offline=True)
    for clave in ("encaje", "asunto", "carta", "vinetas_cv", "preguntas", "demo"):
        assert clave in cand
    assert 120 <= len(cand["carta"].split()) <= 400
    assert len(cand["preguntas"]) >= 4
    assert cand["encaje"]["riesgos"], "debe declarar riesgos"


def test_offline_no_incluye_contacto_de_ejemplo(cfg):
    cand = tailor.generar_candidatura(dict(OFERTA_BUENA), cfg, offline=True)
    assert "example.invalid" not in cand["carta"]
    assert "[Añade una experiencia verificable" in cand["vinetas_cv"][0]["texto"]


def test_perfil_lee_datos_desde_directorio_local(tmp_path, monkeypatch):
    monkeypatch.setattr(profile, "RUTA_DATOS", tmp_path)
    (tmp_path / "perfil.md").write_text("Perfil ficticio", encoding="utf-8")
    assert profile._leer_local("perfil.md", "perfil vacío") == "Perfil ficticio"


def test_offline_no_afirma_experiencia_sin_perfil_local(cfg):
    cand = tailor.generar_candidatura(dict(OFERTA_BUENA), cfg, offline=True)
    texto = (cand["carta"] + " ".join(cand["encaje"]["riesgos"])).lower()
    assert "no se verifica sin un perfil local" in texto


def test_normalizar_rellena_huecos(cfg):
    parcial = {"asunto": "Hola", "encaje": {"nivel": "alto"}}
    salida = tailor.normalizar(parcial, dict(OFERTA_BUENA), cfg)
    assert salida["carta"]
    assert salida["preguntas"]
    assert salida["encaje"]["motivos"]


def test_normalizar_ignora_basura(cfg):
    salida = tailor.normalizar({"carta": 123, "preguntas": "no es lista"},
                               dict(OFERTA_BUENA), cfg)
    assert isinstance(salida["carta"], str)
    assert isinstance(salida["preguntas"], list)


def test_extraer_json_tolera_fences():
    assert extraer_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert extraer_json('bla bla {"a": 2} fin') == {"a": 2}
    with pytest.raises(LLMError):
        extraer_json("sin json")


# ─────────────────────────── sources ───────────────────────────
def test_texto_plano_limpia_html():
    sucio = "<p>Hola <b>mundo</b></p><script>alert(1)</script><br>fin"
    limpio = texto_plano(sucio)
    assert "mundo" in limpio and "alert" not in limpio and "fin" in limpio
    assert "<" not in limpio


def test_texto_plano_desescala_html_escapado():
    """Greenhouse manda &lt;p&gt;Hola&lt;/p&gt;: no puede quedar «<p>» en el texto."""
    escapado = "&lt;h2&gt;Who we are&lt;/h2&gt;&lt;p&gt;Billing &amp; invoicing&lt;/p&gt;"
    limpio = texto_plano(escapado)
    assert "<" not in limpio and ">" not in limpio
    assert "Who we are" in limpio and "Billing & invoicing" in limpio


def test_texto_plano_decodifica_entidades():
    assert texto_plano("Ana &amp; Luis &quot;ok&quot;") == 'Ana & Luis "ok"'


def test_texto_plano_recorta():
    assert len(texto_plano("a" * 50000)) == 12000
