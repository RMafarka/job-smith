#!/bin/sh
# Instala el kit: entorno Python, navegador para los PDF y carpetas privadas.
# Uso: ./instalar.sh   (o PYTHON=/ruta/a/python3.12 ./instalar.sh). Sin Python 3.12, usa uv si está instalado.
set -e
cd "$(dirname "$0")"

# 1. Python 3.12 o superior y entorno virtual (.venv)
if [ ! -x .venv/bin/python ]; then
  if [ -z "$PYTHON" ]; then
    for p in python3.13 python3.12 python3; do
      if command -v "$p" >/dev/null 2>&1 && "$p" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)' 2>/dev/null; then
        PYTHON="$p"; break
      fi
    done
  fi
  if [ -n "$PYTHON" ]; then
    "$PYTHON" -m venv .venv
  elif command -v uv >/dev/null 2>&1; then
    echo "No hay Python 3.12 en el sistema: uv lo descarga solo para este proyecto."
    uv venv --quiet --python 3.12 .venv
  else
    echo "Necesitas Python 3.12 o superior. Lo más simple es instalar uv, que se encarga de Python:"
    echo "  brew install uv        (o: curl -LsSf https://astral.sh/uv/install.sh | sh)"
    echo "y vuelve a correr ./instalar.sh"
    exit 1
  fi
fi
if ! .venv/bin/python -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)'; then
  echo ".venv usa un Python anterior a 3.12. Bórralo (rm -rf .venv) y vuelve a correr ./instalar.sh"
  exit 1
fi
echo "Python: $(.venv/bin/python --version)"

# 2. Dependencias (con pip, o con uv si el entorno lo creó uv)
if .venv/bin/python -m pip --version >/dev/null 2>&1; then
  .venv/bin/python -m pip install --quiet --upgrade pip
  .venv/bin/python -m pip install --quiet -r requirements.txt
else
  uv pip install --quiet --python .venv/bin/python -r requirements.txt
fi

# 3. Navegador para el PDF: usa Google Chrome si está instalado; si no, el Chromium de Playwright
if [ -d "/Applications/Google Chrome.app" ] || command -v google-chrome >/dev/null 2>&1; then
  echo "Google Chrome encontrado: se usará para los PDF."
else
  echo "Google Chrome no está instalado: descargando Chromium para Playwright…"
  .venv/bin/python -m playwright install chromium
fi

# 4. Carpetas privadas (están en .gitignore: nunca se suben)
mkdir -p cv ofertas postulaciones .secrets
chmod 700 cv .secrets
[ -f cv/banco-de-hechos.md ] || cp templates/banco-de-hechos.example.md cv/banco-de-hechos.md
[ -f cv/reglas.md ] || cp templates/reglas.example.md cv/reglas.md

# 5. Pruebas sin red
.venv/bin/python tests/run_all.py

echo ""
echo "Listo. Siguiente paso: abre Claude Code en esta carpeta y pide «crea mi CV base»."
