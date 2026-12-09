"""Escenario plan B: LinkedIn en pausa y Apify disponible. Usa el simulador de probar_tablero.py.

Uso: .venv/bin/python tests/tablero/probar_apify.py [tablero.html] [carpeta-capturas]"""
import json, sys
import os
BASE = sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "probar_tablero.py")
src = open(BASE, encoding="utf-8").read().split("errors = []")[0]
exec(src)
errors = []
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: errors.append("console: " + m.text) if m.type == "error" else None)
    pg.add_init_script("window.__apify = true;" + MOCK)
    pg.goto("file://" + PAGE + "#por-dia")
    pg.wait_for_timeout(400)
    print("pill:", pg.text_content("#st-pill"), "|", pg.text_content("#st-det"))
    print("buscar disabled:", pg.is_disabled("#btn-buscar"), "| vigencia disabled:", pg.is_disabled("#btn-vigencia"))
    pg.screenshot(path=SHOTS + "/6-apify-estado.png")
    pg.click("#btn-buscar")
    pg.wait_for_timeout(700)
    print("run (esperando):", pg.text_content("#run"))
    pg.wait_for_function("document.querySelector('#run') && /Listo|Sin ofertas|Se detuvo/.test(document.querySelector('#run').textContent)", timeout=20000)
    pg.wait_for_timeout(300)
    print("run (fin):", pg.text_content("#run"))
    print("calls:", [c[0] for c in pg.evaluate("window.__calls")])
    for x in pg.evaluate("window.__writes"):
        if x[1].startswith("busquedas/"):
            print("write:", x[1], "fuente=", x[2].get("fuente"), "ids=", [r["id"] for r in x[2]["resultados"]])
    print("pill fin:", pg.text_content("#st-pill"), "|", pg.text_content("#st-det"))
    pg.screenshot(path=SHOTS + "/7-apify-fin.png", full_page=True)
    b.close()
print("ERRORES:", errors or "ninguno")
sys.exit(1 if errors else 0)
