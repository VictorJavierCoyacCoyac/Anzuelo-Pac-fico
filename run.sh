#!/usr/bin/env bash
# Anzuelo Pacífico — arranque con un solo comando:   bash run.sh
# 1) verifica Python >= 3.8  2) crea .venv e instala dependencias  3) crea .env con SECRET_KEY
# 4) crea la base de datos si no existe  5) arranca en 0.0.0.0:5000
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"

if ! command -v "$PY" >/dev/null 2>&1; then
  echo "✗ No se encontró python3. Instálalo (versión 3.8 o superior) y vuelve a intentar."
  exit 1
fi
if ! "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)'; then
  echo "✗ Se necesita Python 3.8 o superior. Tienes: $("$PY" --version 2>&1)"
  echo "  Puedes indicar otro intérprete así:  PYTHON=python3.9 bash run.sh"
  exit 1
fi
echo "✓ $("$PY" --version 2>&1)"

if [ ! -x .venv/bin/python ]; then
  echo "• Creando entorno virtual en .venv …"
  if ! "$PY" -m venv .venv; then
    echo "✗ No se pudo crear el entorno virtual."
    echo "  En Debian/Ubuntu instala el paquete:  sudo apt install python3-venv"
    rm -rf .venv
    exit 1
  fi
fi

if ! .venv/bin/python -c 'import flask, flask_wtf' >/dev/null 2>&1; then
  echo "• Instalando dependencias (Flask y Flask-WTF) …"
  if [ -d vendor ]; then
    # instalación sin internet: paquetes descargados antes con
    #   pip download -d vendor -r requirements.txt
    .venv/bin/python -m pip install --no-index --find-links vendor -r requirements.txt
  elif ! .venv/bin/python -m pip install -r requirements.txt; then
    echo "✗ No se pudieron instalar las dependencias. ¿Hay internet?"
    echo "  Alternativa sin internet: en otra computadora ejecuta"
    echo "    pip download -d vendor -r requirements.txt"
    echo "  copia la carpeta vendor/ aquí y vuelve a correr  bash run.sh"
    exit 1
  fi
fi
echo "✓ Dependencias listas"

if [ ! -f .env ]; then
  KEY="$(.venv/bin/python -c 'import secrets; print(secrets.token_hex(32))')"
  umask 077
  printf 'SECRET_KEY=%s\n' "$KEY" > .env
  echo "✓ Se creó .env con una SECRET_KEY aleatoria"
fi

if [ ! -f anzuelo.db ]; then
  echo "• Creando la base de datos con datos de demostración …"
  .venv/bin/python seed.py      # ejecuta schema.sql y carga los datos
fi

exec .venv/bin/python app.py
