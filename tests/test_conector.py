"""Pruebas sin red del conector MCP de Vercel (postulaciones-api/api).

LinkedIn, Redis y el reloj se simulan. El parser es scripts/linkedin_jobs.py, igual que en
Vercel (desplegar.sh lo copia como api/_linkedin_jobs.py).
"""
import importlib.util
import json
import os
import sys
import threading
import urllib.error
import urllib.request
from datetime import datetime
from http.server import HTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
API = ROOT / "postulaciones-api" / "api"
FIXTURES = Path(__file__).resolve().parent / "fixtures"

# El parser de scripts/ se registra como _linkedin_jobs antes de importar el conector.
spec = importlib.util.spec_from_file_location("_linkedin_jobs", str(ROOT / "scripts" / "linkedin_jobs.py"))
lj = importlib.util.module_from_spec(spec)
sys.modules["_linkedin_jobs"] = lj
spec.loader.exec_module(lj)
sys.path.insert(0, str(API))
import _conector as con  # noqa: E402
spec_mcp = importlib.util.spec_from_file_location("mcp_handler", str(API / "mcp.py"))
mcp = importlib.util.module_from_spec(spec_mcp)
spec_mcp.loader.exec_module(mcp)

# Reloj falso: 2026-12-03 10:00 en Ciudad de México (UTC-6).
clock = {"t": float(__import__("calendar").timegm((2026, 12, 3, 16, 0, 0)))}
sleeps = []
con._now = lambda: clock["t"]
lj._now = lambda: clock["t"]
def fake_sleep(s):
    sleeps.append(s)
    clock["t"] += s
con._sleep = fake_sleep
pace = {"v": 30.0}
con.random.uniform = lambda a, b: pace["v"]

# LinkedIn falso
calls = []
behaviour = {"code": None, "retry_after": None, "exc": None}
DETAIL = open(FIXTURES / "linkedin_job_detail.html", encoding="utf-8").read()

def card(i, posted="2026-12-02", company="Co"):
    return ('<li><div data-entity-urn="urn:li:jobPosting:{0}"><h3 class="base-search-card__title">Job {0}</h3>'
            '<h4 class="base-search-card__subtitle">{2}</h4><span class="job-search-card__location">MX</span>'
            '<time datetime="{1}"></time></div></li>').format(i, posted, company)

pages = {}

def fake_http(url):
    calls.append(url)
    clock["t"] += 1
    if behaviour["exc"]:
        raise behaviour["exc"]
    if behaviour["code"]:
        code, behaviour["code"] = behaviour["code"], None
        raise lj.HTTPStatusError(code, behaviour["retry_after"])
    if "jobPosting/" in url:
        return DETAIL
    start = int(url.split("start=")[1].split("&")[0])
    return "<!DOCTYPE html>" + "".join(pages.get(start, []))
con.http_get = fake_http

store = con.Memoria()
ok = lambda cond, msg: print(("PASS " if cond else "FAIL ") + msg) or cond
results = []

def call(name, args=None, st=store):
    return con.llamar(name, args or {}, st)

def estado():
    return con.leer_estado(store)

def avanzar(s):
    clock["t"] += s

# ---------------------------------------------------------------- sin base de datos
p, err = call("estado_linkedin", st=None)
results.append(ok(not err and p["resultado"] == "sin_base_de_datos", "sin Redis: estado avisa que falta la base"))
p, err = call("buscar_ofertas", {"palabras_clave": "pm"}, st=None)
results.append(ok(err and "Upstash" in p["error"] and not calls, "sin Redis: buscar se niega y no pide nada"))

# ------------------------------------------------------------------- validación
p, err = call("buscar_ofertas", {})
results.append(ok(err and "palabras_clave" in p["error"], "falta palabras_clave"))
p, err = call("buscar_ofertas", {"palabras_clave": "pm", "dias": 90})
results.append(ok(err and "dias" in p["error"], "dias fuera de rango"))
p, err = call("buscar_ofertas", {"palabras_clave": "x" * 801})
results.append(ok(err and "800" in p["error"], "palabras_clave de más de 800 caracteres rechazada"))
p, err = call("buscar_ofertas", {"palabras_clave": "pm", "pagina": True})
results.append(ok(err and "pagina" in p["error"], "pagina booleana rechazada"))
p, err = call("ver_oferta", {"id": "abc"})
results.append(ok(err and "ID" in p["error"], "ver_oferta sin ID válido"))
p, err = call("no_existe")
results.append(ok(err, "herramienta desconocida"))
results.append(ok(not calls, "la validación no gasta peticiones"))

# ------------------------------------------------------------------ búsqueda
pages[0] = [card(i) for i in range(1000000001, 1000000011)]          # 10 ofertas
pages[10] = [card(1000000011), card(1000000012, posted="2026-11-01"),  # una vieja
             card(1000000013, company="Banco Excluido SA")]
q = {"palabras_clave": "Senior Product Manager", "dias": 15, "excluir_empresas": ["banco excluido"]}
p, err = call("buscar_ofertas", dict(q, pagina=0))
results.append(ok(not err and p["resultado"] == "ok" and p["origen"] == "linkedin" and len(p["ofertas"]) == 10
                  and p["hay_mas"] and len(calls) == 1, "página 0: 10 ofertas, hay_mas, 1 petición"))
results.append(ok("f_TPR=r1296000" in calls[0] and "sortBy=DD" in calls[0] and "start=0" in calls[0],
                  "parámetros: 15 días, recientes, start=0"))
results.append(ok(estado()["used"] == 1 and p["linkedin"]["peticiones_hoy"] == 1, "contador: 1/50"))

p, err = call("buscar_ofertas", dict(q, pagina=0))
results.append(ok(p["origen"] == "cache" and len(calls) == 1, "misma página: sale de la caché sin petición"))

pace["v"] = 30.0
p, err = call("buscar_ofertas", dict(q, pagina=1))
results.append(ok(p["resultado"] == "esperar" and 25 <= p["esperar_s"] <= 32 and len(calls) == 1,
                  "ritmo: faltan ~29 s (> 25) -> 'esperar' sin petición"))
avanzar(10)
n_sleeps = len(sleeps)
p, err = call("buscar_ofertas", dict(q, pagina=1))
results.append(ok(p["resultado"] == "ok" and len(sleeps) == n_sleeps + 1 and 0 < sleeps[-1] <= 25 and len(calls) == 2,
                  "ritmo: faltan <= 25 s -> espera dentro de la llamada ({:.0f} s) y pide".format(sleeps[-1])))
ids = [o["id"] for o in p["ofertas"]]
mot = {d["id"]: d["motivo"] for d in p["descartadas"]}
results.append(ok(ids == ["1000000011"] and "excluida" in mot.get("1000000013", "") and "días" in mot.get("1000000012", ""),
                  "filtros: vieja y empresa excluida van a descartadas"))
results.append(ok(p["hay_mas"] is False, "página corta y con ofertas viejas: hay_mas = false"))

# ------------------------------------------------------------------ candado
store.set(con.K_CANDADO, "otro", ex=90)
avanzar(60)
p, err = call("buscar_ofertas", dict(q, pagina=2))
results.append(ok(p["resultado"] == "ocupado" and p["esperar_s"] > 0 and len(calls) == 2, "candado ocupado -> 'ocupado' sin petición"))
store.delete(con.K_CANDADO)

# ------------------------------------------------------------------ ver_oferta
avanzar(60)
p, err = call("ver_oferta", {"id": "https://www.linkedin.com/jobs/view/9048050622/"})
o = p.get("oferta", {})
results.append(ok(not err and p["origen"] == "linkedin" and o.get("id") == "9048050622" and o.get("estado") in ("activa", "cerrada")
                  and len(o.get("descripcion", "")) > 200 and len(calls) == 3, "ver_oferta: detalle con descripción (1 petición)"))
p, err = call("ver_oferta", {"id": "9048050622"})
results.append(ok(p["origen"] == "cache" and len(calls) == 3, "ver_oferta: segunda vez desde la caché"))
avanzar(60)
p, err = call("ver_oferta", {"id": "9048050622", "refrescar": True})
results.append(ok(p["origen"] == "linkedin" and len(calls) == 4, "ver_oferta refrescar=true: pide de nuevo"))
avanzar(60)
behaviour["code"] = 404
p, err = call("ver_oferta", {"id": "5555555555", "refrescar": True})
results.append(ok(not err and p["oferta"]["estado"] == "no_disponible", "HTTP 404 -> estado no_disponible"))
results.append(ok(estado()["blocked_until"] == 0, "un 404 no pausa LinkedIn"))

# ------------------------------------------------------------------ modalidad
p, err = call("buscar_ofertas", {"palabras_clave": "pm", "modalidad": ["a distancia"]})
results.append(ok(err and "modalidad" in p["error"], "modalidad inválida rechazada"))
avanzar(60)
n = len(calls)
p, err = call("buscar_ofertas", dict(q, pagina=0, modalidad=["hibrido", "remoto", "remoto"]))
results.append(ok(p["resultado"] == "ok" and p["origen"] == "linkedin" and len(calls) == n + 1 and "f_WT=2%2C3" in calls[-1]
                  and p["consulta"]["modalidad"] == ["remoto", "hibrido"], "modalidad remoto+híbrido: f_WT=2,3 y caché propia"))
avanzar(60)
p, err = call("buscar_ofertas", dict(q, pagina=0, modalidad=["presencial", "remoto", "hibrido"]))
results.append(ok(p["origen"] == "cache" and len(calls) == n + 1, "las tres modalidades = sin filtro (misma caché que sin modalidad)"))
p, err = call("buscar_ofertas", dict(q, pagina=0, modalidad=["remoto", "hibrido"]))
results.append(ok(p["origen"] == "cache" and len(calls) == n + 1, "mismo filtro en otro orden: sale de la caché"))

avanzar(60)
n = len(calls)
consulta_or = '(senior product manager) OR "sr pm" OR (product lead)'
p, err = call("buscar_ofertas", {"palabras_clave": consulta_or, "dias": 15, "modalidad": []})
results.append(ok(p["resultado"] == "ok" and len(calls) == n + 1 and "keywords=%28senior+product+manager%29+OR+%22sr+pm%22" in calls[-1]
                  and "f_WT" not in calls[-1], "consulta con OR, comillas y paréntesis: va tal cual y sin modalidad"))

# ------------------------------------------------------------------ 429 / 999
avanzar(60)
behaviour["code"] = 429
p, err = call("ver_oferta", {"id": "6666666666"})
st = estado()
results.append(ok(p["resultado"] == "pausa" and abs((st["blocked_until"] - clock["t"]) - 3 * 3600) < 5 and st["strikes"] == 1,
                  "429: pausa de 3 h"))
n = len(calls)
p, err = call("ver_oferta", {"id": "6666666666"})
results.append(ok(p["resultado"] == "pausa" and len(calls) == n and p["linkedin"]["en_pausa"], "en pausa: no pide nada"))
avanzar(3 * 3600 + 60)
behaviour["code"] = 429
p, err = call("ver_oferta", {"id": "6666666666"})
st = estado()
results.append(ok(abs((st["blocked_until"] - clock["t"]) - 6 * 3600) < 5 and st["strikes"] == 2, "segundo 429 seguido: 6 h"))
avanzar(6 * 3600 + 60)
behaviour["code"], behaviour["retry_after"] = 429, 7200
p, err = call("ver_oferta", {"id": "6666666666"})
results.append(ok(abs((estado()["blocked_until"] - clock["t"]) - 7200) < 5, "Retry-After manda: 2 h"))
behaviour["retry_after"] = None
avanzar(7200 + 60)
p, err = call("ver_oferta", {"id": "6666666666"})
results.append(ok(p["resultado"] == "ok" and estado()["strikes"] == 0, "tras la pausa: responde y se reinician los strikes"))
avanzar(60)
behaviour["code"] = 999
p, err = call("ver_oferta", {"id": "7777777777"})
results.append(ok(abs((estado()["blocked_until"] - clock["t"]) - 24 * 3600) < 5 and "999" in estado()["block_reason"], "999: pausa de 24 h"))

# ------------------------------------------------------------------ errores de red
store.delete(con.K_ESTADO)
behaviour["exc"] = OSError("timeout")
p, err = call("ver_oferta", {"id": "8888888888"})
behaviour["exc"] = None
results.append(ok(err and "LinkedIn" in p["error"] and estado()["blocked_until"] == 0
                  and estado()["ultima"]["http"] == "sin respuesta", "sin respuesta: error claro, sin pausa"))
results.append(ok(store.get(con.K_CANDADO) is None, "el candado se libera aunque falle"))

# ------------------------------------------------------------------ presupuesto y día
st = estado(); st["used"] = 50; st["next_allowed_at"] = 0; con.guardar_estado(store, st)
n = len(calls)
p, err = call("ver_oferta", {"id": "9999999999"})
hasta = datetime.fromtimestamp(estado()["blocked_until"], con.MX)
results.append(ok(p["resultado"] == "pausa" and len(calls) == n and hasta.strftime("%H:%M") == "00:05"
                  and hasta.date().isoformat() == "2026-12-04", "presupuesto agotado: pausa hasta mañana 00:05 (hora MX)"))
clock["t"] = hasta.timestamp() + 60
st = estado()
results.append(ok(st["used"] == 0 and st["day"] == "2026-12-04", "día nuevo (hora MX): contador a 0"))

# ------------------------------------------------------------------ Apify (plan B)
# Token en cabecera, nunca en la URL (con la función real y urlopen simulado).
apify_real, capt = con.apify_http, {}
class _Resp:
    def __init__(self, b): self.b = b
    def read(self): return self.b
    def __enter__(self): return self
    def __exit__(self, *a): return False
def fake_urlopen(req, timeout=None):
    capt["url"], capt["auth"], capt["timeout"] = req.full_url, req.get_header("Authorization"), timeout
    return _Resp(b'{"data": {"id": "r"}}')
os.environ["APIFY_TOKEN"] = "apify_api_SECRETO"
urlopen_orig, con.urllib.request.urlopen = con.urllib.request.urlopen, fake_urlopen
apify_real("POST", "/acts/x/runs", {"waitForFinish": 30}, {"a": 1})
con.urllib.request.urlopen = urlopen_orig
results.append(ok("SECRETO" not in capt["url"] and capt["auth"] == "Bearer apify_api_SECRETO" and capt["timeout"] < 60,
                  "Apify: token en la cabecera, no en la URL; timeout < 60 s"))

ap_calls = []
ap = {"seq": [], "items": [], "fail": None}
def fake_apify(method, path, query=None, body=None):
    ap_calls.append((method, path, dict(query or {}), body))
    if ap["fail"]:
        raise con.ErrorDeUso(ap["fail"])
    if method == "POST" or path.startswith("/actor-runs/"):
        return {"data": {"id": "run1", "status": ap["seq"].pop(0), "defaultDatasetId": "ds1"}}
    return list(ap["items"])
con.apify_http = fake_apify

def item(i, posted="2026-12-02"):
    return {"id": str(i), "url": "https://www.linkedin.com/jobs/view/pm-at-co-{}".format(i), "title": "PM {}".format(i),
            "companyName": "Co", "location": "Mexico City", "postedDate": posted, "salary": None, "recruiterName": "Alguien"}

sa = con.Memoria()
qa = {"palabras_clave": "(senior product manager) OR (sr pm)", "dias": 15, "modalidad": ["remoto", "hibrido"]}
del os.environ["APIFY_TOKEN"]
p, err = call("estado_linkedin", st=sa)
results.append(ok(p["apify"]["configurado"] is False and p["apify"]["disponible"] is False, "Apify sin token: no configurado"))
p, err = call("buscar_ofertas", dict(qa, fuente="apify"), st=sa)
results.append(ok(err and "APIFY_TOKEN" in p["error"] and not ap_calls, "fuente=apify sin token: error claro, sin llamadas"))
st = con.leer_estado(sa); st["blocked_until"] = clock["t"] + 3600; st["block_reason"] = "429"; con.guardar_estado(sa, st)
n = len(calls)
p, err = call("buscar_ofertas", dict(qa, pagina=0), st=sa)
results.append(ok(p["resultado"] == "pausa" and not ap_calls and len(calls) == n, "sin token y LinkedIn en pausa: pausa de siempre"))

os.environ["APIFY_TOKEN"] = "apify_api_SECRETO"
p, err = call("buscar_ofertas", dict(qa, fuente="otra"), st=sa)
results.append(ok(err and "fuente" in p["error"], "fuente inválida rechazada"))
p, err = call("buscar_ofertas", dict(qa, fuente="linkedin"), st=sa)
results.append(ok(p["resultado"] == "pausa" and not ap_calls, "fuente=linkedin: nunca usa Apify"))

ap["seq"] = ["RUNNING"]
p, err = call("buscar_ofertas", dict(qa, pagina=0), st=sa)
m, path, qry, body = ap_calls[-1] if ap_calls else (None, "", {}, {})
params_ok = {d["key"]: d["value"] for d in (body or {}).get("urlParam", [])} == {"f_TPR": "r1296000", "f_WT": "2,3", "sortBy": "DD"}
results.append(ok(p["resultado"] == "esperar" and p["fuente"] == "apify" and p["esperar_s"] == 3 and len(calls) == n
                  and m == "POST" and path == "/acts/valig~linkedin-jobs-scraper/runs", "LinkedIn en pausa: lanza la corrida en Apify y pide esperar"))
results.append(ok(qry.get("waitForFinish") == 30 and qry.get("maxItems") == 30 and qry.get("maxTotalChargeUsd") == 0.05
                  and body["keywords"] == qa["palabras_clave"] and body["location"] == "Mexico" and body["limit"] == 30 and params_ok,
                  "entrada de Apify: misma consulta, 15 días, remoto+híbrido, recientes; topes de 30 ofertas y $0.05"))

ap["seq"] = ["SUCCEEDED"]
ap["items"] = ([item(2000000000 + i) for i in range(22)] + [item(2000000005), {"title": "sin id"}, item(2000000099, posted="2026-11-01")])
p, err = call("buscar_ofertas", dict(qa, pagina=0), st=sa)
o = p.get("ofertas", [{}])
results.append(ok(p["resultado"] == "ok" and p["fuente"] == "apify" and p["origen"] == "apify" and len(o) == 10 and p["hay_mas"]
                  and ap_calls[-2][1] == "/actor-runs/run1" and ap_calls[-1][1] == "/datasets/ds1/items",
                  "segunda llamada: la corrida terminó, página 0 con 10 ofertas y hay_mas"))
results.append(ok(o[0]["url"] == "https://www.linkedin.com/jobs/view/2000000000" and set(o[0]) == {"id", "puesto", "empresa", "ubicacion", "publicada", "salario", "url"}
                  and o[0]["salario"] == "", "ofertas de Apify con la forma de siempre (URL normalizada, sin datos de reclutadores)"))
k = len(ap_calls)
p1, _ = call("buscar_ofertas", dict(qa, pagina=1), st=sa)
p2, _ = call("buscar_ofertas", dict(qa, pagina=2), st=sa)
results.append(ok(p1["origen"] == "cache" and len(p1["ofertas"]) == 10 and p1["hay_mas"] and len(ap_calls) == k,
                  "página 1: desde la caché de la corrida, sin otra llamada"))
results.append(ok(len(p2["ofertas"]) == 2 and [d["id"] for d in p2["descartadas"]] == ["2000000099"] and p2["hay_mas"] is False,
                  "página 2: repetidas y sin ID fuera, la vieja a descartadas, hay_mas false"))
p, err = call("estado_linkedin", st=sa)
a = p["apify"]
results.append(ok(a["configurado"] and a["disponible"] and a["corridas_mes"] == 1 and a["ofertas_mes"] == 23 and a["gasto_estimado_usd"] == 0.01,
                  "estado: 1 corrida y 23 ofertas este mes (~$0.01)"))

sa.delete(con.K_ESTADO)
behaviour["code"] = 429
ap["seq"] = ["SUCCEEDED"]
n, k = len(calls), len(ap_calls)
p, err = call("buscar_ofertas", dict(qa, dias=7, pagina=0), st=sa)
results.append(ok(p["resultado"] == "ok" and p["fuente"] == "apify" and len(calls) == n + 1 and len(ap_calls) == k + 2
                  and con.leer_estado(sa)["blocked_until"] > clock["t"], "429 en este momento: pausa y sigue por Apify en la misma llamada"))

ap["seq"] = ["SUCCEEDED"]
ap["items"] = [item(3000000001, posted="2026-11-20"), item(3000000002, posted="2026-12-03"), item(3000000003, posted="2026-11-25")]
p, err = call("buscar_ofertas", dict(qa, dias=20, fuente="apify"), st=sa)
results.append(ok([o["publicada"] for o in p["ofertas"]] == ["2026-12-03", "2026-11-25", "2026-11-20"],
                  "Apify en desorden: se ordenan de la más reciente a la más vieja"))

ap["seq"] = ["FAILED"]
p, err = call("buscar_ofertas", dict(qa, dias=3), st=sa)
marcas = [key for key in sa.d if key.startswith("ap:corrida:")]
results.append(ok(err and "FAILED" in p["error"] and not marcas, "corrida FAILED: error claro y no queda marca"))
ap["fail"] = "Apify respondió HTTP 402: saldo insuficiente."
p, err = call("buscar_ofertas", dict(qa, dias=3), st=sa)
ap["fail"] = None
results.append(ok(err and "402" in p["error"] and not [key for key in sa.d if key.startswith("ap:corrida:")],
                  "error HTTP de Apify al lanzar: se informa y no queda marca"))

h = con.hashlib.sha1(json.dumps({"keywords": qa["palabras_clave"], "location": "Mexico", "sortBy": "DD", "f_TPR": "r86400", "f_WT": "2,3"},
                                sort_keys=True).encode("utf-8")).hexdigest()
sa.set("ap:corrida:" + h, json.dumps({"id": None}), ex=900)
k = len(ap_calls)
p, err = call("buscar_ofertas", dict(qa, dias=1), st=sa)
results.append(ok(p["resultado"] == "esperar" and p["esperar_s"] == 5 and len(ap_calls) == k, "otra llamada está lanzando la corrida: esperar sin lanzar otra"))

sa.set(con.K_APIFY_MES + con._mes(), json.dumps({"corridas": con.APIFY_TOPE_MES, "ofertas": 0}))
p, err = call("buscar_ofertas", dict(qa, dias=2), st=sa)
results.append(ok(p["resultado"] == "pausa" and "tope" in p["mensaje"] and len(ap_calls) == k and p["apify"]["disponible"] is False,
                  "tope mensual de Apify: vuelve la pausa de LinkedIn, sin corrida"))
p, err = call("buscar_ofertas", dict(qa, dias=2, fuente="apify"), st=sa)
results.append(ok(err and "tope" in p["error"], "tope mensual con fuente=apify: error"))
del os.environ["APIFY_TOKEN"]

# ------------------------------------------------------------------ MCP (JSON-RPC)
os.environ["MCP_TOKEN"] = "t" * 40
results.append(ok(mcp.autorizado("/api/mcp?k=" + "t" * 40) and mcp.autorizado("/mcp/" + "t" * 40),
                  "token por query (?k=) o por ruta (/mcp/<token>)"))
results.append(ok(not mcp.autorizado("/api/mcp?k=" + "x" * 40) and not mcp.autorizado("/api/mcp"), "token inválido o ausente: no"))
os.environ["MCP_TOKEN"] = "corto"
results.append(ok(not mcp.autorizado("/api/mcp?k=corto"), "token de menos de 32 caracteres: nunca vale"))
os.environ["MCP_TOKEN"] = "t" * 40

r = mcp.atender({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                 "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "x", "version": "1"}}},
                lambda: store)
results.append(ok(r["result"]["protocolVersion"] == "2025-03-26" and "tools" in r["result"]["capabilities"], "initialize"))
r = mcp.atender({"jsonrpc": "2.0", "id": 2, "method": "initialize", "params": {"protocolVersion": "2099-01-01"}}, lambda: store)
results.append(ok(r["result"]["protocolVersion"] == "2025-06-18", "versión desconocida: ofrece la más reciente"))
results.append(ok(mcp.atender({"jsonrpc": "2.0", "method": "notifications/initialized"}, lambda: store) is None, "notificación sin respuesta"))
r = mcp.atender({"jsonrpc": "2.0", "id": 3, "method": "tools/list"}, lambda: store)
names = [t["name"] for t in r["result"]["tools"]]
results.append(ok(names == ["estado_linkedin", "buscar_ofertas", "ver_oferta"] and all("fn" not in t for t in r["result"]["tools"]),
                  "tools/list: 3 herramientas, sin funciones internas"))
r = mcp.atender({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "estado_linkedin", "arguments": {}}}, lambda: store)
results.append(ok(r["result"]["isError"] is False and r["result"]["structuredContent"]["resultado"] == "ok"
                  and json.loads(r["result"]["content"][0]["text"])["resultado"] == "ok", "tools/call: structuredContent y texto JSON"))
r = mcp.atender({"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "buscar_ofertas", "arguments": {}}}, lambda: store)
results.append(ok(r["result"]["isError"] is True and "structuredContent" not in r["result"], "tools/call con error: isError"))
r = mcp.atender({"jsonrpc": "2.0", "id": 6, "method": "nada"}, lambda: store)
results.append(ok(r["error"]["code"] == -32601, "método desconocido: -32601"))
def boom():
    raise RuntimeError("Redis caído")
r = mcp.atender({"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "estado_linkedin"}}, boom)
results.append(ok(r["result"]["isError"] and "RuntimeError" in r["result"]["content"][0]["text"], "fallo interno: isError sin tumbar el servidor"))

# ------------------------------------------------------------------ HTTP de punta a punta
con.almacen_desde_entorno = lambda: store
srv = HTTPServer(("127.0.0.1", 0), mcp.handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = "http://127.0.0.1:{}".format(srv.server_port)

def post(path, body):
    data = json.dumps(body).encode()
    req = urllib.request.Request(base + path, data=data, method="POST",
                                 headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream"})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw = resp.read()
            return resp.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        return e.code, None

code, _ = post("/mcp/" + "x" * 40, {"jsonrpc": "2.0", "id": 1, "method": "ping"})
results.append(ok(code == 404, "HTTP: token incorrecto -> 404"))
code, body = post("/mcp/" + "t" * 40, {"jsonrpc": "2.0", "id": 1, "method": "ping"})
results.append(ok(code == 200 and body == {"jsonrpc": "2.0", "id": 1, "result": {}}, "HTTP: ping"))
code, body = post("/api/mcp?k=" + "t" * 40, {"jsonrpc": "2.0", "method": "notifications/initialized"})
results.append(ok(code == 202 and body is None, "HTTP: notificación -> 202 sin cuerpo"))
code, body = post("/mcp/" + "t" * 40, [{"jsonrpc": "2.0", "id": 1, "method": "ping"}, {"jsonrpc": "2.0", "method": "notifications/x"}])
results.append(ok(code == 200 and isinstance(body, list) and len(body) == 1, "HTTP: lote"))
try:
    urllib.request.urlopen(base + "/mcp/" + "t" * 40, timeout=5)
    got = 200
except urllib.error.HTTPError as e:
    got = e.code
results.append(ok(got == 405, "HTTP: GET -> 405 (sin SSE)"))
srv.shutdown()

print("\n{}/{} pruebas OK".format(sum(results), len(results)))
sys.exit(0 if all(results) else 1)
