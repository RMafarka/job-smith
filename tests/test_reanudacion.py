"""Pruebas sin red de la reanudación de búsquedas cortadas y de los enlaces en la salida."""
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
today = dt.date.fromtimestamp(clock["t"]).isoformat()

calls, pages = [], {}
behaviour = {"fail_at": None, "code": 429, "status": {}}
DETAIL = open(FIXTURES / "linkedin_job_detail.html", encoding="utf-8").read()

def card(jid):
    return ('<li><div data-entity-urn="urn:li:jobPosting:{0}"><h3 class="base-search-card__title">Job {0}</h3>'
            '<h4 class="base-search-card__subtitle"><a>Co {0}</a></h4><span class="job-search-card__location">MX</span>'
            '<time datetime="{1}"></time></div></li>').format(jid, today)

def fake_http(url):
    calls.append(url)
    if behaviour["fail_at"] is not None and len(calls) == behaviour["fail_at"]:
        raise lj.HTTPStatusError(behaviour["code"])
    if "jobPosting/" in url:
        jid = url.rsplit("/", 1)[1]
        if jid in behaviour["status"]:
            raise lj.HTTPStatusError(behaviour["status"][jid])
        return DETAIL
    start = int(url.split("start=")[1].split("&")[0])
    return "<!DOCTYPE html>" + "".join(card(i) for i in pages.get(start, []))
lj.http_get = fake_http

def run(*argv):
    so, se = io.StringIO(), io.StringIO()
    with redirect_stdout(so), redirect_stderr(se):
        try:
            code = lj.main(list(argv))
        except SystemExit as e:
            code = e.code
    return code, so.getvalue(), se.getvalue()

state = lambda: json.loads((tmp / "estado" / "estado.json").read_text())
starts = lambda: [int(u.split("start=")[1].split("&")[0]) for u in calls if "start=" in u]
ok = lambda cond, msg: print(("PASS " if cond else "FAIL ") + msg) or cond
R = []
S = ["search", "--keywords", "senior pm", "--location", "Mexico", "--days", "15", "--limit", "25",
     "--out", str(OUT), "--engine", "urllib"]

# 1. 429 en la página 3: la tarea guarda desde dónde seguir y lo ya obtenido
pages.update({0: range(100000001, 100000011), 10: range(100000011, 100000021), 20: range(100000021, 100000031)})
behaviour["fail_at"] = 3
code, out, err = run(*S)
t = state()["queue"][0]
R.append(ok(code == 3 and t["start"] == 20 and len(t["partial"]) == 20, "429 en pág. 3: tarea con start=20 y 20 ofertas guardadas"))
R.append(ok("https://www.linkedin.com/jobs/view/100000001" in out, "la salida incluye el enlace de cada oferta"))

# 2. Repetir la misma búsqueda durante la pausa: 0 peticiones, devuelve las 20 y no pierde el progreso
calls.clear(); behaviour["fail_at"] = None
code, out, err = run(*S)
t = state()["queue"][0]
R.append(ok(code == 3 and len(calls) == 0 and "20 ofertas" in out, "en pausa, repetirla devuelve las 20 parciales sin peticiones"))
R.append(ok(t["start"] == 20 and len(t["partial"]) == 20 and len(state()["queue"]) == 1, "el progreso no se reinicia ni se duplica la tarea"))

# 3. status en pausa: mensaje claro y descripción del progreso
code, out, err = run("status")
R.append(ok("al terminar la pausa" in out and "sigue en la página 3 con 20 ofertas" in out, "status: 'al terminar la pausa' y 'sigue en la página 3'"))

# 4. Tras la pausa, resume pide solo la página 3 y completa 25
clock["t"] = state()["blocked_until"] + 1; calls.clear()
code, out, err = run("resume", "--engine", "urllib")
last = json.loads(sorted(OUT.glob("search-*.json"), key=lambda p: p.stat().st_mtime)[-1].read_text())
R.append(ok(code == 0 and starts() == [20], "resume pide solo la página 3 (starts={})".format(starts())))
R.append(ok(last["complete"] and len(last["results"]) == 25 and state()["queue"] == [], "búsqueda completa con 25 y cola vacía"))
R.append(ok(len(state()["searches"]) == 1, "la búsqueda completa queda en caché"))

# 5. Igual, pero reanudando con el mismo comando search en vez de resume
pages.update({0: range(400000001, 400000011), 10: range(400000011, 400000021), 20: range(400000021, 400000031)})
S2 = S[:2] + ["pm reanuda"] + S[3:]
clock["t"] += 60; calls.clear(); behaviour["fail_at"] = 2
code, out, err = run(*S2)
clock["t"] = state()["blocked_until"] + 1; calls.clear(); behaviour["fail_at"] = None
code, out, err = run(*S2)
R.append(ok(code == 0 and starts() == [10, 20] and "reanudo la búsqueda desde la página 2" in err,
            "repetir search tras la pausa sigue desde la pág. 2 (starts={})".format(starts())))

# 6. Fetch: dos ofertas en cola por pausa; resume las procesa en orden, y un 404 no deja bucles
clock["t"] += 60; calls.clear(); behaviour.update(fail_at=1, status={"700000002": 404})
code, out, err = run("fetch", "700000001", "700000002", "--out", str(OUT), "--engine", "urllib")
q = [t["id"] for t in state()["queue"]]
clock["t"] = state()["blocked_until"] + 1; calls.clear(); behaviour["fail_at"] = None
code2, out2, err2 = run("resume", "--engine", "urllib")
R.append(ok(code == 3 and q == ["700000001", "700000002"], "fetch en pausa: ambas en cola en orden"))
R.append(ok(code2 == 0 and state()["queue"] == [] and len(calls) == 2 and "HTTP 404" in err2,
            "resume: descarga una, omite la 404 y vacía la cola sin bucles"))
R.append(ok("https://www.linkedin.com/jobs/view/700000001" in out2, "el detalle también muestra el enlace"))
md = sorted(OUT.glob("700000001-*.md"))[0].read_text()
R.append(ok("Postular en LinkedIn: https://www.linkedin.com/jobs/view/700000001" in md, "oferta.md incluye 'Postular en LinkedIn: <link>'"))

print("\n{}/{} pruebas OK".format(sum(R), len(R)))
shutil.rmtree(tmp)
sys.exit(0 if all(R) else 1)
