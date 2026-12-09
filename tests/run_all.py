#!/usr/bin/env python3
"""Ejecuta todas las pruebas del proyecto (sin red: LinkedIn y el reloj se simulan).

  .venv/bin/python tests/run_all.py

Córrelas después de cualquier cambio en scripts/linkedin_jobs.py o scripts/cv_pdf.py.
test_bullets.py genera dos PDF de prueba con Chrome (Playwright); sin Playwright, esa parte se omite.
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUITES = ["test_resiliencia.py", "test_filtros.py", "test_reanudacion.py", "test_conector.py", "test_bullets.py"]

failed = []
for suite in SUITES:
    print("===== {}".format(suite))
    proc = subprocess.run([sys.executable, "-I", str(HERE / suite)], capture_output=True, text=True)
    out = proc.stdout.strip()
    lines = out.splitlines()
    for line in lines:
        if line.startswith("FAIL"):
            print("  " + line)
    print("  " + (lines[-1] if lines else "(sin salida)"))
    if proc.returncode != 0:
        failed.append(suite)
        if proc.stderr.strip():
            print(proc.stderr.strip())

print("\n" + ("TODO OK" if not failed else "FALLAN: " + ", ".join(failed)))
sys.exit(1 if failed else 0)
