"""Pruebas sin red de la prevención (medida 1) y la cola (medida 2) de linkedin_jobs.py."""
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

# Reloj falso
clock = {"t": 1796200000.0}
sleeps = []
lj._now = lambda: clock["t"]
def fake_sleep(s):
    sleeps.append(s)
    clock["t"] += s
lj._sleep = fake_sleep

# LinkedIn falso
calls = []
pages = {}          # start -> list de ids
behaviour = {"fail_at": None, "code": 429, "retry_after": None}

def card(i):
    return ('<li><div data-entity-urn="urn:li:jobPosting:{0}"><h3 class="base-search-card__title">Job {0}</h3>'
            '<h4 class="base-search-card__subtitle">Co</h4><span class="job-search-card__location">MX</span>'
            '<time datetime="2026-12-01"></time></div></li>').format(i)

DETAIL = open(FIXTURES / "linkedin_job_detail.html", encoding="utf-8").read()

def fake_http(url):
    calls.append(url)
    clock["t"] += 1
    if behaviour["fail_at"] is not None and len(calls) == behaviour["fail_at"]:
        raise lj.HTTPStatusError(behaviour["code"], behaviour["retry_after"])
    if "jobPosting/" in url:
        return DETAIL
    start = int(url.split("start=")[1].split("&")[0])
    return "<!DOCTYPE html>" + "".join(card(i) for i in pages.get(start, []))
lj.http_get = fake_http

def run(*argv):
    so, se = io.StringIO(), io.StringIO()
    with redirect_stdout(so), redirect_stderr(se):
        code = lj.main(list(argv))
    return code, so.getvalue(), se.getvalue()

def state():
    return json.loads((tmp / "estado" / "estado.json").read_text())

ok = lambda cond, msg: print(("PASS " if cond else "FAIL ") + msg) or cond
results = []
S = ["search", "--keywords", "pm fintech", "--location", "Mexico", "--limit", "25", "--out", str(OUT), "--engine", "urllib"]

# 1. Primera búsqueda: 3 páginas, ritmo 20–40 s entre peticiones
pages.update({0: range(100000001, 100000011), 10: range(100000011, 100000021), 20: range(100000021, 100000031)})
code, out, err = run(*S)
results.append(ok(code == 0 and len(calls) == 3, "1ª búsqueda: 3 peticiones, código 0"))
results.append(ok(len(sleeps) == 2 and all(19 <= s <= 41 for s in sleeps), "ritmo entre páginas 20–40 s: {}".format([round(s) for s in sleeps])))
results.append(ok("25 ofertas (25 nuevas" in out, "25 ofertas, todas nuevas"))

# 2. Misma búsqueda dentro de 6 h: caché, 0 peticiones
calls.clear(); clock["t"] += 3600
code, out, err = run(*S)
results.append(ok(code == 0 and len(calls) == 0 and "origen: caché" in out, "repetida en <6 h: sale de caché sin peticiones"))

# 3. Pasadas 6 h, 2 ofertas nuevas arriba: incremental, 1 sola página
calls.clear(); clock["t"] += 6 * 3600
pages[0] = [200000001, 200000002] + list(range(100000001, 100000009))
code, out, err = run(*S)
results.append(ok(code == 0 and len(calls) == 1, "incremental: 1 sola petición ({})".format(len(calls))))
results.append(ok("25 ofertas (2 nuevas" in out and out.count("· nueva") == 2, "2 nuevas + 23 de la caché = 25"))

# 4. Fetch con caché de detalle
calls.clear()
code, out, err = run("fetch", "9487752260", "--out", str(OUT), "--engine", "urllib")
code2, out2, err2 = run("fetch", "9487752260", "--out", str(OUT), "--engine", "urllib")
results.append(ok(code == 0 and code2 == 0 and len(calls) == 1 and "en caché" in out2, "detalle: 1ª descarga, 2ª desde caché"))

# 5. 429 a mitad de una búsqueda nueva: pausa 3 h, parcial guardado, búsqueda en cola
calls.clear(); clock["t"] += 600
pages.update({0: range(300000001, 300000011), 10: range(300000011, 300000021)})
behaviour.update(fail_at=2, code=429)
S2 = S[:2] + ["pm pagos"] + S[3:]
code, out, err = run(*S2)
st = state()
pause_h = (st["blocked_until"] - clock["t"]) / 3600
results.append(ok(code == 3 and "parcial (en pausa)" in out and "10 ofertas" in out, "429: código 3 y resultado parcial con 10 ofertas"))
results.append(ok(2.9 < pause_h <= 3.0 and len(st["queue"]) == 1 and st["queue"][0]["type"] == "search", "pausa de ~3 h ({:.2f} h) y búsqueda en cola".format(pause_h)))

# 6. Durante la pausa: fetch nuevo no toca LinkedIn y se encola; búsqueda en caché sí responde
calls.clear(); behaviour["fail_at"] = None
code, out, err = run("fetch", "9048050622", "--out", str(OUT), "--engine", "urllib")
code2, out2, err2 = run(*S)
results.append(ok(code == 3 and len(calls) == 0 and len(state()["queue"]) == 2, "en pausa: fetch encolado sin peticiones"))
results.append(ok(code2 == 0 and "origen: caché" in out2 and len(calls) == 0, "en pausa: búsqueda cacheada sí responde"))

# 7. status
code, out, err = run("status")
results.append(ok("EN PAUSA" in out and "Cola: 2 tarea(s)" in out, "status muestra pausa y 2 tareas"))

# 8. resume sin --wait durante la pausa: no hace nada
calls.clear()
code, out, err = run("resume", "--engine", "urllib")
results.append(ok(code == 3 and len(calls) == 0, "resume en pausa: código 3, sin peticiones"))

# 9. resume --wait: espera a que acabe la pausa y vacía la cola
calls.clear(); sleeps.clear()
code, out, err = run("resume", "--wait", "--engine", "urllib")
results.append(ok(code == 0 and "Cola vacía" in out and len(state()["queue"]) == 0, "resume --wait: espera y vacía la cola"))
results.append(ok(any(s > 3 * 3600 - 700 for s in sleeps), "esperó el resto de la pausa (máx. espera {:.1f} h)".format(max(sleeps) / 3600)))
results.append(ok(state()["strikes"] == 0, "tras éxito, el contador de 429 vuelve a 0"))

# 10. 429 repetidos escalan la pausa: 3 h → 6 h
behaviour.update(fail_at=1, code=429); calls.clear(); clock["t"] += 60
code, out, err = run("fetch", "111111111", "--out", str(OUT), "--engine", "urllib")
p1 = (state()["blocked_until"] - clock["t"]) / 3600
clock["t"] = state()["blocked_until"] + 1; calls.clear()
code, out, err = run("fetch", "222222222", "--out", str(OUT), "--engine", "urllib")
p2 = (state()["blocked_until"] - clock["t"]) / 3600
results.append(ok(abs(p1 - 3) < 0.01 and abs(p2 - 6) < 0.01, "429 repetidos: {:.0f} h y luego {:.0f} h".format(p1, p2)))

# 11. Retry-After manda
clock["t"] = state()["blocked_until"] + 1; calls.clear()
behaviour.update(fail_at=1, code=429, retry_after=900)
code, out, err = run("fetch", "333333333", "--out", str(OUT), "--engine", "urllib")
p3 = (state()["blocked_until"] - clock["t"]) / 60
results.append(ok(abs(p3 - 15) < 0.1, "Retry-After de 900 s respetado ({:.0f} min)".format(p3)))

# 12. 999: pausa de 24 h
clock["t"] = state()["blocked_until"] + 1; calls.clear()
behaviour.update(fail_at=1, code=999, retry_after=None)
code, out, err = run("fetch", "444444444", "--out", str(OUT), "--engine", "urllib")
p4 = (state()["blocked_until"] - clock["t"]) / 3600
results.append(ok(abs(p4 - 24) < 0.01 and "999" in state()["block_reason"], "999: pausa de 24 h"))

# 13. Presupuesto diario: con 50 usadas, pausa hasta mañana 00:05 sin petición
clock["t"] = state()["blocked_until"] + 1; behaviour["fail_at"] = None; calls.clear()
data = state(); data["used"] = 50; data["day"] = __import__("datetime").date.fromtimestamp(clock["t"]).isoformat(); data["queue"] = []
(tmp / "estado" / "estado.json").write_text(json.dumps(data))
code, out, err = run("fetch", "555555555", "--out", str(OUT), "--engine", "urllib")
until = __import__("datetime").datetime.fromtimestamp(state()["blocked_until"])
results.append(ok(code == 3 and len(calls) == 0 and until.strftime("%H:%M") == "00:05", "presupuesto agotado: pausa hasta {} sin peticiones".format(until.strftime("%Y-%m-%d %H:%M"))))

print("\n{}/{} pruebas OK".format(sum(results), len(results)))
shutil.rmtree(tmp)
sys.exit(0 if all(results) else 1)
