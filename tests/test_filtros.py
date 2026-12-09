"""Pruebas sin red de --days y de la exclusión de empresas en linkedin_jobs.py."""
import datetime as dt
import importlib.util
import io
import json
import os
import shutil
import sys
import tempfile
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path

SCRIPT = str(Path(__file__).resolve().parents[1] / "scripts" / "linkedin_jobs.py")
FIXTURES = Path(__file__).resolve().parent / "fixtures"
tmp = Path(tempfile.mkdtemp(prefix="linkedin_jobs_test_"))
os.environ["LINKEDIN_JOBS_STATE"] = str(tmp / "estado")
OUT = tmp / "ofertas"

spec = importlib.util.spec_from_file_location("lj", SCRIPT)
lj = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lj)
lj.EXCLUDE_FILE = tmp / "excluir-empresas.txt"

clock = {"t": 1796200000.0}
lj._now = lambda: clock["t"]
lj._sleep = lambda s: clock.__setitem__("t", clock["t"] + s)
today = dt.date.fromtimestamp(clock["t"])
ago = lambda d: (today - dt.timedelta(days=d)).isoformat()

calls, pages = [], {}

def card(jid, company, posted):
    return ('<li><div data-entity-urn="urn:li:jobPosting:{0}"><h3 class="base-search-card__title">Job {0}</h3>'
            '<h4 class="base-search-card__subtitle"><a>{1}</a></h4><span class="job-search-card__location">MX</span>'
            '<time datetime="{2}"></time></div></li>').format(jid, company, posted)

def fake_http(url):
    calls.append(url)
    start = int(url.split("start=")[1].split("&")[0])
    return "<!DOCTYPE html>" + "".join(card(*c) for c in pages.get(start, []))
lj.http_get = fake_http

def run(*argv):
    so, se = io.StringIO(), io.StringIO()
    with redirect_stdout(so), redirect_stderr(se):
        try:
            code = lj.main(list(argv))
        except SystemExit as e:
            code = e.code
    return code, so.getvalue(), se.getvalue()

def last_json():
    return json.loads(sorted(OUT.glob("search-*.json"), key=lambda p: p.stat().st_mtime)[-1].read_text())

ok = lambda cond, msg: print(("PASS " if cond else "FAIL ") + msg) or cond
R = []
base = ["search", "--location", "Mexico", "--out", str(OUT), "--engine", "urllib", "--max-age", "6"]

# 1. --days 15: el parámetro va a LinkedIn como r1296000, filtra localmente y deja de paginar al llegar a ofertas viejas
pages.clear(); calls.clear()
pages[0] = [(100000001, "Pagosur", ago(0)), (100000002, "Créditia", ago(5)), (100000003, "Tarjetia", ago(14)),
            (100000004, "Vexa", ago(20))]
pages[10] = [(100000005, "Old Co", ago(40))]
code, out, err = run(*base, "--keywords", "pm dias", "--days", "15", "--limit", "10")
j = last_json()
R.append(ok("f_TPR=r1296000" in calls[0], "--days 15 se envía a LinkedIn como f_TPR=r1296000"))
R.append(ok([r["company"] for r in j["results"]] == ["Pagosur", "Créditia", "Tarjetia"], "quedan las de ≤15 días: {}".format([r["company"] for r in j["results"]])))
R.append(ok(len(j["excluded"]) == 1 and "más de 15 días" in j["excluded"][0]["motivo"], "Vexa (20 días) descartada con motivo"))
R.append(ok(len(calls) == 1 and "antigüedad" in err, "deja de paginar al llegar a ofertas viejas (1 petición)"))

# 2. --exclude-company puntual + no cuenta para el límite (rellena con la página siguiente)
pages.clear(); calls.clear(); clock["t"] += 60
pages[0] = [(200000001 + i, "Consultek" if i % 2 == 0 else "Empresa {}".format(i), ago(1)) for i in range(10)]
pages[10] = [(200000101 + i, "Empresa B{}".format(i), ago(2)) for i in range(10)]
code, out, err = run(*base, "--keywords", "pm excl", "--exclude-company", "consultek", "--limit", "8")
j = last_json()
R.append(ok(len(j["results"]) == 8 and all(r["company"] != "Consultek" for r in j["results"]), "8 resultados sin Consultek"))
R.append(ok(len(calls) == 2, "pidió una 2.ª página para completar el límite ({} peticiones)".format(len(calls))))
R.append(ok("Descartadas por filtros: 5 (empresa excluida (consultek): 5)" in out, "informa 5 descartadas y el motivo"))

# 3. Lista permanente: sin acentos ni mayúsculas, por palabra completa
lj.EXCLUDE_FILE.write_text("# comentario\ncreditia\nNorbank   # banco\nSpin\n", encoding="utf-8")
pages.clear(); calls.clear(); clock["t"] += 60
pages[0] = [(300000001, "Créditia", ago(1)), (300000002, "Norbank en México", ago(1)), (300000003, "Spin by Tiendita", ago(1)),
            (300000004, "Spinach Labs", ago(1)), (300000005, "Pagosur", ago(1))]
code, out, err = run(*base, "--keywords", "pm lista", "--limit", "10")
j = last_json()
R.append(ok(sorted(r["company"] for r in j["results"]) == ["Pagosur", "Spinach Labs"],
            "lista permanente excluye Créditia, Norbank en México y Spin by Tiendita; deja Spinach Labs y Pagosur"))

# 4. La caché guarda la lista sin filtrar: quitar la exclusión no requiere peticiones
lj.EXCLUDE_FILE.write_text("", encoding="utf-8"); calls.clear()
code, out, err = run(*base, "--keywords", "pm lista", "--limit", "10")
j = last_json()
R.append(ok(len(calls) == 0 and j["origin"] == "cache" and len(j["results"]) == 5,
            "sin exclusiones, la caché devuelve las 5 sin pedir nada"))

# 5. Validaciones de argumentos
code1, _, _ = run(*base, "--keywords", "x", "--days", "15", "--posted", "week")
code2, _, _ = run(*base, "--keywords", "x", "--days", "0")
R.append(ok(code1 == 2 and code2 == 2, "--days con --posted, o --days 0, dan error de uso"))

# 6. status muestra la lista permanente
lj.EXCLUDE_FILE.write_text("Consultek\ncreditia\n", encoding="utf-8")
code, out, err = run("status")
R.append(ok("Empresas excluidas siempre (excluir-empresas.txt): Consultek, creditia" in out, "status muestra la lista permanente"))

print("\n{}/{} pruebas OK".format(sum(R), len(R)))
shutil.rmtree(tmp)
sys.exit(0 if all(R) else 1)
