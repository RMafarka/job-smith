"""Prueba el registro de descartes y las copias publicadas por otra empresa (2026-12-10).

El 2026-12-10 «Buscar hoy» volvió a traer dos vacantes que el usuario ya había descartado:
- Pagosur «Staff Product Manager- Lifecycle Team Lead» (9451986079), con el mismo id: la había descartado
  en la conversación de CVs, así que el tablero no lo sabía;
- Seguros Roble «RSG (Mexico) - Lead Claims Service Owner» (9232433859): la misma vacante que
  Deltasoft «RSG - Lead Claims Service Owner» (9385454299), descartada el 2026-12-07.
Comprueba:
- «Por día» oculta lo que está en descartes/ y dice por qué;
- oculta como repetida la vacante con el mismo título específico de otra empresa, pero no un título
  genérico («Technical Product Manager» en Codexa y en Byteforma son dos vacantes);
- el contador de «por revisar» no las cuenta;
- «Recuperar» también la saca de descartes/;
- «Buscar hoy» no guarda lo que está en descartes/ y manda a `repetidas` la copia de otra empresa.

Uso: .venv/bin/python tests/tablero/probar_descartes.py [tablero.html] [carpeta-capturas]
Falla (código 1) si la página tiene errores de JavaScript o si algo de lo comprobado no se cumple."""
import json
import os
import sys
import tempfile
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = sys.argv[1] if len(sys.argv) > 1 else os.path.normpath(os.path.join(HERE, "..", "..", "tablero", "postulaciones.html"))
SHOTS = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("CAPTURAS") or tempfile.mkdtemp(prefix="tablero-capturas-")

# Reutiliza el simulador de probar_tablero.py, con datos parecidos a los reales del 7 al 10 de diciembre.
src = open(os.path.join(HERE, "probar_tablero.py"), encoding="utf-8").read()
MOCK = src.split('MOCK = r"""', 1)[1].split('"""', 1)[0]
BUSQUEDAS = (
    'resultados:[{id:"1111111111", puesto:"Old", empresa:"X", fit:"bajo"}], decisiones:{}},\n'
    '      "20261207-1130-lead": {id:"20261207-1130-lead", fecha:"2026-12-07", hora:"11:30", filtroId:"lead", consulta:{keywords:"product lead", location:"Mexico", days:15}, completa:true,'
    ' resultados:[{id:"9385454299", puesto:"RSG - Lead Claims Service Owner", empresa:"Deltasoft", fit:"bajo"},'
    ' {id:"9025290600", puesto:"Technical Product Manager", empresa:"Codexa", fit:"bajo"}], decisiones:{"9385454299":"descartada"}},\n'
    '      "20261210-1120-lead": {id:"20261210-1120-lead", fecha:"2026-12-10", hora:"11:20", filtroId:"lead", consulta:{keywords:"product lead", location:"Mexico", days:15}, completa:true,'
    ' resultados:[{id:"9451986079", puesto:"Staff Product Manager- Lifecycle Team Lead", empresa:"Pagosur", fit:"alto", fitNota:"Staff PM de Lifecycle en Pagosur"},'
    ' {id:"9232433859", puesto:"RSG (Mexico) - Lead Claims Service Owner", empresa:"Seguros Roble", fit:"bajo"},'
    ' {id:"9380057890", puesto:"Technical Product Manager", empresa:"Byteforma", fit:"bajo"}], decisiones:{}}'
)
DESCARTES = (
    'descripciones: {},\n'
    '    descartes: {\n'
    '      "9451986079": {id:"9451986079", empresa:"Pagosur", puesto:"Staff Product Manager- Lifecycle Team Lead", fecha:"2026-12-03", motivo:"La descartaste en la conversación de CVs", origen:"conversacion"},\n'
    '      "2222222222": {id:"2222222222", empresa:"Cobrix", puesto:"Senior PM Payments", fecha:"2026-12-04", motivo:"Eliminaste su tarjeta del tablero", origen:"tablero"}\n'
    '    }'
)
COPIA = (
    '{id:"3333333333", puesto:"Sr PM <b>Growth</b>", empresa:"Ahorrex", ubicacion:"CDMX", publicada:"2026-12-02", url:"javascript:alert(1)"},\n'
    '            {id:"9425558133", puesto:"RSG Lead Claims Service Owner", empresa:"Roble Servicios", ubicacion:"CDMX", publicada:"2026-12-10", url:"https://www.linkedin.com/jobs/view/9425558133"},'
)
for a, b in [
    ('delete() { delete store[col][id];', 'delete() { window.__writes.push(["delete", path]); delete store[col][id];'),
    ('resultados:[{id:"1111111111", puesto:"Old", empresa:"X", fit:"bajo"}], decisiones:{}}', BUSQUEDAS),
    ('descripciones: {}', DESCARTES),
    ('{id:"3333333333", puesto:"Sr PM <b>Growth</b>", empresa:"Ahorrex", ubicacion:"CDMX", publicada:"2026-12-02", url:"javascript:alert(1)"}', COPIA),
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

    # 1. «Por día»
    v = visibles(pg)
    print("visibles:", v)
    check("9451986079" not in v, "Pagosur (en descartes/) no está a la vista")
    check("9232433859" not in v, "Roble (mismo título específico que Deltasoft, descartada) no está a la vista")
    check("9380057890" in v and "9025290600" in v, "Byteforma e Codexa («Technical Product Manager», título genérico) siguen a la vista")
    pend = pg.text_content("#tab-n-dia")
    print("contador «Por día»:", pend)
    check(pend == "3", "el contador de por revisar cuenta solo Old, Codexa y Byteforma")
    botones = pg.eval_on_selector_all("#days .morebtn", "els => els.map(e => e.textContent)")
    print("botones:", botones)
    check("Mostrar 1 descartada y 1 repetida" in botones, "la búsqueda del 10 dice «Mostrar 1 descartada y 1 repetida»")
    pg.click("#days .morebtn >> text=Mostrar 1 descartada y 1 repetida")
    pg.wait_for_timeout(150)
    txt = pg.text_content("#days")
    check("Descartada: La descartaste en la conversación de CVs (2026-12-03)." in txt, "dice por qué Pagosur está descartada")
    check("Repetida: es la misma vacante que #9385454299, que descartaste." in txt, "dice de qué vacante es copia Roble")
    pg.screenshot(path=SHOTS + "/descartes-1-por-dia.png", full_page=True)

    # 2. «Recuperar» la saca también de descartes/
    antes = len(pg.evaluate("window.__writes"))
    pg.click("#rc-20261210-1120-lead-9451986079")
    pg.wait_for_timeout(300)
    nuevos = pg.evaluate("window.__writes")[antes:]
    print("writes recuperar:", json.dumps(nuevos, ensure_ascii=False))
    check(["update", "busquedas/20261210-1120-lead", {"decisiones": {"9451986079": ""}}] in nuevos, "deja la decisión vacía en su búsqueda")
    check(["delete", "descartes/9451986079"] in nuevos, "borra descartes/9451986079")
    check("9451986079" in visibles(pg), "Pagosur vuelve a estar a la vista")

    # 3. «Buscar hoy»
    pg.goto("file://" + PAGE + "#por-dia")
    pg.wait_for_timeout(400)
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
        check(ids == ["3333333333"], "solo guarda Ahorrex: Cobrix está en descartes/ y no se guarda")
        check("2222222222" not in rep, "Cobrix (en descartes/) tampoco va a repetidas")
        check(rep == {"9425558133": "9385454299"}, "la copia de otra empresa va a repetidas con la vacante que repite")
    kyc = [x for x in pg.evaluate("window.__writes") if x[0] == "set" and x[1].startswith("busquedas/") and x[2].get("filtroId") == "pm-pagos"]
    if kyc:
        check([r["id"] for r in kyc[0][2]["resultados"]] == ["3444444444"], "en la otra búsqueda tampoco entra Cobrix")
    pg.screenshot(path=SHOTS + "/descartes-2-buscar.png", full_page=True)
    b.close()

print("ERRORES:", errors if errors else "ninguno")
sys.exit(1 if errors else 0)
