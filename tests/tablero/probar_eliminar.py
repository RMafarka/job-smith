"""Prueba «Eliminar…» en las tarjetas del tablero: la opción al final de «Mover a» (tras una línea),
el botón de «Historial y notas» y el modal de confirmación. Chromium sin interfaz, window.claude simulado.

Uso: .venv/bin/python tests/tablero/probar_eliminar.py [tablero.html] [carpeta-capturas]
Falla (código 1) si la página tiene errores de JavaScript o si algo de lo comprobado no se cumple."""
import json
import os
import sys
import tempfile
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = sys.argv[1] if len(sys.argv) > 1 else os.path.normpath(os.path.join(HERE, "..", "..", "tablero", "postulaciones.html"))
SHOTS = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("CAPTURAS") or tempfile.mkdtemp(prefix="tablero-capturas-")

# Reutiliza el simulador de probar_tablero.py, con tres cambios: los borrados quedan en __writes,
# Pagosur aparece en una búsqueda y hay dos CV pedidos (uno pendiente, otro en preparación) y un CV hecho.
src = open(os.path.join(HERE, "probar_tablero.py"), encoding="utf-8").read()
MOCK = src.split('MOCK = r"""', 1)[1].split('"""', 1)[0]
for a, b in [
    ('delete() { delete store[col][id];', 'delete() { window.__writes.push(["delete", path]); delete store[col][id];'),
    ('resultados:[{id:"1111111111", puesto:"Old", empresa:"X", fit:"bajo"}]',
     'resultados:[{id:"1111111111", puesto:"Old", empresa:"X", fit:"bajo"}, {id:"9048050622", puesto:"Senior Product Manager- Plataforma", empresa:"Pagosur", fit:"alto"}]'),
    ('cvs: {},',
     'cvs: {"9903600659-v1": {ofertaId:"9903600659", version:1, creado:"2026-12-03T10:00:00Z"}},\n'
     '    solicitudes: {"9048050622": {ofertaId:"9048050622", empresa:"Pagosur", puesto:"Senior Product Manager- Plataforma", tipo:"primera", base:"", nota:"", estado:"pendiente", pedida:"2026-12-04T09:00:00Z", origen:"boton"},\n'
     '                  "gruposur-100200300": {ofertaId:"gruposur-100200300", empresa:"Bancosur", puesto:"PM", tipo:"primera", base:"", nota:"", estado:"en_proceso", pedida:"2026-12-04T09:00:00Z", origen:"boton"}},'),
]:
    assert a in MOCK, "el simulador de probar_tablero.py cambió: " + a[:40]
    MOCK = MOCK.replace(a, b, 1)

errors = []


def check(ok, msg):
    print(("OK   " if ok else "FALLA ") + msg)
    if not ok:
        errors.append(msg)


def writes(pg):
    return pg.evaluate("window.__writes")


def abierto(pg):
    return pg.evaluate("document.getElementById('dlg-del').open")


def foco(pg):
    return pg.evaluate("document.activeElement && document.activeElement.id")


with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: errors.append("console: " + m.text) if m.type == "error" else None)
    pg.add_init_script(MOCK)
    pg.goto("file://" + PAGE + "#tablero")
    pg.wait_for_selector("#mv-9048050622")
    pg.wait_for_timeout(300)

    # 1. La lista de «Mover a»
    opts = pg.eval_on_selector_all("#mv-9048050622 option", "els => els.map(o => [o.value, o.textContent, o.disabled])")
    print("opciones:", json.dumps(opts, ensure_ascii=False))
    check(opts[-1] == ["__eliminar", "Eliminar…", False], "«Eliminar…» es la última opción")
    check(opts[-2][2] and set(opts[-2][1]) == {"─"}, "antes va una línea deshabilitada")
    check([o[0] for o in opts[:6]] == ["por_aplicar", "aplicacion_subida", "en_proceso", "final", "caducada", "rechazado"], "las columnas siguen igual")

    # 2. Elegir «Eliminar…» abre el modal y no mueve la tarjeta
    pg.select_option("#mv-9048050622", "__eliminar")
    pg.wait_for_timeout(100)
    check(abierto(pg), "se abre el modal")
    check(pg.input_value("#mv-9048050622") == "por_aplicar", "«Mover a» vuelve a «Por aplicar»")
    check(foco(pg) == "del-cancel", "el foco empieza en «Cancelar»")
    cuerpo = pg.text_content("#del-body")
    print("modal:", cuerpo)
    check("Pagosur" in cuerpo and "Por aplicar" in cuerpo, "el modal dice qué vacante y en qué columna")
    check("Se cancela el CV que pediste" in cuerpo, "avisa que cancela el CV pedido")
    check("Vino de una búsqueda" in cuerpo, "avisa que queda descartada en «Por día»")
    check("no te la vuelven a traer" in cuerpo, "avisa que no volverá a salir en las búsquedas")
    check(writes(pg) == [], "abrir el modal no escribe nada")
    pg.screenshot(path=SHOTS + "/eliminar-1-modal.png")

    # 3. Cancelar
    pg.click("#del-cancel")
    pg.wait_for_timeout(100)
    check(not abierto(pg), "«Cancelar» cierra el modal")
    check(writes(pg) == [], "«Cancelar» no borra nada")
    check(foco(pg) == "mv-9048050622", "el foco vuelve a «Mover a»")

    # 4. Esc
    pg.select_option("#mv-9048050622", "__eliminar")
    pg.wait_for_timeout(100)
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(100)
    check(not abierto(pg) and writes(pg) == [], "Esc cierra sin borrar")

    # 5. Eliminar
    pg.select_option("#mv-9048050622", "__eliminar")
    pg.wait_for_timeout(100)
    pg.click("#del-ok")
    pg.wait_for_timeout(400)
    w = writes(pg)
    for x in w:
        print("write:", json.dumps(x, ensure_ascii=False))
    check(["delete", "ofertas/9048050622"] in w, "borra la tarjeta")
    check(["delete", "solicitudes/9048050622"] in w, "cancela el CV pedido pendiente")
    check(["update", "busquedas/20261202-1340-senior-product-manager", {"decisiones": {"9048050622": "descartada"}}] in w,
          "la deja descartada en su búsqueda")
    desc = [x for x in w if x[:2] == ["set", "descartes/9048050622"]]
    check(len(desc) == 1 and desc[0][2].get("empresa") == "Pagosur" and desc[0][2].get("origen") == "tablero"
          and desc[0][2].get("motivo") == "Eliminaste su tarjeta del tablero",
          "la registra en descartes/ (2026-12-10: así no vuelve a salir aunque no venga de una búsqueda)")
    check(not abierto(pg), "el modal se cierra")
    check(pg.query_selector("[data-id='9048050622']") is None, "la tarjeta desaparece")
    check(foco(pg) == "board", "el foco pasa al tablero")
    print("aviso:", pg.text_content("#toast"))
    check(pg.text_content("#toast") == "Eliminaste Pagosur del tablero", "avisa qué se eliminó")

    # 6. El botón de «Historial y notas» usa el mismo modal (Tiendamax: tiene CV, no vino de búsqueda)
    pg.click("[data-id='9903600659'] details.more summary")
    pg.wait_for_timeout(100)
    check(pg.text_content("#dl-9903600659") == "Eliminar…", "el botón de «Historial y notas» dice «Eliminar…»")
    pg.click("#dl-9903600659")
    pg.wait_for_timeout(100)
    cuerpo = pg.text_content("#del-body")
    print("modal Tiendamax:", cuerpo)
    check(abierto(pg), "el botón abre el mismo modal")
    check("Su versión del CV no se borra" in cuerpo, "avisa que el CV no se borra")
    check("búsqueda" not in cuerpo and "No se puede deshacer." in cuerpo, "sin búsqueda: «No se puede deshacer.»")
    pg.click("#del-cancel")
    pg.wait_for_timeout(100)
    check(foco(pg) == "dl-9903600659", "el foco vuelve al botón")

    # 7. CV en preparación: avisa y no toca la solicitud
    antes = len(writes(pg))
    pg.select_option("#mv-gruposur-100200300", "__eliminar")
    pg.wait_for_timeout(100)
    check("avísale que ya no hace falta" in pg.text_content("#del-body"), "CV en preparación: pide avisar a la conversación de CVs")
    pg.click("#del-ok")
    pg.wait_for_timeout(400)
    nuevos = writes(pg)[antes:]
    print("writes Bancosur:", json.dumps(nuevos, ensure_ascii=False))
    check([x[:2] for x in nuevos] == [["delete", "ofertas/gruposur-100200300"], ["set", "descartes/gruposur-100200300"]],
          "borra la tarjeta y la registra en descartes/ (la solicitud en preparación se queda)")

    # 8. En «Por día» Pagosur queda entre las descartadas
    pg.goto("file://" + PAGE + "#por-dia")
    pg.wait_for_timeout(400)
    dias = pg.text_content("#days")
    print("por día:", dias[:300])
    check("1 descartada" in dias, "«Por día» la cuenta como descartada")
    b.close()

    # Móvil: el modal cabe
    b = p.chromium.launch(channel="chrome", headless=True)
    pg = b.new_page(viewport={"width": 390, "height": 800})
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.add_init_script(MOCK)
    pg.goto("file://" + PAGE + "#tablero")
    pg.wait_for_selector("#mv-9048050622")
    pg.wait_for_timeout(300)
    pg.select_option("#mv-9048050622", "__eliminar")
    pg.wait_for_timeout(150)
    caja = pg.evaluate("(() => { const r = document.getElementById('dlg-del').getBoundingClientRect(); return [r.left, r.right, r.bottom]; })()")
    print("modal móvil:", caja)
    check(caja[0] >= 0 and caja[1] <= 390 and caja[2] <= 800, "en móvil el modal cabe en la pantalla")
    pg.screenshot(path=SHOTS + "/eliminar-2-movil.png")
    b.close()

print("ERRORES:", errors if errors else "ninguno")
sys.exit(1 if errors else 0)
