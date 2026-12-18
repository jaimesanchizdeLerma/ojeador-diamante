#!/usr/bin/env bash
# Ojeador AI — instalación en un comando
set -e
echo "== 1/3  Entorno virtual =="
python3 -m venv .venv
. .venv/bin/activate
pip install -q --upgrade pip
pip install -q -r requirements.txt
echo "   ok"

echo "== 2/3  Ollama =="
if command -v ollama >/dev/null 2>&1; then
  echo "   Ollama ya instalado"
  echo "   Para el modelo:  ollama pull qwen2.5:7b"
  echo "   Para arrancarlo: ollama serve   (en otra terminal)"
else
  echo "   Ollama NO está instalado."
  echo "   Instálalo desde https://ollama.com/download y luego:"
  echo "     ollama pull qwen2.5:7b"
  echo "   Mientras tanto el programa funciona con:  --offline"
fi

echo "== 3/3  Primera pasada =="
python -m ojeador fetch
python -m ojeador rank
python -m ojeador list --min-score 60

echo ""
echo "Listo. Ahora:"
echo "  python -m ojeador tailor --top 5 --offline    # sin modelo"
echo "  python -m ojeador tailor --top 5              # con Ollama"
echo "  python -m ojeador serve                       # panel en localhost:8000"
