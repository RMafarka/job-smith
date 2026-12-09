#!/usr/bin/env python3
"""Busca y descarga ofertas de trabajo públicas de LinkedIn, sin iniciar sesión.

Modo principal del proyecto. Usa los endpoints públicos "jobs-guest" que LinkedIn
sirve a visitantes no autenticados: sin cuenta, cookies ni credenciales.
Para lo que solo se ve con sesión, existe scripts/linkedin_session.py (opcional).

Prevención de bloqueos (medida 1):
  - Ritmo: 20–40 s entre peticiones, también entre ejecuciones distintas.
  - Presupuesto: 50 peticiones al día.
  - Caché: una búsqueda idéntica se reutiliza 6 h (--max-age); una oferta ya descargada
    no se vuelve a pedir (--refresh para forzarlo).
  - Búsqueda incremental (con --sort recent, el valor por defecto): se detiene en la
    primera página que contiene una oferta ya vista y completa la lista con la caché.

Cola ante bloqueos (medida 2):
  - 429: pausa de 3 h (6, 12 y 24 h si se repite) o lo que indique Retry-After.
  - 999: pausa de 24 h. Presupuesto agotado: pausa hasta las 00:05 del día siguiente.
  - Lo que no se pudo hacer queda en una cola en ofertas/.estado/; `resume` la procesa.
  - Código de salida 3 = trabajo pausado y en cola.

Motor HTTP (--engine, por defecto auto):
  scrapling  Fetcher de Scrapling (curl_cffi, huella TLS de Chrome). Requiere .venv/bin/python
  urllib     Solo librería estándar (funciona con el python3 del sistema, 3.9+).
  auto       Scrapling si está instalado; si no, urllib.

Filtros:
  --location            país, ciudad o región ("Mexico", "Ciudad de México", "Latinoamérica").
  --days N              publicadas hace N días o menos. Se pide a LinkedIn y se comprueba la fecha
                        de cada oferta. Alternativa: --posted day|week|month.
  --exclude-company X   omite empresas (se puede repetir). Las de ofertas/excluir-empresas.txt se
                        omiten siempre. Sin distinguir mayúsculas ni acentos y por palabra completa.
  Las ofertas descartadas no cuentan para --limit.

Uso:
  .venv/bin/python scripts/linkedin_jobs.py search --keywords "product manager" --location "Mexico" \
      [--remote remote,hybrid,onsite] [--days 15 | --posted day|week|month] [--level entry,mid-senior,...] \
      [--type full-time,...] [--exclude-company "Empresa"]... [--sort recent|relevant] [--limit 25] \
      [--max-age 6] [--full] [--out ofertas]
  .venv/bin/python scripts/linkedin_jobs.py fetch <id|url> [<id|url> ...] [--refresh] [--out ofertas]
  .venv/bin/python scripts/linkedin_jobs.py status
  .venv/bin/python scripts/linkedin_jobs.py resume [--wait]
"""

import argparse
import html
import json
import os
import random
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from datetime import time as dtime
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEBUG_DIR = ROOT / ".secrets" / "debug"
STATE_DIR_DEFAULT = ROOT / "ofertas" / ".estado"
EXCLUDE_FILE = ROOT / "ofertas" / "excluir-empresas.txt"

SEARCH_URL = "https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search"
DETAIL_URL = "https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{id}"
VIEW_URL = "https://www.linkedin.com/jobs/view/{id}"
USER_AGENT = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
PAGE_SIZE = 10
HARD_LIMIT = 100              # resultados máximos por búsqueda

PACE = (20.0, 40.0)           # segundos entre peticiones
DAILY_BUDGET = 50             # peticiones por día
SEARCH_TTL_HOURS = 6.0        # caché de búsquedas
PAUSES_429 = (3 * 3600, 6 * 3600, 12 * 3600, 24 * 3600)
PAUSE_999 = 24 * 3600
MAX_SAVED_SEARCHES = 50
EXIT_PAUSED = 3

REMOTE = {"onsite": "1", "remote": "2", "hybrid": "3"}
POSTED = {"day": "r86400", "week": "r604800", "month": "r2592000"}
LEVEL = {"internship": "1", "entry": "2", "associate": "3",
         "mid-senior": "4", "director": "5", "executive": "6"}
JOB_TYPE = {"full-time": "F", "part-time": "P", "contract": "C", "temporary": "T", "internship": "I"}
SORT = {"recent": "DD", "relevant": "R"}

ENGINE = "urllib"  # se fija en main()
ACCEPT_LANGUAGE = "es-ES,es;q=0.9,en;q=0.8"

# Reloj inyectable (las pruebas lo sustituyen).
_now = time.time
_sleep = time.sleep


def state_dir():
    return Path(os.environ.get("LINKEDIN_JOBS_STATE", str(STATE_DIR_DEFAULT)))


def fmt_ts(ts):
    return datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")


# --------------------------------------------------------------------------- HTTP

class HTTPStatusError(Exception):
    def __init__(self, code, retry_after=None):
        super().__init__("HTTP {}".format(code))
        self.code = code
        self.retry_after = retry_after


def parse_retry_after(value):
    """Segundos de Retry-After (solo formato numérico), acotados a [60 s, 48 h]."""
    try:
        seconds = int(str(value).strip())
    except (TypeError, ValueError):
        return None
    return max(60, min(seconds, 48 * 3600))


def resolve_engine(choice):
    if choice == "urllib":
        return "urllib"
    try:
        import logging
        from scrapling.fetchers import Fetcher  # noqa: F401
        logging.getLogger("scrapling").setLevel(logging.WARNING)
        return "scrapling"
    except ImportError:
        if choice == "scrapling":
            sys.exit("Scrapling no está disponible en este Python. Usa .venv/bin/python o --engine urllib.")
        return "urllib"


def _get_urllib(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Language": ACCEPT_LANGUAGE})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        raise HTTPStatusError(e.code, parse_retry_after(e.headers.get("Retry-After") if e.headers else None))


def _get_scrapling(url):
    from scrapling.fetchers import Fetcher
    # retries=1: sin reintentos internos; el ritmo lo controla este script.
    page = Fetcher.get(url, impersonate="chrome", timeout=20, retries=1,
                       headers={"Accept-Language": ACCEPT_LANGUAGE})
    if page.status >= 400:
        headers = getattr(page, "headers", None) or {}
        retry = headers.get("retry-after") or headers.get("Retry-After")
        raise HTTPStatusError(page.status, parse_retry_after(retry))
    return page.body.decode("utf-8", errors="replace")


def http_get(url):
    return _get_scrapling(url) if ENGINE == "scrapling" else _get_urllib(url)


# ------------------------------------------------------------- estado, ritmo y cola

class Paused(Exception):
    def __init__(self, until, reason):
        super().__init__(reason)
        self.until = until
        self.reason = reason


class State:
    """Estado persistente en ofertas/.estado/estado.json: ritmo, presupuesto, pausa, cola y caché."""

    def __init__(self):
        self.path = state_dir() / "estado.json"
        data = {}
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
            except ValueError:
                data = {}
        self.next_allowed_at = float(data.get("next_allowed_at", 0.0))
        self.day = data.get("day", "")
        self.used = int(data.get("used", 0))
        self.blocked_until = float(data.get("blocked_until", 0.0))
        self.block_reason = data.get("block_reason", "")
        self.strikes = int(data.get("strikes", 0))
        self.queue = data.get("queue", [])
        self.searches = data.get("searches", {})
        self.roll_day()

    def roll_day(self):
        today = date.fromtimestamp(_now()).isoformat()
        if self.day != today:
            self.day, self.used = today, 0

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if len(self.searches) > MAX_SAVED_SEARCHES:
            newest = sorted(self.searches.items(), key=lambda kv: kv[1].get("fetched_at", 0), reverse=True)
            self.searches = dict(newest[:MAX_SAVED_SEARCHES])
        data = {"next_allowed_at": self.next_allowed_at, "day": self.day, "used": self.used,
                "blocked_until": self.blocked_until, "block_reason": self.block_reason,
                "strikes": self.strikes, "queue": self.queue, "searches": self.searches}
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)

    def paused(self):
        return self.blocked_until > _now()

    def block(self, seconds, reason):
        self.blocked_until = _now() + seconds
        self.block_reason = reason

    def enqueue(self, task):
        """Añade la tarea o, si ya está en cola, la actualiza en su sitio (con el progreso más reciente)."""
        key = task_key(task)
        for i, t in enumerate(self.queue):
            if task_key(t) == key:
                self.queue[i] = task
                return
        self.queue.append(task)

    def find_task(self, key):
        return next((t for t in self.queue if task_key(t) == key), None)

    def drop_task(self, key):
        self.queue = [t for t in self.queue if task_key(t) != key]


def query_key(params):
    return json.dumps(params, sort_keys=True, ensure_ascii=False)


def task_key(task):
    if task["type"] == "fetch":
        return "fetch:" + task["id"]
    return "search:" + query_key(task["params"])


def describe_task(task):
    if task["type"] == "fetch":
        return "detalle de la oferta {}".format(task["id"])
    p = task["params"]
    text = 'búsqueda "{}" · {} · límite {}'.format(p.get("keywords", ""), p.get("location") or "sin ubicación",
                                                   task.get("limit", 25))
    if task.get("partial"):
        text += " · sigue en la página {} con {} ofertas ya obtenidas".format(
            int(task.get("start", 0)) // PAGE_SIZE + 1, len(task["partial"]))
    return text


def request(state, url):
    """Una petición a LinkedIn respetando pausa, presupuesto y ritmo. Lanza Paused si no se puede."""
    state.roll_day()
    if state.paused():
        raise Paused(state.blocked_until, state.block_reason)
    if state.used >= DAILY_BUDGET:
        tomorrow = datetime.combine(date.fromtimestamp(_now()) + timedelta(days=1), dtime(0, 5)).timestamp()
        state.blocked_until = tomorrow
        state.block_reason = "presupuesto diario agotado ({} peticiones)".format(DAILY_BUDGET)
        state.save()
        raise Paused(state.blocked_until, state.block_reason)
    wait = state.next_allowed_at - _now()
    if wait > 0:
        print("  ritmo: espero {:.0f} s".format(wait), file=sys.stderr)
        _sleep(wait)
    state.used += 1
    state.next_allowed_at = _now() + random.uniform(*PACE)
    state.save()
    try:
        body = http_get(url)
    except HTTPStatusError as e:
        if e.code == 429:
            pause = e.retry_after or PAUSES_429[min(state.strikes, len(PAUSES_429) - 1)]
            state.strikes += 1
            state.block(pause, "429 (límite de peticiones de LinkedIn)")
        elif e.code == 999:
            state.strikes += 1
            state.block(PAUSE_999, "999 (LinkedIn rechaza el acceso automatizado)")
        else:
            state.save()
            raise
        state.save()
        raise Paused(state.blocked_until, state.block_reason)
    state.strikes = 0
    state.save()
    return body


def report_pause(pause, state):
    print("\nLinkedIn en pausa hasta {} — {}.".format(fmt_ts(pause.until), pause.reason), file=sys.stderr)
    print("{} tarea(s) en cola. Reanuda con: .venv/bin/python scripts/linkedin_jobs.py resume [--wait]"
          .format(len(state.queue)), file=sys.stderr)


@contextmanager
def run_lock():
    import fcntl
    d = state_dir()
    d.mkdir(parents=True, exist_ok=True)
    fh = open(d / ".lock", "w")
    try:
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        fh.close()
        sys.exit("Hay otra ejecución de linkedin_jobs.py en curso; espera a que termine.")
    try:
        yield
    finally:
        fcntl.flock(fh, fcntl.LOCK_UN)
        fh.close()


# ------------------------------------------------------------------------ helpers

def strip_tags(fragment):
    text = re.sub(r"<[^>]+>", " ", fragment)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def first(pattern, text, flags=re.S):
    m = re.search(pattern, text, flags)
    return strip_tags(m.group(1)) if m else ""


def slugify(text, maxlen=50):
    text = re.sub(r"[^\w\s-]", "", text.lower(), flags=re.U)
    return re.sub(r"[\s_-]+", "-", text).strip("-")[:maxlen] or "oferta"


def job_id_from(value):
    m = re.search(r"(\d{8,})", value)
    if not m:
        raise ValueError("No encuentro un ID de oferta en: {}".format(value))
    return m.group(1)


def save_debug(page_html, tag):
    """Guarda el HTML recibido cuando el parser no encuentra nada (para ajustar selectores)."""
    DEBUG_DIR.mkdir(parents=True, exist_ok=True)
    os.chmod(DEBUG_DIR.parent, 0o700)
    gi = DEBUG_DIR.parent / ".gitignore"
    if not gi.exists():
        gi.write_text("*\n")
    path = DEBUG_DIR / "{}-publico-{}.html".format(datetime.now().strftime("%Y%m%d-%H%M%S"), tag)
    path.write_text(page_html, encoding="utf-8")
    return path


class DescriptionToMarkdown(HTMLParser):
    """Convierte el HTML de la descripción a Markdown simple.

    Las negritas y cursivas se escriben solo alrededor de texto real: si el HTML
    mete saltos de línea dentro de <strong>, la marca se cierra antes del salto y
    se reabre después, para no dejar '**' colgando entre párrafos.
    """

    MARKS = {"strong": "**", "b": "**", "em": "_", "i": "_"}
    BREAKS = {"p", "div", "section", "br", "ul", "ol", "li", "h1", "h2", "h3", "h4"}

    def __init__(self):
        super().__init__()
        self.out = []
        self.list_depth = 0
        self.wanted = []   # marcas abiertas en el HTML
        self.emitted = []  # marcas ya escritas en la línea actual

    def _close_marks(self):
        if not self.emitted:
            return
        trailing = ""
        while self.out and not self.out[-1].strip():
            trailing = self.out.pop() + trailing
        if self.out:
            stripped = self.out[-1].rstrip()
            trailing = self.out[-1][len(stripped):] + trailing
            self.out[-1] = stripped
        self.out.extend(reversed(self.emitted))
        self.emitted = []
        if trailing:
            self.out.append(trailing)

    def _open_marks(self):
        for mark in self.wanted[len(self.emitted):]:
            self.out.append(mark)
            self.emitted.append(mark)

    def handle_starttag(self, tag, attrs):
        if tag in self.MARKS:
            self.wanted.append(self.MARKS[tag])
            return
        if tag in self.BREAKS:
            self._close_marks()
        if tag in ("p", "div", "section"):
            self.out.append("\n\n")
        elif tag == "br":
            self.out.append("\n")
        elif tag in ("ul", "ol"):
            self.list_depth += 1
            self.out.append("\n")
        elif tag == "li":
            self.out.append("\n" + "  " * (self.list_depth - 1) + "- ")
        elif tag in ("h1", "h2", "h3", "h4"):
            self.out.append("\n\n### ")

    def handle_endtag(self, tag):
        if tag in self.MARKS:
            mark = self.MARKS[tag]
            if mark in self.wanted:
                self._close_marks()
                del self.wanted[len(self.wanted) - 1 - self.wanted[::-1].index(mark)]
            return
        if tag in self.BREAKS:
            self._close_marks()
        if tag in ("ul", "ol"):
            self.list_depth = max(0, self.list_depth - 1)
            self.out.append("\n")
        elif tag in ("p", "h1", "h2", "h3", "h4"):
            self.out.append("\n")

    def handle_data(self, data):
        text = re.sub(r"[ \t\r\n]+", " ", data)
        if text.strip() and len(self.emitted) < len(self.wanted):
            if text.startswith(" "):
                self.out.append(" ")
                text = text.lstrip()
            self._open_marks()
        self.out.append(text)

    def markdown(self):
        self._close_marks()
        text = "".join(self.out)
        text = re.sub(r"[ \t]+\n", "\n", text)
        text = re.sub(r"\n[ \t]+(?![ \t]*- )", "\n", text)   # quita sangrías salvo en listas
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()


# ------------------------------------------------------------------------- search

def parse_cards(page_html):
    jobs = []
    for chunk in page_html.split("<li>")[1:]:
        m = re.search(r"urn:li:jobPosting:(\d+)", chunk)
        if not m:
            continue
        jid = m.group(1)
        date_m = re.search(r'<time[^>]*datetime="([^"]+)"', chunk)
        jobs.append({
            "id": jid,
            "title": first(r'class="base-search-card__title"[^>]*>(.*?)</h3>', chunk),
            "company": first(r'class="base-search-card__subtitle"[^>]*>(.*?)</h4>', chunk),
            "location": first(r'class="job-search-card__location"[^>]*>(.*?)</span>', chunk),
            "posted": date_m.group(1) if date_m else "",
            "salary": first(r'class="job-search-card__salary-info"[^>]*>(.*?)</span>', chunk),
            "url": VIEW_URL.format(id=jid),
        })
    return jobs


def norm_text(text):
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", text).strip().casefold()


def load_exclusions(extra=()):
    """Empresas del archivo permanente más las de --exclude-company."""
    terms = []
    if EXCLUDE_FILE.exists():
        for line in EXCLUDE_FILE.read_text(encoding="utf-8").splitlines():
            line = line.split("#", 1)[0].strip()
            if line:
                terms.append(line)
    terms += [t.strip() for t in (extra or []) if t and t.strip()]
    return list(dict.fromkeys(terms))


def company_excluded(company, terms):
    """Devuelve el término que excluye a la empresa (por palabra completa), o None."""
    name = norm_text(company)
    for term in terms:
        if re.search(r"(?<!\w)" + re.escape(norm_text(term)) + r"(?!\w)", name):
            return term
    return None


def cutoff_date(days):
    return (date.fromtimestamp(_now()) - timedelta(days=days)).isoformat() if days else None


def apply_filters(results, days, terms):
    """Separa las ofertas que pasan los filtros de las descartadas (con motivo)."""
    cutoff = cutoff_date(days)
    kept, dropped = [], []
    for r in results:
        term = company_excluded(r.get("company", ""), terms) if terms else None
        if term:
            dropped.append(dict(r, motivo="empresa excluida ({})".format(term)))
        elif cutoff and r.get("posted") and r["posted"][:10] < cutoff:
            dropped.append(dict(r, motivo="publicada hace más de {} días".format(days)))
        else:
            kept.append(r)
    return kept, dropped


def build_params(args):
    params = {"keywords": args.keywords, "location": args.location or ""}
    if args.remote:
        params["f_WT"] = ",".join(REMOTE[x] for x in args.remote.split(","))
    if getattr(args, "days", None):
        params["f_TPR"] = "r{}".format(int(args.days) * 86400)
    elif args.posted:
        params["f_TPR"] = POSTED[args.posted]
    if args.level:
        params["f_E"] = ",".join(LEVEL[x] for x in args.level.split(","))
    if args.type:
        params["f_JT"] = ",".join(JOB_TYPE[x] for x in args.type.split(","))
    if args.sort:
        params["sortBy"] = SORT[args.sort]
    return params


def write_search(out, params, results, origin, complete, dropped=(), filters=None):
    out.mkdir(parents=True, exist_ok=True)
    path = out / "search-{}-{}.json".format(datetime.now().strftime("%Y%m%d-%H%M"),
                                           slugify(params.get("keywords", ""), 30))
    new_count = sum(1 for r in results if r.get("new"))
    path.write_text(json.dumps({
        "mode": "publico",
        "origin": origin,
        "complete": complete,
        "query": params,
        "filters": filters or {},
        "fetched_at": datetime.now().isoformat(timespec="seconds"),
        "new_count": new_count,
        "results": results,
        "excluded": [{k: r.get(k) for k in ("id", "title", "company", "posted", "motivo")} for r in dropped],
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    label = {"linkedin": "LinkedIn", "cache": "caché", "parcial": "parcial (en pausa)"}[origin]
    print("{} ofertas ({} nuevas, origen: {}) -> {}".format(len(results), new_count, label, path))
    if dropped:
        reasons = {}
        for r in dropped:
            reasons[r["motivo"]] = reasons.get(r["motivo"], 0) + 1
        print("Descartadas por filtros: {} ({})".format(
            len(dropped), "; ".join("{}: {}".format(k, v) for k, v in reasons.items())))
    print()
    for i, j in enumerate(results, 1):
        print("{:>3}. [{}] {} | {} | {} | {}{}".format(i, j["id"], j["title"], j["company"], j["location"],
                                                     j["posted"], " · nueva" if j.get("new") else ""))
        print("       {}".format(j.get("url") or VIEW_URL.format(id=j["id"])))
    return path


def run_search(state, params, limit, out, max_age_hours, full, days=None, exclude=()):
    """Busca con caché, búsqueda incremental y filtros locales (antigüedad y empresas).

    La caché guarda la lista sin filtrar; los filtros se aplican al mostrar, así que
    cambiar las exclusiones no obliga a volver a pedir nada a LinkedIn.

    Si una búsqueda idéntica quedó a medias en la cola (por una pausa), se continúa
    desde la página donde se cortó con lo ya obtenido, en lugar de empezar de cero.
    """
    limit = min(limit, HARD_LIMIT)
    terms = load_exclusions(exclude)
    filters = {"days": days, "exclude_companies": terms}
    key = query_key(params)
    tkey = "search:" + key
    cached = state.searches.get(key)
    queued = state.find_task(tkey)
    progress = queued if queued and queued.get("partial") is not None else None

    if not progress and cached and max_age_hours > 0 and _now() - cached["fetched_at"] < max_age_hours * 3600:
        kept, dropped = apply_filters([dict(r, new=False) for r in cached["results"]], days, terms)
        write_search(out, params, kept[:limit], "cache", True, dropped, filters)
        return 0

    known = set(r["id"] for r in cached["results"]) if cached else set()
    incremental = params.get("sortBy") == "DD" and bool(known) and not full
    by_date = params.get("sortBy") == "DD"
    cutoff = cutoff_date(days)
    fetched, seen, start, pause = [], set(), 0, None
    if progress:
        fetched = [dict(c) for c in progress["partial"]]
        seen = set(c["id"] for c in fetched)
        start = int(progress.get("start", 0))
        incremental = bool(progress.get("incremental", incremental))
        print("  reanudo la búsqueda desde la página {} ({} ofertas ya obtenidas).".format(
            start // PAGE_SIZE + 1, len(fetched)), file=sys.stderr)
    try:
        while len(apply_filters(fetched, days, terms)[0]) < limit:
            page = request(state, SEARCH_URL + "?" + urllib.parse.urlencode(dict(params, start=str(start))))
            cards = parse_cards(page)
            if not cards:
                if start == 0 and "jobPosting" in page:
                    p = save_debug(page, "search")
                    print("  Hay ofertas en la respuesta pero el parser no las reconoce. HTML: {}".format(p),
                          file=sys.stderr)
                break
            hit_known = False
            hit_old = False
            for c in cards:
                if c["id"] in seen:
                    continue
                seen.add(c["id"])
                is_known = c["id"] in known
                hit_known = hit_known or is_known
                if cutoff and c.get("posted") and c["posted"][:10] < cutoff:
                    hit_old = True
                if incremental and is_known:
                    continue
                c["new"] = not is_known
                fetched.append(c)
            if incremental and hit_known:
                print("  incremental: la página {} ya contiene ofertas vistas; no pido más.".format(start // PAGE_SIZE + 1),
                      file=sys.stderr)
                break
            if by_date and hit_old:
                print("  antigüedad: la página {} ya llega a ofertas de más de {} días; no pido más."
                      .format(start // PAGE_SIZE + 1, days), file=sys.stderr)
                break
            start += PAGE_SIZE
            if start >= HARD_LIMIT * 2:   # tope de páginas aunque los filtros descarten mucho
                break
    except Paused as p:
        pause = p

    fetched_ids = set(c["id"] for c in fetched)
    previous = [dict(r, new=False) for r in (cached["results"] if cached else []) if r["id"] not in fetched_ids]
    merged = fetched + previous if (incremental or pause) else fetched
    kept, dropped = apply_filters(merged, days, terms)
    results = kept[:limit]

    if pause:
        # Guarda desde qué página seguir y lo ya obtenido, para no repetir peticiones al reanudar.
        state.enqueue({"type": "search", "params": params, "limit": limit, "out": str(out),
                       "days": days, "exclude": list(exclude or []),
                       "start": start, "partial": fetched, "incremental": incremental})
        state.save()
        write_search(out, params, results, "parcial", False, dropped, filters)
        report_pause(pause, state)
        return EXIT_PAUSED

    state.drop_task(tkey)
    state.searches[key] = {"fetched_at": _now(), "results": [dict(r, new=False) for r in merged[:HARD_LIMIT * 2]]}
    state.save()
    write_search(out, params, results, "linkedin", True, dropped, filters)
    return 0


# -------------------------------------------------------------------------- fetch

def parse_detail(jid, page_html):
    criteria = {}
    for item in re.findall(r'<li class="description__job-criteria-item">(.*?)</li>', page_html, re.S):
        k = first(r'description__job-criteria-subheader[^>]*>(.*?)</h3>', item)
        v = first(r'description__job-criteria-text[^>]*>(.*?)</span>', item)
        if k:
            criteria[k] = v

    desc_html = ""
    m = re.search(r'class="show-more-less-html__markup[^"]*"[^>]*>(.*?)</div>\s*(?:<button|</section>)',
                  page_html, re.S)
    if m:
        desc_html = m.group(1)
    parser = DescriptionToMarkdown()
    parser.feed(desc_html)

    closed = bool(re.search(r"closed-job|no longer accepting|ya no se aceptan", page_html, re.I))
    return {
        "id": jid,
        "title": first(r'class="top-card-layout__title[^"]*"[^>]*>(.*?)</h2>', page_html),
        "company": first(r'class="topcard__org-name-link[^"]*"[^>]*>(.*?)</a>', page_html),
        "location": first(r'class="topcard__flavor topcard__flavor--bullet"[^>]*>(.*?)</span>', page_html),
        "posted": first(r'class="posted-time-ago__text[^"]*"[^>]*>(.*?)</span>', page_html),
        "applicants": first(r'class="num-applicants__caption[^"]*"[^>]*>(.*?)</(?:span|figcaption)>', page_html),
        "salary": first(r'class="salary compensation__salary"[^>]*>(.*?)</div>', page_html),
        "status": "cerrada" if closed else "activa",
        "criteria": criteria,
        "url": VIEW_URL.format(id=jid),
        "description": parser.markdown(),
    }


def to_markdown(job):
    def q(v):
        return json.dumps(v, ensure_ascii=False)
    fm = ["---"]
    for k in ("id", "title", "company", "location", "posted", "applicants", "salary", "status", "url"):
        if job.get(k):
            fm.append("{}: {}".format(k, q(job[k])))
    if job["criteria"]:
        fm.append("criteria:")
        for k, v in job["criteria"].items():
            fm.append("  {}: {}".format(q(k), q(v)))
    fm.append("source: {}".format(q("linkedin-publico")))
    fm.append("fetched_at: {}".format(q(datetime.now().isoformat(timespec="seconds"))))
    fm.append("---")
    return "\n".join(fm) + "\n\n# {} — {}\n\nPostular en LinkedIn: {}\n\n{}\n".format(
        job["title"], job["company"], job["url"], job["description"])


def run_fetch(state, ids, out, refresh):
    out.mkdir(parents=True, exist_ok=True)
    pending = list(dict.fromkeys(ids))
    for jid in list(pending):
        cached = sorted(out.glob("{}-*.md".format(jid)))
        if cached and not refresh:
            print("[{}] en caché -> {}".format(jid, cached[0]))
            print("       {}".format(VIEW_URL.format(id=jid)))
            state.drop_task("fetch:" + jid)
            pending.remove(jid)
            continue
        try:
            page = request(state, DETAIL_URL.format(id=jid))
        except Paused as p:
            for rest in pending:
                state.enqueue({"type": "fetch", "id": rest, "out": str(out)})
            state.save()
            report_pause(p, state)
            return EXIT_PAUSED
        except HTTPStatusError as e:
            print("[{}] HTTP {} — omitida".format(jid, e.code), file=sys.stderr)
            state.drop_task("fetch:" + jid)
            state.save()
            pending.remove(jid)
            continue
        job = parse_detail(jid, page)
        if not job["description"]:
            p = save_debug(page, "fetch-{}".format(jid))
            print("[{}] Sin descripción (¿oferta cerrada o cambió el HTML?). HTML: {}".format(jid, p), file=sys.stderr)
        path = out / "{}-{}.md".format(jid, slugify(job["company"] + " " + job["title"]))
        path.write_text(to_markdown(job), encoding="utf-8")
        print("[{}] {} | {} | {} -> {}".format(jid, job["title"], job["company"], job["status"], path))
        print("       {}".format(job["url"]))
        term = company_excluded(job["company"], load_exclusions())
        if term:
            print("[{}] Aviso: {} está en ofertas/excluir-empresas.txt ({}).".format(jid, job["company"], term),
                  file=sys.stderr)
        state.drop_task("fetch:" + jid)
        state.save()
        pending.remove(jid)
    return 0


# ------------------------------------------------------------------------ comandos

def cmd_search(args):
    with run_lock():
        return run_search(State(), build_params(args), args.limit, Path(args.out), args.max_age, args.full,
                          args.days, args.exclude_company)


def cmd_fetch(args):
    with run_lock():
        return run_fetch(State(), [job_id_from(x) for x in args.jobs], Path(args.out), args.refresh)


def cmd_status(args):
    s = State()
    if s.paused():
        print("LinkedIn público: EN PAUSA hasta {} — {}".format(fmt_ts(s.blocked_until), s.block_reason))
    else:
        print("LinkedIn público: disponible")
    print("Peticiones hoy: {}/{}".format(s.used, DAILY_BUDGET))
    wait = s.next_allowed_at - _now()
    if s.paused():
        print("Próxima petición permitida: al terminar la pausa ({})".format(fmt_ts(s.blocked_until)))
    else:
        print("Próxima petición permitida: {}".format("ya" if wait <= 0 else "en {:.0f} s".format(wait)))
    print("Cola: {} tarea(s)".format(len(s.queue)))
    for t in s.queue:
        print("  - " + describe_task(t))
    print("Búsquedas en caché: {}".format(len(s.searches)))
    terms = load_exclusions()
    print("Empresas excluidas siempre ({}): {}".format(EXCLUDE_FILE.name, ", ".join(terms) if terms else "ninguna"))
    return 0


def cmd_resume(args):
    with run_lock():
        state = State()
        waits = 0
        while state.queue:
            if state.paused():
                if not args.wait:
                    print("LinkedIn en pausa hasta {} — {}. {} tarea(s) en cola.".format(
                        fmt_ts(state.blocked_until), state.block_reason, len(state.queue)))
                    print("Usa `resume --wait` para esperar y reanudar sola.")
                    return EXIT_PAUSED
                if waits >= 3:
                    print("La pausa se repitió 3 veces; me detengo. {} tarea(s) en cola.".format(len(state.queue)))
                    return EXIT_PAUSED
                wait = state.blocked_until - _now() + random.uniform(60, 300)
                print("LinkedIn en pausa hasta {}; espero {:.0f} min y reanudo.".format(
                    fmt_ts(state.blocked_until), wait / 60))
                _sleep(wait)
                waits += 1
                state = State()
                continue
            # La tarea se queda en la cola mientras se procesa: si vuelve a haber pausa,
            # se actualiza en su sitio con el progreso; si termina, la propia tarea se borra.
            task = state.queue[0]
            print("\n== {}".format(describe_task(task)))
            if task["type"] == "fetch":
                run_fetch(state, [task["id"]], Path(task["out"]), False)
            else:
                run_search(state, task["params"], task.get("limit", 25), Path(task["out"]), 0, False,
                           task.get("days"), task.get("exclude", []))
            state = State()
            if state.queue and task_key(state.queue[0]) == task_key(task) and not state.paused():
                state.queue.pop(0)   # salvaguarda: una tarea que ni terminó ni pausó no se repite en bucle
                state.save()
        print("\nCola vacía.")
        return 0


# --------------------------------------------------------------------------- main

def main(argv=None):
    global ENGINE
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--engine", choices=["auto", "scrapling", "urllib"], default="auto")

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("search", help="Buscar ofertas", parents=[common])
    s.add_argument("--keywords", required=True)
    s.add_argument("--location", default="")
    s.add_argument("--remote", help="onsite,remote,hybrid (separados por coma)")
    age = s.add_mutually_exclusive_group()
    age.add_argument("--days", type=int, help="publicadas hace N días o menos (p. ej. 15)")
    age.add_argument("--posted", choices=list(POSTED))
    s.add_argument("--level", help=",".join(LEVEL))
    s.add_argument("--type", help=",".join(JOB_TYPE))
    s.add_argument("--exclude-company", action="append", default=[], metavar="EMPRESA",
                   help="omitir esta empresa (repetible); se suma a ofertas/excluir-empresas.txt")
    s.add_argument("--sort", choices=list(SORT), default="recent",
                   help="recent (por defecto; permite búsqueda incremental) o relevant")
    s.add_argument("--limit", type=int, default=25)
    s.add_argument("--max-age", type=float, default=SEARCH_TTL_HOURS,
                   help="horas que vale la caché de una búsqueda idéntica (0 = no usarla)")
    s.add_argument("--full", action="store_true", help="sin búsqueda incremental")
    s.add_argument("--out", default=str(ROOT / "ofertas"))
    s.set_defaults(func=cmd_search)

    f = sub.add_parser("fetch", help="Descargar el detalle de ofertas", parents=[common])
    f.add_argument("jobs", nargs="+", help="ID o URL de la oferta")
    f.add_argument("--refresh", action="store_true", help="volver a descargar aunque esté en caché")
    f.add_argument("--out", default=str(ROOT / "ofertas"))
    f.set_defaults(func=cmd_fetch)

    st = sub.add_parser("status", help="Pausa, presupuesto, ritmo y cola")
    st.set_defaults(func=cmd_status)

    r = sub.add_parser("resume", help="Procesar la cola pendiente", parents=[common])
    r.add_argument("--wait", action="store_true", help="si hay pausa, esperar a que termine y seguir")
    r.set_defaults(func=cmd_resume)

    args = ap.parse_args(argv)
    if getattr(args, "days", None) is not None and not 1 <= args.days <= 365:
        ap.error("--days debe estar entre 1 y 365")
    if hasattr(args, "engine"):
        ENGINE = resolve_engine(args.engine)
        print("motor: {}".format(ENGINE), file=sys.stderr)
    try:
        return args.func(args)
    except (KeyError, ValueError) as e:
        ap.error(str(e))


if __name__ == "__main__":
    sys.exit(main())
