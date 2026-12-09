#!/bin/sh
# Despliega el conector "Postulaciones" en Vercel (producción).
# 1) Copia el parser de scripts/linkedin_jobs.py (única fuente) a api/_linkedin_jobs.py.
# 2) Corre las pruebas sin red. 3) Despliega con la CLI de Vercel.
set -e
cd "$(dirname "$0")"
cp ../scripts/linkedin_jobs.py api/_linkedin_jobs.py
../.venv/bin/python ../tests/run_all.py
vercel deploy --prod --yes
