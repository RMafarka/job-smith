"""Lógica del conector "Postulaciones": LinkedIn público (sin sesión) desde Vercel.

Las mismas reglas anti-bloqueo que scripts/linkedin_jobs.py en local, con el estado
en Upstash Redis en vez de ofertas/.estado/estado.json:
  - Ritmo: 20–40 s entre peticiones. Si falta poco (<= ESPERA_MAX s) se espera dentro de
    la llamada; si falta más, se responde "esperar" con los segundos que faltan.
  - Presupuesto: 50 peticiones al día (hora de Ciudad de México).
  - 429: pausa de 3 h (6, 12 y 24 h si se repite) o lo que diga Retry-After. 999: 24 h.
  - Una sola petición a LinkedIn por llamada, y nunca dos a la vez (candado en Redis).
  - Caché: una página de búsqueda se reutiliza 6 h; el detalle de una oferta, 30 días
    (salvo refrescar=True, que es lo que usa "Revisar vigencia").

El parser es scripts/linkedin_jobs.py, copiado como api/_linkedin_jobs.py por desplegar.sh.
Sin base de datos no se hace ninguna petición: sin ella no se puede garantizar el ritmo.

Plan B (Apify): si LinkedIn está en pausa o sin presupuesto y hay APIFY_TOKEN, buscar_ofertas
corre el actor valig/linkedin-jobs-scraper (sin login) en Apify. Una corrida trae hasta
APIFY_LIMITE ofertas de LinkedIn con su ID, se guarda 6 h y se sirve en páginas de 10, igual que
la búsqueda directa. Tope: APIFY_TOPE_MES corridas al mes y APIFY_MAX_USD por corrida.
ver_oferta no tiene plan B.
"""
import hashlib
import json
import os
import random
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone

# Ciudad de México no tiene horario de verano desde 2022: UTC-6 todo el año.
os.environ["TZ"] = "CST+6"
if hasattr(time, "tzset"):
    time.tzset()

import _linkedin_jobs as lj  # noqa: E402

MX = timezone(timedelta(hours=-6))
ESPERA_MAX = 25            # s que una llamada puede esperar por el ritmo antes de responder "esperar"
CANDADO_S = 90             # vida máxima del candado en Redis
CACHE_BUSQUEDA_S = 6 * 3600
CACHE_OFERTA_S = 30 * 86400
PAGINA_MAX = 9             # páginas 0..9 = 100 ofertas, el tope de linkedin_jobs.py
MODALIDAD = {"presencial": "1", "remoto": "2", "hibrido": "3"}   # filtro f_WT de LinkedIn
K_ESTADO = "li:estado"
K_CANDADO = "li:candado"

APIFY_API = "https://api.apify.com/v2"
APIFY_ACTOR = "valig~linkedin-jobs-scraper"
APIFY_LIMITE = 30          # ofertas por corrida: el tablero se detiene en 25 por filtro
APIFY_ESPERA = 30          # s que una llamada espera a que termine la corrida (Apify admite hasta 60)
APIFY_TIMEOUT_S = 300      # vida máxima de una corrida en Apify
APIFY_MAX_USD = 0.05       # tope de costo por corrida (lo aplica Apify)
APIFY_TOPE_MES = 150       # corridas al mes; ~$2 con los precios del plan Free
APIFY_MARCA_S = 900        # vida de la marca "corrida en curso"
APIFY_USD_CORRIDA = 0.001  # precios del plan Free (dic 2026), solo para estimar el gasto
APIFY_USD_OFERTA = 0.0004
APIFY_CAMPOS = "id,url,title,companyName,location,postedDate,salary"
K_APIFY_MES = "ap:mes:"

# Reloj inyectable (las pruebas lo sustituyen).
_now = time.time
_sleep = time.sleep


class ErrorDeUso(Exception):
    """Argumentos inválidos o falta configuración: la herramienta responde isError."""


# ------------------------------------------------------------------------ almacén

class RedisREST:
    """Cliente mínimo de la API REST de Upstash Redis (sin dependencias)."""

    def __init__(self, url, token):
        self.url = url.rstrip("/")
        self.token = token

    def cmd(self, *args):
        req = urllib.request.Request(
            self.url, data=json.dumps([str(a) for a in args]).encode("utf-8"), method="POST",
            headers={"Authorization": "Bearer " + self.token, "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if "error" in data:
            raise RuntimeError("Redis: " + str(data["error"]))
        return data.get("result")

    def get(self, key):
        return self.cmd("GET", key)

    def set(self, key, value, ex=None, nx=False):
        args = ["SET", key, value]
        if ex:
            args += ["EX", int(ex)]
        if nx:
            args.append("NX")
        return self.cmd(*args) == "OK"

    def delete(self, key):
        self.cmd("DEL", key)


class Memoria:
    """Mismo contrato que RedisREST, en memoria (pruebas)."""

    def __init__(self):
        self.d = {}

    def _vivo(self, key):
        v = self.d.get(key)
        if v and v[1] is not None and v[1] <= _now():
            del self.d[key]
            return None
        return v

    def get(self, key):
        v = self._vivo(key)
        return v[0] if v else None

    def set(self, key, value, ex=None, nx=False):
        if nx and self._vivo(key):
            return False
        self.d[key] = (str(value), _now() + ex if ex else None)
        return True

    def delete(self, key):
        self.d.pop(key, None)


def almacen_desde_entorno():
    url = os.environ.get("KV_REST_API_URL") or os.environ.get("UPSTASH_REDIS_REST_URL")
    token = os.environ.get("KV_REST_API_TOKEN") or os.environ.get("UPSTASH_REDIS_REST_TOKEN")
    return RedisREST(url, token) if url and token else None


# --------------------------------------------------------------------------- HTTP

def http_get(url):
    """GET con huella TLS de Chrome (curl_cffi), como el motor scrapling en local."""
    from curl_cffi import requests as creq
    resp = creq.get(url, impersonate="chrome", timeout=15,
                    headers={"Accept-Language": lj.ACCEPT_LANGUAGE})
    if resp.status_code >= 400:
        raise lj.HTTPStatusError(resp.status_code, lj.parse_retry_after(resp.headers.get("retry-after")))
    return resp.text or ""


# ---------------------------------------------------------------- estado y ritmo

def _iso(ts):
    return datetime.fromtimestamp(ts, MX).isoformat(timespec="seconds") if ts else None


def _hoy():
    return datetime.fromtimestamp(_now(), MX).date().isoformat()


def leer_estado(store):
    raw = store.get(K_ESTADO)
    try:
        st = json.loads(raw) if raw else {}
    except ValueError:
        st = {}
    st.setdefault("next_allowed_at", 0.0)
    st.setdefault("used", 0)
    st.setdefault("blocked_until", 0.0)
    st.setdefault("block_reason", "")
    st.setdefault("strikes", 0)
    st.setdefault("ultima", None)
    if st.get("day") != _hoy():
        st["day"], st["used"] = _hoy(), 0
    return st


def guardar_estado(store, st):
    store.set(K_ESTADO, json.dumps(st, ensure_ascii=False))


def estado_publico(st):
    now = _now()
    pausa = st["blocked_until"] > now
    return {
        "disponible": not pausa and st["used"] < lj.DAILY_BUDGET,
        "en_pausa": pausa,
        "pausa_hasta": _iso(st["blocked_until"]) if pausa else None,
        "motivo": st["block_reason"] if pausa else "",
        "peticiones_hoy": st["used"],
        "presupuesto": lj.DAILY_BUDGET,
        "proxima_peticion_en_s": max(0, int(round(st["next_allowed_at"] - now))),
        "ritmo_s": list(lj.PACE),
        "ultima_peticion": st["ultima"],
        "region": os.environ.get("VERCEL_REGION", ""),
    }


def _manana_0005():
    d = datetime.fromtimestamp(_now(), MX).date() + timedelta(days=1)
    return datetime(d.year, d.month, d.day, 0, 5, tzinfo=MX).timestamp()


def peticion(store, url, tipo):
    """Una petición a LinkedIn con candado, pausa, presupuesto y ritmo.

    Devuelve (resultado, cuerpo):
      ("ok", html) | ("esperar", segundos) | ("pausa", None) | ("ocupado", None)
      | ("http", codigo) | ("red", mensaje)
    """
    nonce = uuid.uuid4().hex
    if not store.set(K_CANDADO, nonce, ex=CANDADO_S, nx=True):
        return "ocupado", None
    try:
        st = leer_estado(store)
        if st["blocked_until"] > _now():
            return "pausa", None
        if st["used"] >= lj.DAILY_BUDGET:
            st["blocked_until"] = _manana_0005()
            st["block_reason"] = "presupuesto diario agotado ({} peticiones)".format(lj.DAILY_BUDGET)
            guardar_estado(store, st)
            return "pausa", None
        wait = st["next_allowed_at"] - _now()
        if wait > ESPERA_MAX:
            return "esperar", int(wait) + 1
        if wait > 0:
            _sleep(wait)
        st["used"] += 1
        st["next_allowed_at"] = _now() + random.uniform(*lj.PACE)
        st["ultima"] = {"cuando": _iso(_now()), "tipo": tipo, "http": None}
        guardar_estado(store, st)
        try:
            body = http_get(url)
        except lj.HTTPStatusError as e:
            st["ultima"]["http"] = e.code
            if e.code == 429:
                st["blocked_until"] = _now() + (
                    e.retry_after or lj.PAUSES_429[min(st["strikes"], len(lj.PAUSES_429) - 1)])
                st["block_reason"] = "429 (límite de peticiones de LinkedIn)"
                st["strikes"] += 1
            elif e.code == 999:
                st["blocked_until"] = _now() + lj.PAUSE_999
                st["block_reason"] = "999 (LinkedIn rechaza el acceso automatizado)"
                st["strikes"] += 1
            guardar_estado(store, st)
            return ("pausa", None) if e.code in (429, 999) else ("http", e.code)
        except Exception as e:  # red, TLS, timeout
            st["ultima"]["http"] = "sin respuesta"
            guardar_estado(store, st)
            return "red", "{}: {}".format(type(e).__name__, str(e)[:200])
        st["ultima"]["http"] = 200
        st["strikes"] = 0
        guardar_estado(store, st)
        return "ok", body
    finally:
        if store.get(K_CANDADO) == nonce:
            store.delete(K_CANDADO)


def _no_ok(store, resultado, valor):
    """Respuesta común cuando no hubo HTML: esperar, pausa u ocupado."""
    st = leer_estado(store)
    out = {"resultado": resultado, "linkedin": estado_publico(st)}
    if resultado == "esperar":
        out["esperar_s"] = valor
        out["mensaje"] = "Ritmo anti-bloqueo: vuelve a llamar en {} s.".format(valor)
    elif resultado == "ocupado":
        out["esperar_s"] = 10
        out["mensaje"] = "Hay otra petición a LinkedIn en curso; vuelve a llamar en unos segundos."
    elif resultado == "pausa":
        out["mensaje"] = "LinkedIn en pausa hasta {} — {}.".format(
            out["linkedin"]["pausa_hasta"], out["linkedin"]["motivo"])
    out["apify"] = estado_apify(store)
    return out


# ------------------------------------------------------------------ Apify (plan B)

class TopeApify(Exception):
    """Se llegó a APIFY_TOPE_MES corridas este mes."""


def apify_token():
    return (os.environ.get("APIFY_TOKEN") or "").strip()


def apify_http(method, path, query=None, body=None):
    """Llamada a la API de Apify; devuelve el JSON. El token va en la cabecera, nunca en la URL."""
    url = APIFY_API + path + ("?" + urllib.parse.urlencode(query) if query else "")
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": "Bearer " + apify_token(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=APIFY_ESPERA + 15) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        try:
            msg = str(json.loads(e.read().decode("utf-8")).get("error", {}).get("message", ""))
        except Exception:
            msg = ""
        raise ErrorDeUso("Apify respondió HTTP {}{}.".format(e.code, ": " + msg[:200] if msg else ""))
    except Exception as e:
        raise ErrorDeUso("No se pudo contactar a Apify ({}).".format(type(e).__name__))


def _json(raw):
    try:
        return json.loads(raw) if raw else None
    except ValueError:
        return None


def _mes():
    return datetime.fromtimestamp(_now(), MX).strftime("%Y-%m")


def uso_apify(store):
    u = _json(store.get(K_APIFY_MES + _mes())) or {}
    return {"corridas": int(u.get("corridas") or 0), "ofertas": int(u.get("ofertas") or 0)}


def _sumar_uso(store, corridas=0, ofertas=0):
    u = uso_apify(store)
    u["corridas"] += corridas
    u["ofertas"] += ofertas
    store.set(K_APIFY_MES + _mes(), json.dumps(u), ex=40 * 86400)


def estado_apify(store):
    conf = bool(apify_token())
    u = uso_apify(store)
    return {
        "configurado": conf,
        "disponible": conf and u["corridas"] < APIFY_TOPE_MES,
        "corridas_mes": u["corridas"],
        "ofertas_mes": u["ofertas"],
        "tope_mes": APIFY_TOPE_MES,
        "gasto_estimado_usd": round(u["corridas"] * APIFY_USD_CORRIDA + u["ofertas"] * APIFY_USD_OFERTA, 2),
    }


def _limpio(v, n=300):
    return " ".join(str(v if v is not None else "").split())[:n]


def _card_apify(x):
    """Un resultado del actor con la misma forma que lj.parse_cards (o None si no trae ID)."""
    if not isinstance(x, dict):
        return None
    jid = _limpio(x.get("id"), 20)
    if not re.fullmatch(r"\d{6,}", jid):
        m = re.search(r"(\d{8,})", _limpio(x.get("url"), 500))
        if not m:
            return None
        jid = m.group(1)
    posted = _limpio(x.get("postedDate"), 30)
    return {"id": jid, "title": _limpio(x.get("title")), "company": _limpio(x.get("companyName")),
            "location": _limpio(x.get("location")),
            "posted": posted[:10] if re.match(r"\d{4}-\d{2}-\d{2}", posted) else "",
            "salary": _limpio(x.get("salary"), 120), "url": lj.VIEW_URL.format(id=jid)}


def _corrida_apify(store, params):
    """Resultados de Apify para una búsqueda (params de LinkedIn sin 'start').

    Lanza la corrida, o sigue esperando la que ya está en curso. Devuelve
    ("cache" | "apify", {"cards", "obtenida", "corrida"}) o ("esperar", segundos).
    """
    h = hashlib.sha1(json.dumps(params, sort_keys=True).encode("utf-8")).hexdigest()
    k_res, k_run = "ap:busq:" + h, "ap:corrida:" + h
    datos = _json(store.get(k_res))
    if datos and isinstance(datos.get("cards"), list):
        return "cache", datos
    marca = _json(store.get(k_run))
    if marca is None:
        if uso_apify(store)["corridas"] >= APIFY_TOPE_MES:
            raise TopeApify()
        if not store.set(k_run, json.dumps({"id": None}), ex=APIFY_MARCA_S, nx=True):
            return "esperar", 5
        entrada = {"keywords": params["keywords"], "location": params["location"], "limit": APIFY_LIMITE,
                   "urlParam": [{"key": k, "value": params[k]} for k in ("f_TPR", "f_WT", "sortBy") if k in params]}
        try:
            run = apify_http("POST", "/acts/{}/runs".format(APIFY_ACTOR),
                             {"waitForFinish": APIFY_ESPERA, "timeout": APIFY_TIMEOUT_S,
                              "maxItems": APIFY_LIMITE, "maxTotalChargeUsd": APIFY_MAX_USD}, entrada)
        except Exception:
            store.delete(k_run)
            raise
        _sumar_uso(store, corridas=1)
        run = ((run or {}).get("data") or {}) if isinstance(run, dict) else {}
        if not run.get("id"):
            store.delete(k_run)
            raise ErrorDeUso("Apify no devolvió la corrida.")
        store.set(k_run, json.dumps({"id": run["id"]}), ex=APIFY_MARCA_S)
    elif not marca.get("id"):
        return "esperar", 5        # otra llamada la está lanzando
    else:
        try:
            run = apify_http("GET", "/actor-runs/" + urllib.parse.quote(str(marca["id"]), safe=""),
                             {"waitForFinish": APIFY_ESPERA})
        except Exception:
            store.delete(k_run)
            raise
        run = ((run or {}).get("data") or {}) if isinstance(run, dict) else {}

    estado = run.get("status")
    if estado in ("READY", "RUNNING", "TIMING-OUT", "ABORTING"):
        return "esperar", 3
    store.delete(k_run)
    if estado not in ("SUCCEEDED", "TIMED-OUT"):
        raise ErrorDeUso("La corrida de Apify terminó en {}.".format(estado or "un estado desconocido"))
    items = apify_http("GET", "/datasets/{}/items".format(urllib.parse.quote(str(run.get("defaultDatasetId") or ""), safe="")),
                       {"format": "json", "clean": 1, "fields": APIFY_CAMPOS, "limit": APIFY_LIMITE})
    cards, vistos = [], set()
    for x in items if isinstance(items, list) else []:
        c = _card_apify(x)
        if c and c["id"] not in vistos:
            vistos.add(c["id"])
            cards.append(c)
    if estado == "TIMED-OUT" and not cards:
        raise ErrorDeUso("La corrida de Apify se agotó sin traer ofertas.")
    if params.get("sortBy") == "DD":
        # LinkedIn devuelve por relevancia aunque se pida sortBy=DD (pruebas del 2026-12-03, directo y vía
        # Apify). Aquí se ordenan por fecha para que "recientes" signifique eso, la más reciente primero.
        cards.sort(key=lambda c: c["posted"], reverse=True)
    datos = {"cards": cards, "obtenida": _iso(_now()), "corrida": run.get("id")}
    store.set(k_res, json.dumps(datos, ensure_ascii=False), ex=CACHE_BUSQUEDA_S)
    _sumar_uso(store, ofertas=len(cards))
    return "apify", datos


# ------------------------------------------------------------------- herramientas

def _texto(args, key, maxlen, requerido=False, defecto=""):
    v = args.get(key, defecto)
    if v is None:
        v = defecto
    if not isinstance(v, str):
        raise ErrorDeUso("'{}' debe ser texto.".format(key))
    v = " ".join(v.split())
    if requerido and not v:
        raise ErrorDeUso("Falta '{}'.".format(key))
    if len(v) > maxlen:
        raise ErrorDeUso("'{}' admite como máximo {} caracteres.".format(key, maxlen))
    return v


def _entero(args, key, lo, hi, defecto=None):
    v = args.get(key, defecto)
    if v is None:
        return None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or int(v) != v:
        raise ErrorDeUso("'{}' debe ser un entero.".format(key))
    v = int(v)
    if not lo <= v <= hi:
        raise ErrorDeUso("'{}' debe estar entre {} y {}.".format(key, lo, hi))
    return v


def _requiere(store):
    if store is None:
        raise ErrorDeUso("Falta la base de datos del conector (Upstash Redis). Sin ella no se puede "
                         "garantizar el ritmo anti-bloqueo, así que no se hace ninguna petición a LinkedIn.")


def tool_estado_linkedin(store, args):
    if store is None:
        return {"resultado": "sin_base_de_datos",
                "mensaje": "Falta conectar Upstash Redis al proyecto de Vercel."}
    return {"resultado": "ok", "linkedin": estado_publico(leer_estado(store)), "apify": estado_apify(store)}


def _respuesta(store, cards, origen, fuente, obtenida, consulta, dias, orden, excluir, hay_mas):
    kept, dropped = lj.apply_filters(cards, dias, excluir)
    cutoff = lj.cutoff_date(dias)
    llego_a_viejas = bool(cutoff) and orden == "recientes" and any(
        c.get("posted") and c["posted"][:10] < cutoff for c in cards)
    return {
        "resultado": "ok",
        "fuente": fuente,
        "origen": origen,
        "obtenida": obtenida,
        "consulta": consulta,
        "hay_mas": hay_mas and not llego_a_viejas and consulta["pagina"] < PAGINA_MAX,
        "ofertas": [{"id": c["id"], "puesto": c["title"], "empresa": c["company"],
                     "ubicacion": c["location"], "publicada": c["posted"], "salario": c.get("salary", ""),
                     "url": c["url"]} for c in kept],
        "descartadas": [{"id": c["id"], "puesto": c["title"], "empresa": c["company"],
                         "motivo": c["motivo"]} for c in dropped],
        "linkedin": estado_publico(leer_estado(store)),
        "apify": estado_apify(store),
    }


def _desde_apify(store, params, consulta, dias, orden, excluir, auto):
    base = {k: v for k, v in params.items() if k != "start"}
    try:
        res, val = _corrida_apify(store, base)
    except TopeApify:
        msg = "Apify llegó a su tope de {} corridas este mes.".format(APIFY_TOPE_MES)
        if not auto:
            raise ErrorDeUso(msg)
        out = _no_ok(store, "pausa", None)
        out["mensaje"] += " " + msg
        return out
    if res == "esperar":
        return {"resultado": "esperar", "fuente": "apify", "esperar_s": val,
                "mensaje": "Apify está trayendo las ofertas; vuelve a llamar en {} s.".format(val),
                "linkedin": estado_publico(leer_estado(store)), "apify": estado_apify(store)}
    todas, p = val["cards"], consulta["pagina"]
    return _respuesta(store, todas[p * lj.PAGE_SIZE:(p + 1) * lj.PAGE_SIZE], res, "apify", val["obtenida"],
                      consulta, dias, orden, excluir, len(todas) > (p + 1) * lj.PAGE_SIZE)


def tool_buscar_ofertas(store, args):
    _requiere(store)
    keywords = _texto(args, "palabras_clave", 800, requerido=True)
    location = _texto(args, "ubicacion", 80, defecto="Mexico")
    dias = _entero(args, "dias", 1, 30)
    pagina = _entero(args, "pagina", 0, PAGINA_MAX, defecto=0)
    orden = args.get("orden") or "recientes"
    if orden not in ("recientes", "relevantes"):
        raise ErrorDeUso("'orden' debe ser 'recientes' o 'relevantes'.")
    excluir = args.get("excluir_empresas") or []
    if not isinstance(excluir, list) or not all(isinstance(x, str) for x in excluir) or len(excluir) > 50:
        raise ErrorDeUso("'excluir_empresas' debe ser una lista de hasta 50 textos.")
    modalidad = args.get("modalidad") or []
    if not isinstance(modalidad, list) or not all(m in MODALIDAD for m in modalidad):
        raise ErrorDeUso("'modalidad' debe ser una lista con 'presencial', 'remoto' y/o 'hibrido'.")
    modalidad = [m for m in MODALIDAD if m in modalidad]   # sin repetidos y en orden fijo (misma caché)
    fuente = args.get("fuente") or "auto"
    if fuente not in ("auto", "linkedin", "apify"):
        raise ErrorDeUso("'fuente' debe ser 'auto', 'linkedin' o 'apify'.")
    if fuente == "apify" and not apify_token():
        raise ErrorDeUso("Apify no está configurado: falta APIFY_TOKEN en Vercel.")

    params = {"keywords": keywords, "location": location,
              "sortBy": "DD" if orden == "recientes" else "R"}
    if dias:
        params["f_TPR"] = "r{}".format(dias * 86400)
    if modalidad and len(modalidad) < len(MODALIDAD):
        params["f_WT"] = ",".join(MODALIDAD[m] for m in modalidad)
    params["start"] = str(pagina * lj.PAGE_SIZE)
    consulta = {"palabras_clave": keywords, "ubicacion": location, "dias": dias,
                "orden": orden, "modalidad": modalidad, "pagina": pagina}
    if fuente == "apify":
        return _desde_apify(store, params, consulta, dias, orden, excluir, auto=False)
    clave = "li:busq:" + hashlib.sha1(json.dumps(params, sort_keys=True).encode("utf-8")).hexdigest()

    origen, cards = "cache", None
    raw = store.get(clave)
    if raw:
        try:
            cache = json.loads(raw)
            cards, obtenida = cache["cards"], cache["obtenida"]
        except (ValueError, KeyError):
            cards = None
    if cards is None:
        # Plan B: con LinkedIn en pausa (o al pausarse ahora mismo), la búsqueda va por Apify.
        plan_b = fuente == "auto" and bool(apify_token())
        if plan_b and not estado_publico(leer_estado(store))["disponible"]:
            return _desde_apify(store, params, consulta, dias, orden, excluir, auto=True)
        res, val = peticion(store, lj.SEARCH_URL + "?" + urllib.parse.urlencode(params), "búsqueda")
        if res == "pausa" and plan_b:
            return _desde_apify(store, params, consulta, dias, orden, excluir, auto=True)
        if res in ("esperar", "pausa", "ocupado"):
            return _no_ok(store, res, val)
        if res == "http":
            raise ErrorDeUso("LinkedIn respondió HTTP {} a la búsqueda.".format(val))
        if res == "red":
            raise ErrorDeUso("No se pudo contactar a LinkedIn ({}).".format(val))
        cards, obtenida, origen = lj.parse_cards(val), _iso(_now()), "linkedin"
        store.set(clave, json.dumps({"cards": cards, "obtenida": obtenida}, ensure_ascii=False),
                  ex=CACHE_BUSQUEDA_S)

    return _respuesta(store, cards, origen, "linkedin", obtenida, consulta, dias, orden, excluir,
                      len(cards) >= lj.PAGE_SIZE)


def tool_ver_oferta(store, args):
    _requiere(store)
    ref = _texto(args, "id", 300, requerido=True)
    try:
        jid = lj.job_id_from(ref)
    except ValueError:
        raise ErrorDeUso("No encuentro un ID de oferta de LinkedIn en '{}'.".format(ref))
    refrescar = bool(args.get("refrescar"))
    clave = "li:oferta:" + jid

    if not refrescar:
        raw = store.get(clave)
        if raw:
            try:
                return {"resultado": "ok", "origen": "cache", "oferta": json.loads(raw),
                        "linkedin": estado_publico(leer_estado(store))}
            except ValueError:
                pass

    res, val = peticion(store, lj.DETAIL_URL.format(id=jid), "oferta")
    if res in ("esperar", "pausa", "ocupado"):
        return _no_ok(store, res, val)
    if res == "http" and val in (404, 410):
        oferta = {"id": jid, "estado": "no_disponible", "url": lj.VIEW_URL.format(id=jid),
                  "revisada": _iso(_now())}
        store.set(clave, json.dumps(oferta, ensure_ascii=False), ex=CACHE_OFERTA_S)
        return {"resultado": "ok", "origen": "linkedin", "oferta": oferta,
                "linkedin": estado_publico(leer_estado(store))}
    if res == "http":
        raise ErrorDeUso("LinkedIn respondió HTTP {} a la oferta {}.".format(val, jid))
    if res == "red":
        raise ErrorDeUso("No se pudo contactar a LinkedIn ({}).".format(val))

    job = lj.parse_detail(jid, val)
    oferta = {
        "id": jid, "puesto": job["title"], "empresa": job["company"], "ubicacion": job["location"],
        "publicada": job["posted"], "solicitudes": job["applicants"], "salario": job["salary"],
        "estado": job["status"], "criterios": job["criteria"], "url": job["url"],
        "descripcion": job["description"], "revisada": _iso(_now()),
    }
    store.set(clave, json.dumps(oferta, ensure_ascii=False), ex=CACHE_OFERTA_S)
    return {"resultado": "ok", "origen": "linkedin", "oferta": oferta,
            "linkedin": estado_publico(leer_estado(store))}


TOOLS = [
    {
        "name": "estado_linkedin",
        "title": "Estado de LinkedIn",
        "description": ("Estado del acceso público a LinkedIn desde el conector: si está disponible o en pausa "
                        "(y hasta cuándo), peticiones usadas hoy de 50 y segundos hasta la próxima petición "
                        "permitida. También dice si Apify (plan B de buscar_ofertas) está configurado y cuántas "
                        "corridas lleva este mes. No hace ninguna petición a LinkedIn ni a Apify."),
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "annotations": {"readOnlyHint": True, "openWorldHint": False},
        "fn": tool_estado_linkedin,
    },
    {
        "name": "buscar_ofertas",
        "title": "Buscar ofertas en LinkedIn",
        "description": ("Busca ofertas públicas de LinkedIn (sin iniciar sesión). Devuelve UNA página de hasta "
                        "10 ofertas y gasta como mucho 1 petición (0 si la página está en caché de 6 h). "
                        "Para más resultados, vuelve a llamar con pagina+1 mientras hay_mas sea true. "
                        "Si resultado es 'esperar' u 'ocupado', vuelve a llamar después de esperar_s segundos; "
                        "si es 'pausa', LinkedIn está en pausa y no hay que insistir. Plan B: si LinkedIn está "
                        "en pausa y Apify está configurado, la búsqueda corre en Apify (fuente 'apify', ofertas "
                        "de LinkedIn con su ID; la primera página puede responder 'esperar' mientras termina)."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "palabras_clave": {"type": "string", "description": "Puesto o palabras clave, p. ej. \"Senior Product Manager fintech\". Admite la sintaxis booleana de LinkedIn para juntar variantes del mismo término: (senior product manager) OR (sr pm). No juntes búsquedas distintas: LinkedIn ordena por relevancia y la primera tapa a las demás; haz una llamada por búsqueda."},
                "ubicacion": {"type": "string", "description": "País, ciudad o región. Por defecto \"Mexico\"."},
                "dias": {"type": "integer", "minimum": 1, "maximum": 30, "description": "Solo publicadas hace N días o menos."},
                "pagina": {"type": "integer", "minimum": 0, "maximum": PAGINA_MAX, "description": "Página, desde 0 (10 ofertas por página)."},
                "orden": {"type": "string", "enum": ["recientes", "relevantes"], "description": "Por defecto, recientes."},
                "excluir_empresas": {"type": "array", "items": {"type": "string"}, "description": "Empresas a omitir (sin mayúsculas ni acentos, por palabra completa)."},
                "modalidad": {"type": "array", "items": {"type": "string", "enum": ["presencial", "remoto", "hibrido"]},
                              "description": "Solo ofertas con estas modalidades (filtro de LinkedIn). Vacío = todas. El usuario descarta las presenciales: usa [\"remoto\", \"hibrido\"]."},
                "fuente": {"type": "string", "enum": ["auto", "linkedin", "apify"],
                           "description": "auto (por defecto): LinkedIn directo y Apify solo si LinkedIn está en pausa. linkedin: nunca Apify. apify: siempre Apify (cuesta crédito)."},
            },
            "required": ["palabras_clave"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "openWorldHint": True},
        "fn": tool_buscar_ofertas,
    },
    {
        "name": "ver_oferta",
        "title": "Ver una oferta de LinkedIn",
        "description": ("Detalle de una oferta pública de LinkedIn: puesto, empresa, solicitudes, criterios, "
                        "descripción en Markdown y estado (activa, cerrada o no_disponible). Gasta 1 petición "
                        "salvo que esté en caché (30 días). Con refrescar=true siempre la pide de nuevo: úsalo "
                        "para revisar si sigue vigente."),
        "inputSchema": {
            "type": "object",
            "properties": {
                "id": {"type": "string", "description": "ID de la oferta o su URL de LinkedIn."},
                "refrescar": {"type": "boolean", "description": "Ignorar la caché y pedirla de nuevo."},
            },
            "required": ["id"],
            "additionalProperties": False,
        },
        "annotations": {"readOnlyHint": True, "openWorldHint": True},
        "fn": tool_ver_oferta,
    },
]
TOOLS_BY_NAME = {t["name"]: t for t in TOOLS}


def llamar(nombre, args, store):
    """Ejecuta una herramienta. Devuelve (payload, es_error)."""
    tool = TOOLS_BY_NAME.get(nombre)
    if not tool:
        return {"error": "Herramienta desconocida: {}".format(nombre)}, True
    if args is not None and not isinstance(args, dict):
        return {"error": "Los argumentos deben ser un objeto."}, True
    try:
        return tool["fn"](store, args or {}), False
    except ErrorDeUso as e:
        return {"error": str(e)}, True
