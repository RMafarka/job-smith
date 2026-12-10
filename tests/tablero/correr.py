#!/usr/bin/env python3
"""Corre las pruebas del tablero en Chromium sin interfaz (Playwright, con window.claude simulado).

  .venv/bin/python tests/tablero/correr.py            # todas, salida resumida
  .venv/bin/python tests/tablero/correr.py --todo     # con todo lo que imprime cada prueba

Córrelas antes de publicar tablero/postulaciones.html. Fallan si la página tiene errores de JavaScript;
lo demás (búsquedas, confirmaciones, escrituras en la base simulada) lo imprimen para revisarlo.
Las capturas quedan en una carpeta temporal, cuya ruta se imprime al final.
No tocan la red: LinkedIn, el conector, Claude y la base del tablero están simulados.
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PAGE = HERE.parent.parent / "tablero" / "postulaciones.html"
SUITES = ["probar_tablero.py", "probar_apify.py", "probar_chat.py", "probar_eliminar.py", "probar_repetidas.py",
          "probar_descartes.py"]

todo = "--todo" in sys.argv
shots = tempfile.mkdtemp(prefix="tablero-capturas-")
failed = []
for suite in SUITES:
    print("===== {}".format(suite))
    proc = subprocess.run([sys.executable, str(HERE / suite), str(PAGE), shots],
                          capture_output=True, text=True, cwd=str(HERE))
    lines = proc.stdout.strip().splitlines()
    for line in (lines if todo else [x for x in lines if x.startswith("ERRORES")]):
        print("  " + line)
    if proc.returncode != 0:
        failed.append(suite)
        if proc.stderr.strip():
            print(proc.stderr.strip()[-2000:])

print("\nCapturas: " + shots)
print("TODO OK" if not failed else "FALLAN: " + ", ".join(failed))
sys.exit(1 if failed else 0)
