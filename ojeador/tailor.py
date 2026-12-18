# -*- coding: utf-8 -*-
"""Generación de la candidatura: carta, viñetas de CV, preguntas y guion de demo.

Entrada: una oferta concreta. Salida: un JSON con todo lo que necesitas para esa
empresa, más el análisis honesto de por qué encajas y por dónde te van a atacar.
"""
from __future__ import annotations

import re

from . import profile
from .llm import LLMError, Ollama, extraer_json

ESQUEMA = """{
  "encaje": {
    "nivel": "alto | medio | bajo",
    "motivos": ["tres razones concretas por las que encaja, con datos del candidato"],
    "riesgos": ["dos o tres cosas que el entrevistador va a objetar, sin adornos"]
  },
  "asunto": "asunto del email de candidatura, máximo 9 palabras",
  "carta": "carta de presentación de 130-170 palabras, en primera persona, sin florituras",
  "vinetas_cv": [
    {"titulo": "3 viñetas adaptadas a ESTA oferta", "texto": "una línea cada una, con datos"}
  ],
  "preguntas": [
    {"pregunta": "pregunta probable en la entrevista", "mide": "qué evalúan",
     "respuesta": "respuesta de 3-5 frases construida con hechos del candidato"}
  ],
  "demo": [{"minuto": "0:00-0:45", "accion": "qué hace y qué dice"}],
  "preguntas_para_ellos": ["4 preguntas para hacer tú al final"],
  "siguiente_paso": "una frase: qué hacer hoy mismo con esta oferta"
}"""

SISTEMA = """Eres un preparador de candidaturas para puestos de preventa técnica (Solutions
Engineer). Trabajas para un candidato concreto y tu único material son sus hechos reales.
Reglas que no puedes romper:
1. No inventes experiencia, títulos, empresas ni cifras. Si un dato no está en el material,
   no lo escribas.
2. Si el candidato no cumple un requisito, dilo en «riesgos» con claridad.
3. Español de España, frases cortas, sin adjetivos publicitarios.
4. Adapta el vocabulario al de la oferta: si la oferta dice «PMS», usa «PMS».
5. Devuelve SOLO el JSON, sin explicaciones antes ni después.
"""


def construir_prompt(oferta: dict) -> str:
    desc = (oferta.get("description") or "")[:4500]
    return f"""OFERTA A LA QUE SE PRESENTA
Empresa: {oferta.get('company')}
Puesto: {oferta.get('title')}
Ubicación: {oferta.get('location') or 'no indicada'}
Remoto: {'sí' if oferta.get('remote') else 'no indicado'}
Salario indicado: {oferta.get('salary_text') or 'no indicado'}

DESCRIPCIÓN DEL PUESTO
\"\"\"
{desc}
\"\"\"

MATERIAL DEL CANDIDATO (lo único que puedes usar)
{profile.PERFIL}

{profile.CASOS}

{profile.HISTORIAS_ENTREVISTA}

ESTILO
{profile.VOZ}

TAREA
Prepara la candidatura para ESTA oferta concreta. Devuelve exactamente este JSON:
{ESQUEMA}
"""


# ─────────────────────── modo offline (sin modelo) ───────────────────────
def _offline(oferta: dict, cfg: dict) -> dict:
    empresa = oferta.get("company") or "la empresa"
    puesto = oferta.get("title") or "el puesto"
    desc = (oferta.get("description") or "").lower()

    ejes = []
    for clave, etiqueta in [
        ("pms", "PMS y operativa hotelera"), ("hospitality", "hostelería"),
        ("api", "APIs e integraciones"), ("integration", "integraciones"),
        ("sql", "SQL"), ("demo", "demos de producto"), ("presales", "preventa"),
        ("pre-sales", "preventa"), ("stripe", "cobros con Stripe"),
        ("python", "Python"), ("saas", "SaaS B2B"), ("crm", "CRM"),
    ]:
        ya = any(etiqueta in e or e in etiqueta for e in ejes)
        if clave in desc and not ya:
            ejes.append(etiqueta)
    ejes = ejes[:3] or ["preventa técnica"]

    return {
        "modo": "offline (plantilla, sin modelo)",
        "encaje": {
            "nivel": "medio",
            "motivos": [
                f"El puesto pide {', '.join(ejes)}: valida el encaje con el perfil local.",
                "No hay datos personales predeterminados en esta plantilla.",
                "Añade ejemplos verificables antes de enviar la candidatura.",
            ],
            "riesgos": [
                "La experiencia para este puesto no se verifica sin un perfil local.",
                "Confirma los requisitos de idioma antes de postular.",
            ],
        },
        "asunto": f"Candidatura — {puesto}",
        "carta": (
            f"Me interesa presentar mi candidatura para {puesto} en {empresa}. Esta plantilla "
            "debe completarse con hechos comprobables que respondan a los requisitos de la oferta. "
            "Antes de enviarla, añade una experiencia relacionada, las herramientas o métodos que "
            "utilizaste y el resultado que puedas demostrar.\n\n"
            "Para explicar tu encaje, describe una situación concreta, el problema que había que "
            "resolver, las acciones que realizaste y el resultado obtenido. Incluye únicamente "
            "información que puedas respaldar y que estés autorizado a compartir. No atribuyas "
            "experiencia, formación, idiomas ni cifras que no figuren en tu perfil local.\n\n"
            "Si hay requisitos que todavía no cumples, indícalo con claridad y explica cómo "
            "abordarías esa brecha. Personaliza el texto para la empresa y el puesto, revisa los "
            "datos de contacto en tu configuración local y elimina estas instrucciones antes de "
            "enviar la candidatura.\n\n"
            "Quedo a disposición para conversar sobre los requisitos del puesto y compartir "
            "ejemplos relevantes."
        ),
        "vinetas_cv": [
            {"titulo": "Experiencia relevante",
             "texto": "[Añade una experiencia verificable relacionada con la oferta.]"},
            {"titulo": "Herramientas y métodos",
             "texto": "[Indica las herramientas y métodos que has utilizado.]"},
            {"titulo": "Resultados",
             "texto": "[Incluye un resultado demostrable, sin revelar datos confidenciales.]"},
        ],
        "preguntas": [
            {"pregunta": "Háblame de ti.",
             "mide": "claridad y encaje",
             "respuesta": "Resume tu experiencia relevante para el puesto y aporta un ejemplo "
                          "concreto que puedas verificar."},
            {"pregunta": "¿Qué experiencia relevante aportarías al puesto?",
             "mide": "autoconocimiento y honestidad",
             "respuesta": "Relaciona un requisito de la oferta con un ejemplo verificable de tu "
                          "perfil. Si no tienes experiencia directa, explica la brecha y cómo "
                          "aprenderías lo necesario."},
            {"pregunta": "¿Cuál es tu expectativa salarial?",
             "mide": "si conoces el mercado",
             "respuesta": "[Indica tu rango y aclara si te refieres al salario base o a la "
                          "retribución total.]"},
            {"pregunta": "¿Cómo funciona una integración entre dos sistemas?",
             "mide": "si puedes hablar con el técnico del cliente",
             "respuesta": "API REST con autenticación, webhooks para los eventos, control de "
                          "rate limits e idempotencia para no duplicar operaciones. Y si el otro "
                          "sistema se cae, reintentos con espera creciente y una cola: nunca un "
                          "bucle infinito."},
        ],
        "demo": [
            {"minuto": "Inicio", "accion": "Explica el problema que resuelve el producto."},
            {"minuto": "Demostración", "accion": "Muestra el flujo principal con datos ficticios."},
            {"minuto": "Detalle", "accion": "Explica las decisiones técnicas relevantes."},
            {"minuto": "Cierre", "accion": "Resume el valor y pregunta qué aspecto ampliar."},
        ],
        "preguntas_para_ellos": [
            "¿Qué resultados esperan de la persona en este puesto?",
            "¿Cómo se organiza el trabajo entre los equipos implicados?",
            "¿Qué retos técnicos o comerciales son prioritarios?",
            "¿Cómo es el proceso de incorporación y aprendizaje?",
        ],
        "siguiente_paso": "Completa los campos de ejemplo con información verificable y revisa "
                          "la candidatura antes de enviarla.",
    }


# ─────────────────────── normalización ───────────────────────
def _lista(valor, defecto=None):
    if isinstance(valor, list) and valor:
        return valor
    return defecto or []


def normalizar(datos: dict, oferta: dict, cfg: dict) -> dict:
    base = _offline(oferta, cfg)
    if not isinstance(datos, dict):
        return base

    encaje = datos.get("encaje") if isinstance(datos.get("encaje"), dict) else {}
    salida = {
        "modo": datos.get("modo", "ollama"),
        "encaje": {
            "nivel": str(encaje.get("nivel", base["encaje"]["nivel"])).lower()[:6],
            "motivos": [str(x) for x in _lista(encaje.get("motivos"),
                                               base["encaje"]["motivos"])][:5],
            "riesgos": [str(x) for x in _lista(encaje.get("riesgos"),
                                               base["encaje"]["riesgos"])][:4],
        },
        "asunto": str(datos.get("asunto") or base["asunto"]).strip()[:120],
        "carta": str(datos.get("carta") or base["carta"]).strip(),
        "vinetas_cv": [],
        "preguntas": [],
        "demo": [],
        "preguntas_para_ellos": [str(x) for x in
                                 _lista(datos.get("preguntas_para_ellos"),
                                        base["preguntas_para_ellos"])][:6],
        "siguiente_paso": str(datos.get("siguiente_paso") or base["siguiente_paso"]),
    }

    for v in _lista(datos.get("vinetas_cv"), base["vinetas_cv"])[:4]:
        if isinstance(v, dict):
            salida["vinetas_cv"].append({"titulo": str(v.get("titulo", ""))[:60],
                                         "texto": str(v.get("texto", ""))[:400]})
        elif isinstance(v, str):
            salida["vinetas_cv"].append({"titulo": "", "texto": v[:400]})

    for p in _lista(datos.get("preguntas"), base["preguntas"])[:10]:
        if isinstance(p, dict):
            salida["preguntas"].append({
                "pregunta": str(p.get("pregunta", ""))[:300],
                "mide": str(p.get("mide", ""))[:160],
                "respuesta": str(p.get("respuesta", ""))[:1200],
            })

    for d in _lista(datos.get("demo"), base["demo"])[:6]:
        if isinstance(d, dict):
            salida["demo"].append({"minuto": str(d.get("minuto", ""))[:20],
                                   "accion": str(d.get("accion", ""))[:600]})

    if not salida["vinetas_cv"]:
        salida["vinetas_cv"] = base["vinetas_cv"]
    if not salida["preguntas"]:
        salida["preguntas"] = base["preguntas"]
    if not salida["demo"]:
        salida["demo"] = base["demo"]
    return salida


# ─────────────────────── entrada principal ───────────────────────
def generar_candidatura(oferta: dict, cfg: dict, offline: bool = False) -> dict:
    """Genera (o plantilla) la candidatura. Nunca lanza por falta de modelo."""
    if offline:
        return normalizar(_offline(oferta, cfg), oferta, cfg)

    conf = cfg.ollama
    motor = Ollama(url=conf.get("url", "http://localhost:11434"),
                   modelo=conf.get("model", "qwen2.5:7b"),
                   timeout=int(conf.get("timeout", 240)),
                   num_predict=int(conf.get("num_predict", 1400)))
    try:
        bruto = motor.generar(construir_prompt(oferta), SISTEMA, json_mode=True)
        datos = extraer_json(bruto)
        salida = normalizar(datos, oferta, cfg)
        salida["modo"] = f"ollama:{motor.modelo}"
        return salida
    except (LLMError, Exception) as e:  # noqa: BLE001
        salida = normalizar(_offline(oferta, cfg), oferta, cfg)
        salida["aviso"] = f"Se usó la plantilla porque el modelo falló: {str(e)[:200]}"
        return salida


def limpiar_nombre(texto: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "-", texto or "oferta").strip("-").lower()[:60]
