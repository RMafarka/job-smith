"""Prueba que el tablero reconozca la misma vacante publicada con otro id (2026-12-07).

LinkedIn le da un id nuevo al mismo puesto en otra ciudad (Viajalia), con otra razón social
(Holdvex = Vexa) o a la copia en LinkedIn de una oferta que entró por fuera (Bancosur vía Grupo Sur).
Comprueba:
- «Por día» oculta esas copias entre las «repetidas» y dice de qué vacante son copia;
- «Buscar hoy» no las guarda como candidatas: van a `repetidas` con `igualA`;
- el contador de «por revisar» no las cuenta.

Uso: .venv/bin/python tests/tablero/probar_repetidas.py [tablero.html] [carpeta-capturas]
Falla (código 1) si la página tiene errores de JavaScript o si algo de lo comprobado no se cumple."""
import json
import os
import sys
import tempfile
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = sys.argv[1] if len(sys.argv) > 1 else os.path.normpath(os.path.join(HERE, "..", "..", "tablero", "postulaciones.html"))
SHOTS = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("CAPTURAS") or tempfile.mkdtemp(prefix="tablero-capturas-")

# Reutiliza el simulador de probar_tablero.py con datos parecidos a los reales del 2 al 7 de diciembre.
src = open(os.path.join(HERE, "probar_tablero.py"), encoding="utf-8").read()
MOCK = src.split('MOCK = r"""', 1)[1].split('"""', 1)[0]
ANTES = ('resultados:[{id:"1111111111", puesto:"Old", empresa:"X", fit:"bajo"}], decisiones:{}}')
DESPUES = (
    'resultados:[{id:"1111111111", puesto:"Old", empresa:"X", fit:"bajo"},'
    ' {id:"9503935743", puesto:"Principal Product Manager, Reservas API", empresa:"Viajalia", ubicacion:"Monterrey", fit:"medio"},'
    ' {id:"9114587274", puesto:"Product Manager II - Operaciones de Riesgo", empresa:"Holdvex", fit:"alto"}],'
    ' decisiones:{"9503935743":"descartada", "9114587274":"descartada"}},\n'
    '      "20261207-1130-lead": {id:"20261207-1130-lead", fecha:"2026-12-07", hora:"11:30", filtroId:"lead", consulta:{keywords:"product lead", location:"Mexico", days:15}, completa:true,'
    ' resultados:[{id:"9161964180", puesto:"Bancosur PM - Canales Digitales", empresa:"Bancosur", fit:"alto"},'
    ' {id:"9637393118", puesto:"Senior Business Analyst", empresa:"Auditek", fit:"bajo"},'
    ' {id:"9866775158", puesto:"Senior Business Analyst", empresa:"Auditek", fit:"bajo"},'
    ' {id:"9090760091", puesto:"Sr PM, Devoluciones MX, LATAM CX", empresa:"Tiendamax", fit:"medio"}], decisiones:{}}'
)
COPIAS = (
    '{id:"3333333333", puesto:"Sr PM <b>Growth</b>", empresa:"Ahorrex", ubicacion:"CDMX", publicada:"2026-12-02", url:"javascript:alert(1)"},\n'
    '            {id:"9318619243", puesto:"Principal Product Manager, Reservas API", empresa:"Viajalia", ubicacion:"Guadalajara", publicada:"2026-11-29", url:"https://www.linkedin.com/jobs/view/9318619243"},\n'
    '            {id:"9259147704", puesto:"Product Manager II - Operaciones de Riesgo", empresa:"Vexa", ubicacion:"Mexico", publicada:"2026-12-05", url:"https://www.linkedin.com/jobs/view/9259147704"},\n'
    '            {id:"9002018562", puesto:"Bancosur PM - Canales Digitales", empresa:"Bancosur", ubicacion:"CDMX", publicada:"2026-12-05", url:"https://www.linkedin.com/jobs/view/9002018562"},\n'
    '            {id:"2222222299", puesto:"Sr. PM Payments", empresa:"Cobrix México", ubicacion:"Monterrey", publicada:"2026-12-03", url:"https://www.linkedin.com/jobs/view/2222222299"},'
)
for a, b in [
    (ANTES, DESPUES),
    ('{id:"3333333333", puesto:"Sr PM <b>Growth</b>", empresa:"Ahorrex", ubicacion:"CDMX", publicada:"2026-12-02", url:"javascript:alert(1)"}', COPIAS),
]:
    assert a in MOCK, "el simulador de probar_tablero.py cambió: " + a[:50]
    MOCK = MOCK.replace(a, b, 1)

errors = []


def check(ok, msg):
    print(("OK   " if ok else "FALLA ") + msg)
    if not ok:
        errors.append(msg)


def visibles(pg):
    """Ids de las candidatas a la vista en «Por día» (sin abrir las ocultas)."""
    return pg.eval_on_selector_all("#days .block .list li.cand .mono", "els => els.map(e => e.textContent.replace('#', ''))")


with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: errors.append("console: " + m.text) if m.type == "error" else None)
    pg.add_init_script(MOCK)
    pg.goto("file://" + PAGE + "#por-dia")
    pg.wait_for_timeout(500)

    # 1. Lo que ya estaba guardado: las copias quedan ocultas
    v = visibles(pg)
    print("visibles:", v)
    check("9161964180" not in v, "Bancosur de LinkedIn (copia de la tarjeta gruposur-100200300) no está a la vista")
    check("9866775158" not in v and "9637393118" in v, "de las dos Auditek iguales se ve solo la primera")
    check("9090760091" in v, "Tiendamax Devoluciones LATAM CX (título distinto) sigue a la vista")
    dia = pg.text_content("#days")
    check("2 repetidas" in dia, "el resumen del día cuenta 2 repetidas")
    boton = pg.eval_on_selector_all("#days .morebtn", "els => els.map(e => e.textContent)")
    print("botones:", boton)
    check(any(t == "Mostrar 2 repetidas" for t in boton), "el botón dice «Mostrar 2 repetidas»")
    check(any(t == "Mostrar 2 descartadas" for t in boton), "la búsqueda vieja sigue diciendo «Mostrar 2 descartadas»")
    pend = pg.text_content("#tab-n-dia")
    print("contador «Por día»:", pend)
    check(pend == "3", "el contador de por revisar no cuenta las copias (Old, Auditek y Tiendamax = 3)")

    pg.click("#days .morebtn >> text=Mostrar 2 repetidas")
    pg.wait_for_timeout(150)
    txt = pg.text_content("#days")
    check("Repetida: es la misma vacante que #gruposur-100200300, que ya está en el tablero." in txt, "dice de qué tarjeta es copia Bancosur")
    check("Repetida: es la misma vacante que #9637393118, que está por revisar en otra búsqueda." in txt, "dice de qué candidata es copia la segunda Auditek")
    check(pg.is_visible("#days li.cand:has(.mono:text('#9161964180')) .inboard"), "la copia de Bancosur lleva al tablero")
    pg.screenshot(path=SHOTS + "/repetidas-1-por-dia.png", full_page=True)

    # 2. «Buscar hoy»: las copias no entran como candidatas
    pg.click("#btn-buscar")
    pg.wait_for_function("window.__calls.length >= 4", timeout=15000)
    pg.wait_for_timeout(800)
    run = pg.text_content("#run")
    print("run:", run)
    sets = [x for x in pg.evaluate("window.__writes") if x[0] == "set" and x[1].startswith("busquedas/") and x[2].get("filtroId") == "senior-pm"]
    check(len(sets) == 1, "se guardó una búsqueda de «Senior Product Manager»")
    if sets:
        d = sets[0][2]
        ids = [r["id"] for r in d["resultados"]]
        rep = {r["id"]: r["igualA"] for r in d.get("repetidas", [])}
        print("resultados:", ids)
        print("repetidas:", json.dumps(d.get("repetidas"), ensure_ascii=False))
        check(ids == ["2222222222", "3333333333"], "solo guarda las nuevas de verdad (Cobrix y Ahorrex)")
        check(rep == {"9318619243": "9503935743", "9259147704": "9114587274", "9002018562": "gruposur-100200300", "2222222299": "2222222222"},
              "cada copia queda registrada con la vacante que repite")
    check("4 omitidas por repetir una vacante que ya tenías con otro id" in run, "la línea del resultado avisa cuántas se omitieron")
    pg.screenshot(path=SHOTS + "/repetidas-2-buscar.png", full_page=True)
    b.close()

print("ERRORES:", errors if errors else "ninguno")
sys.exit(1 if errors else 0)
