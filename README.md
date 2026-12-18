# Ojeador AI

Buscador y preparador de candidaturas para puestos de preventa técnica, con **Ollama**
en local. Trae ofertas reales de internet, las puntúa, y para las mejores te escribe
la carta, las viñetas del CV, las preguntas de la entrevista y el guion de la demo.

Todo corre en tu ordenador. Tu CV no sale de aquí.

---

## Lo que hace, en orden

```
1. fetch    → descarga ofertas de 24 fuentes con API pública
2. rank     → puntúa cada una de 0 a 100 con reglas explicables (sin gastar modelo)
3. tailor   → para las mejores, genera carta + CV + entrevista + demo con Ollama
4. panel    → revisa, descarga y marca como enviada
```

Estados de una oferta: `nuevo → puntuado → preparado → aprobado → enviado`.

---

## Instalación (10 minutos)

```bash
# 1. dependencias de Python
pip install fastapi uvicorn python-multipart requests python-docx pypdf

# 2. Ollama (una vez)
#    macOS/Linux:
curl -fsSL https://ollama.com/install.sh | sh
#    o descárgalo de https://ollama.com/download

# 3. un modelo que quepa en tu equipo
ollama pull qwen2.5:7b        # ~4,7 GB, va bien con 16 GB de RAM
#   alternativas: llama3.1:8b · mistral:7b · qwen2.5:3b (8 GB de RAM)

# 4. arrancar el servidor de modelos (déjalo en otra terminal)
ollama serve
```


---

## Windows (un doble clic)

Hay tres ficheros `.bat` en la raíz del proyecto. **No hace falta abrir una consola.**

| Fichero | Qué hace |
|---|---|
| **`instalar.bat`** | Comprueba Python, crea el entorno, instala dependencias, detecta Ollama y hace la primera búsqueda de ofertas |
| **`panel.bat`** | Abre el panel en el navegador (`http://localhost:8000`) |
| **`ojeador.bat`** | Ejecuta cualquier comando: `ojeador.bat tailor --top 5 --offline` |

Doble clic en `instalar.bat` y espera. Si te sale un aviso azul de Windows
(«Windows protegió tu PC»), pulsa **Más información → Ejecutar de todas formas**:
es un script de texto que puedes abrir con el Bloc de notas y leer entero.

**Requisitos en Windows:**
1. Python 3.10 o superior desde [python.org](https://python.org), marcando
   **«Add python.exe to PATH»** en la primera pantalla del instalador.
2. Ollama desde [ollama.com/download](https://ollama.com/download) (opcional pero
   recomendable). Después, una vez: `ollama pull qwen2.5:7b`.

`instalar.bat` te avisa si falta cualquiera de los dos y te dice qué hacer.

**Si el panel no responde**, comprueba que `panel.bat` se queda con la ventana
abierta. Si la cierras, se para el servidor.

---

## Uso (macOS y Linux)

```bash
# el proceso completo de una tacada
python -m ojeador run --top 5

# o paso a paso, que es como conviene la primera vez
python -m ojeador fetch                  # trae ~4.000 ofertas en 20 s
python -m ojeador rank                   # puntúa y ordena
python -m ojeador list --min-score 60    # mira las buenas
python -m ojeador tailor --top 5         # prepara las 5 mejores
python -m ojeador show <id>              # lee una candidatura entera
python -m ojeador send <id>              # márcala como enviada

# sin Ollama (plantillas): sirve para probar el flujo
python -m ojeador tailor --top 3 --offline

# panel web
python -m ojeador serve            # http://localhost:8000
```

Los ficheros salen en `out/`: un `.md` por oferta con todo, y un `.docx` de la carta
listo para adjuntar.

---

## Las fuentes (y por qué no hay LinkedIn)

| Fuente | Qué es | Estado |
|---|---|---|
| Greenhouse | API pública de las bolsas de miles de empresas | activa, 15 empresas |
| Ashby | ídem, startups y scaleups | activa, 7 empresas |
| Lever | ídem | implementada, desactivada por defecto |
| Arbeitnow | bolsa general europea con API abierta | activa, 900 ofertas/pasada |
| URL suelta | pegas un enlace público y lo trae | función `desde_url()` |

**Lo que este programa no hace, a propósito:** no entra en LinkedIn con tu cuenta, no
hace scraping autenticado y **no envía nada solo**.

Los dos motivos son prácticos, no morales:

1. LinkedIn prohíbe el scraping autenticado y detecta patrones automatizados. Te
   bloquean la cuenta en cuestión de días y te quedas sin el canal que más te
   interesa. No hay versión del programa que gane esa carrera.
2. Las candidaturas masivas sin filtro van a una bandeja que nadie lee, y te queman
   el nombre en las ATS para cuando apliques en serio. El tope del sistema está en
   **25 al día** justamente por eso.

Lo que sí hace es lo caro: encontrar, filtrar y redactar. El clic final lo das tú,
y ese clic es el que te distingue.

---

## Cómo puntúa (y por qué no usa IA para eso)

Filtrar 4.000 ofertas con un modelo de lenguaje tarda minutos y da una respuesta
distinta cada vez. Con reglas tarda 6 segundos y siempre da la misma. El modelo entra
después, solo con las 10 o 20 que importan.

| Señal | Puntos |
|---|---|
| El título encaja con un puesto objetivo | +45 |
| Solo aparece la palabra en el texto | +12 |
| Palabras del perfil (hotel, PMS, API, SQL, demo…) | +2 cada una, máx. +25 |
| Ubicación válida (Madrid, España, EMEA, remoto, Dublín) | +18 |
| Permite remoto | +5 |
| **Ubicación en EE. UU. o fuera de alcance** | **−40** |
| Mercado exterior con idioma local (UK, DACH, Francia…) | −14 |
| Pide «5+ years» / «8+ years» / alemán nativo | −12 a −25 |
| El título pide senior, staff, principal | −4 a −16 |
| Publicada hace menos de 7 días | +8 |

Si el título no es de preventa, soluciones, implementación o soporte técnico, la
oferta se queda en **0** y no vuelve a aparecer. Con los datos de hoy: de 4.420
ofertas descargadas, 157 pasan el umbral y 36 son prioridad alta.

Puedes ver exactamente por qué una oferta tiene los puntos que tiene:
`python -m ojeador show <id>`.

---

## Qué genera por cada oferta

`out/empresa__puesto.md` contiene:

- **Encaje** — nivel, por qué encajas y, sobre todo, **qué te van a objetar**.
- **Carta** — 130-170 palabras, en tu voz, sin adjetivos publicitarios.
- **Viñetas de CV** — las tres que hay que poner para *esa* oferta.
- **Preguntas probables** — con la respuesta construida con tus hechos reales.
- **Demo de 5 minutos** — minuto a minuto.
- **Preguntas que haces tú** — las que te posicionan.
- **Siguiente paso** — una frase.

Y `Carta__empresa__puesto.docx`, la carta en Word lista para adjuntar.

---

## Lo que el modelo no puede hacer

Está escrito en el código (`ojeador/profile.py`) y no se puede saltar:

1. **No inventa.** Todo lo que escribe tiene que salir del perfil y los tres casos.
   Si un dato no está ahí, no aparece en la carta.
2. **Declara los huecos.** El campo `riesgos` es obligatorio: sin título de SE, sin
   grado de ingeniería, inglés B2. Mentir en esto se detecta en la segunda ronda.
3. **No envía.** Ni siquiera rellena formularios. Genera el material.

Si el modelo falla o no está instalado, la herramienta no se rompe: usa plantillas
peores pero honestas y lo marca con un aviso en el documento. Así puedes probar todo
el flujo antes de descargar 5 GB de modelo.

---

## Configuración (`config.json`)

| Clave | Para qué |
|---|---|
| `candidate` | datos locales de ejemplo, banda salarial y puestos objetivo |
| `search.include_title` | los títulos que sí quieres ver |
| `search.geo_ok / geo_medio / geo_ko` | categorías geográficas configurables |
| `search.penalty_keywords` | requisitos que no cumples y cuánto restan |
| `sources.*.companies` | a qué empresas apuntar (handles de Greenhouse/Ashby) |
| `ollama.model` | el modelo a usar |
| `limits.max_per_day` | tope de candidaturas marcadas como enviadas |

**Para añadir una empresa:** busca su bolsa de empleo. Si la URL es
`boards.greenhouse.io/empresa`, añade `"empresa"` a `sources.greenhouse.companies`.
Si es `jobs.ashbyhq.com/empresa`, a `sources.ashby.companies`.

---

## Pruebas

```bash
python -m pytest tests/test_ojeador.py -q      # 20 pruebas, sin red
```

Cubren la puntuación (incluido el filtro de EE. UU. y los becarios), la base de
datos, el generador offline, el validador de JSON del modelo y la limpieza de HTML.

---

## Rutina diaria (10 minutos)

```bash
python -m ojeador run --top 5
```

1. Mira las 5 candidaturas preparadas en el panel.
2. Descarta las que no te encajen: **descartar es parte del trabajo**.
3. Lee la carta, cámbiale una frase para que suene a ti, envía.
4. Marca como enviada. A los 5 días, un solo seguimiento.

Quince candidaturas buenas por semana. Ni tres, ni doscientas.


## Ojeador AI y privacidad

El panel Ojeador AI escucha en `127.0.0.1` por defecto para no exponer datos del candidato a la red local. No cambies el host a `0.0.0.0` sin añadir autenticación, HTTPS y controles de acceso. Revisa cada candidatura generada antes de enviarla.


## Perfil local

El repositorio no incluye datos de ningún candidato. Para personalizar las candidaturas, guarda el material en `data/perfil.md`, `data/casos.md`, `data/historias_entrevista.md` y `data/voz.md`. El directorio `data/` está excluido de Git; comprueba siempre el estado del repositorio antes de compartir cambios.
