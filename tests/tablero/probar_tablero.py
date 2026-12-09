"""Prueba el tablero en Chromium sin interfaz, con window.claude simulado (db, user, mcp, sample).

Uso: .venv/bin/python tests/tablero/probar_tablero.py [tablero.html] [carpeta-capturas]
Imprime lo que ve para revisarlo; falla (código 1) si la página tiene errores de JavaScript."""
import json
import sys
from playwright.sync_api import sync_playwright

import os
import tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = sys.argv[1] if len(sys.argv) > 1 else os.path.normpath(os.path.join(HERE, "..", "..", "tablero", "postulaciones.html"))
SHOTS = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("CAPTURAS") or tempfile.mkdtemp(prefix="tablero-capturas-")

MOCK = r"""
(() => {
  const today = new Date(); const pad = n => String(n).padStart(2, "0");
  const store = {
    ofertas: {
      "9048050622": {id:"9048050622", empresa:"Pagosur", puesto:"Senior Product Manager- Plataforma", estado:"por_aplicar", estadoDesde:"2026-12-02T23:25:00Z", historial:[], fit:"alto", url:"https://www.linkedin.com/jobs/view/9048050622", seleccionada:"2026-12-02"},
      "gruposur-100200300": {id:"gruposur-100200300", empresa:"Bancosur", puesto:"PM - Canales Digitales", estado:"por_aplicar", estadoDesde:"2026-12-03T20:00:00Z", historial:[], fit:"medio", url:"https://jobs.gruposur.com/en/job/ciudad-de-mexico/bancosur-pm-transformacion-de-canal-digital/287/102165152336", origen:"manual", seleccionada:"2026-12-03"},
      "9903600659": {id:"9903600659", empresa:"Tiendamax", puesto:"Sr. PM Facturación", estado:"por_aplicar", estadoDesde:"2026-12-02T23:25:00Z", historial:[], fit:"alto", url:"https://www.linkedin.com/jobs/view/9903600659", seleccionada:"2026-12-02"}
    },
    busquedas: {
      "20261202-1340-senior-product-manager": {id:"20261202-1340-senior-product-manager", fecha:"2026-12-02", hora:"13:40", filtroId:"senior-pm", consulta:{keywords:"Senior Product Manager", location:"Mexico", days:15}, completa:true, resultados:[{id:"1111111111", puesto:"Old", empresa:"X", fit:"bajo"}], decisiones:{}}
    },
    filtros: {
      "senior-pm": {keywords:"Senior Product Manager", location:"Mexico", days:15, activo:true, orden:1},
      "pm-pagos": {keywords:"Product Manager pagos digitales", location:"Mexico", days:15, activo:true, orden:2, soloRemotoHibrido:false},
      "off": {keywords:"Pausado", location:"Mexico", days:15, activo:false, orden:3}
    },
    cvs: {},
    sistema: { perfil: {resumen:"Senior PM fintech", criterios:"alto si fintech"} },
    descripciones: {}
  };
  window.__writes = [];
  const listeners = {};
  function snapOf(col) {
    const docs = Object.entries(store[col] || {}).map(([id, d]) => ({id, exists:true, data: () => JSON.parse(JSON.stringify(d))}));
    return {docs, metadata:{fromCache:false}};
  }
  function notify(col) { (listeners[col] || []).forEach(fn => setTimeout(() => fn(snapOf(col)), 0)); }
  const db = {
    collection(col) { return { onSnapshot(fn, err) { (listeners[col] = listeners[col] || []).push(fn); setTimeout(() => fn(snapOf(col)), 0); return () => {}; } }; },
    doc(path) {
      const [col, id] = path.split("/");
      return {
        set(d) { window.__writes.push(["set", path, d]); store[col] = store[col] || {}; store[col][id] = JSON.parse(JSON.stringify(d)); notify(col); return Promise.resolve(); },
        update(d) { window.__writes.push(["update", path, d]); Object.assign(store[col][id], JSON.parse(JSON.stringify(d))); notify(col); return Promise.resolve(); },
        delete() { delete store[col][id]; notify(col); return Promise.resolve(); },
        get() { const d = (store[col]||{})[id]; return Promise.resolve({exists: !!d, data: () => d}); },
        onSnapshot(fn) { setTimeout(() => { const d = (store[col]||{})[id]; fn({exists: !!d, data: () => d}); }, 0); return () => {}; }
      };
    }
  };
  let estado = window.__apify ? {resultado:"ok", linkedin:{disponible:false, en_pausa:true, pausa_hasta:"2026-12-03T19:00:00-06:00", motivo:"429 (límite de peticiones de LinkedIn)", peticiones_hoy:5, presupuesto:50}, apify:{configurado:true, disponible:true, corridas_mes:3, ofertas_mes:70, tope_mes:150, gasto_estimado_usd:0.03}} : {resultado:"ok", linkedin:{disponible:true, en_pausa:false, peticiones_hoy:2, presupuesto:50, ultima_peticion:{cuando:"2026-12-03T10:40:00-06:00", tipo:"búsqueda", http:200}}};
  window.__calls = [];
  let esperarUnaVez = true;
  const mcp = {
    watchTool(server, tool, input, handler, opts) {
      window.__watch = [server, tool, opts];
      setTimeout(() => handler({type: window.__watchErr ? "error" : "data", error: window.__watchErr ? {code: window.__watchErr} : undefined, result:{payload: estado}}), 20);
      return () => {};
    },
    invalidate() { return Promise.resolve(); },
    callTool(server, tool, input) {
      window.__calls.push([tool, input]);
      const L = Object.assign({}, estado.linkedin, {peticiones_hoy: estado.linkedin.peticiones_hoy + window.__calls.length});
      if (tool === "buscar_ofertas" && window.__apify) {
        if (esperarUnaVez) { esperarUnaVez = false; return Promise.resolve({payload:{resultado:"esperar", fuente:"apify", esperar_s:2, linkedin:estado.linkedin, apify:estado.apify}}); }
        return Promise.resolve({payload:{resultado:"ok", fuente:"apify", origen:"apify", hay_mas:false, linkedin:estado.linkedin, apify:Object.assign({}, estado.apify, {corridas_mes:4, gasto_estimado_usd:0.04}), descartadas:[], ofertas:[
          {id:"5555555555", puesto:"Senior PM Fintech", empresa:"Finko", ubicacion:"CDMX (Híbrido)", publicada:"2026-12-03", url:"https://www.linkedin.com/jobs/view/5555555555"}]}});
      }
      if (tool === "buscar_ofertas") {
        if (input.palabras_clave.indexOf("(Senior Product Manager)") === 0) {
          if (esperarUnaVez) { esperarUnaVez = false; return Promise.resolve({payload:{resultado:"esperar", esperar_s:1, linkedin:L}}); }
          // página 0: dos nuevas + una ya vista (1111111111) -> se detiene
          return Promise.resolve({payload:{resultado:"ok", hay_mas:true, linkedin:L, descartadas:[{id:"9"}], ofertas:[
            {id:"2222222222", puesto:"Senior PM Payments", empresa:"Cobrix", ubicacion:"CDMX", publicada:"2026-12-03", url:"https://www.linkedin.com/jobs/view/2222222222"},
            {id:"9048050622", puesto:"Ya en tablero", empresa:"Pagosur", ubicacion:"MX", publicada:"2026-11-21", url:"https://www.linkedin.com/jobs/view/9048050622"},
            {id:"1111111111", puesto:"Old", empresa:"X", ubicacion:"MX", publicada:"2026-11-20", url:"https://x"},
            {id:"3333333333", puesto:"Sr PM <b>Growth</b>", empresa:"Ahorrex", ubicacion:"CDMX", publicada:"2026-12-02", url:"javascript:alert(1)"}
          ]}});
        }
        if (input.pagina === 0) return Promise.resolve({payload:{resultado:"ok", hay_mas:true, linkedin:L, descartadas:[], ofertas:[
          {id:"3444444444", puesto:"PM KYC", empresa:"Nubo", ubicacion:"CDMX", publicada:"2026-12-01", url:"https://www.linkedin.com/jobs/view/3444444444"},
          {id:"2222222222", puesto:"Senior PM Payments", empresa:"Cobrix", ubicacion:"CDMX", publicada:"2026-12-03", url:"https://www.linkedin.com/jobs/view/2222222222"}]}});
        return Promise.resolve({payload:{resultado:"pausa", linkedin:Object.assign({}, L, {en_pausa:true, disponible:false, pausa_hasta:"2026-12-03T14:00:00-06:00", motivo:"429 (límite de peticiones de LinkedIn)"})}});
      }
      if (tool === "ver_oferta") {
        const cerrada = input.id === "9903600659";
        return Promise.resolve({payload:{resultado:"ok", linkedin:L, oferta:{id:input.id, estado: cerrada ? "cerrada" : "activa", revisada:"2026-12-03T11:00:00-06:00"}}});
      }
      if (tool === "estado_linkedin") return Promise.resolve({payload: estado});
      return Promise.reject({code:"tool_error"});
    }
  };
  const sample = function () { return Promise.resolve({text:""}); };
  sample.json = function (prompt) {
    window.__prompt = prompt;
    const items = JSON.parse(prompt.split("Ofertas (JSON):\n")[1].split("\n\n")[0]);
    return Promise.resolve(items.map(x => ({id: x.id, fit: x.empresa === "Nubo" ? "alto" : "medio", nota: "Nota de " + x.empresa})));
  };
  const caps = { db, user: {canEdit: () => Promise.resolve(true)}, mcp: window.__noMcp ? null : mcp, sample };
  window.claude = { use: (name) => new Promise(r => setTimeout(() => r(caps[name] === undefined ? null : caps[name]), 5)) };
})();
"""

errors = []
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", headless=True)
    pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: errors.append("console: " + m.text) if m.type == "error" else None)
    pg.add_init_script(MOCK)
    pg.goto("file://" + PAGE + "#por-dia")
    pg.wait_for_timeout(400)
    print("pill:", pg.text_content("#st-pill"), "|", pg.text_content("#st-det"))
    print("buscar visible/disabled:", pg.is_visible("#btn-buscar"), pg.is_disabled("#btn-buscar"))
    print("watch:", pg.evaluate("window.__watch"))
    pg.screenshot(path=SHOTS + "/1-estado.png")
    pg.click("#btn-buscar")
    pg.wait_for_timeout(300)
    print("run (en curso):", pg.text_content("#run"))
    pg.wait_for_function("window.__calls.length >= 4", timeout=15000)
    pg.wait_for_timeout(800)
    print("run (fin):", pg.text_content("#run"))
    print("calls:", json.dumps(pg.evaluate("window.__calls"), ensure_ascii=False))
    w = pg.evaluate("window.__writes")
    for x in w:
        print("write:", json.dumps(x, ensure_ascii=False)[:400])
    pg.screenshot(path=SHOTS + "/2-buscar.png", full_page=True)
    print("pill tras pausa:", pg.text_content("#st-pill"), "| buscar disabled:", pg.is_disabled("#btn-buscar"))
    links = pg.eval_on_selector_all("a.ext", "els => els.map(e => e.getAttribute('href'))")
    print("hrefs:", links)
    print("html inyectado?:", pg.evaluate("document.querySelectorAll('#days b').length"))
    pg.click("#run-close")
    print("meta filtros:", pg.eval_on_selector_all(".filt .fm:nth-child(2)", "els => els.map(e => e.textContent)"))
    print("encabezados:", pg.eval_on_selector_all(".block h3 .q", "els => els.map(e => e.textContent)")[:2])
    print("tarjeta filtro:", pg.text_content(".filt"))
    pg.click("#fe-senior-pm"); pg.wait_for_timeout(100)
    print("casillas:", [pg.is_checked("#fr-%s-senior-pm" % k) for k in ("presencial", "remoto", "hibrido")])
    pg.fill("#fk-senior-pm", "senior product manager, Product owner, Product lead")
    print("vista previa:", pg.text_content("#fv-senior-pm"))
    pg.click("#fr-remoto-senior-pm"); pg.click("#fr-hibrido-senior-pm"); pg.click("#fs-senior-pm"); pg.wait_for_timeout(200)
    print("filtro guardado:", [x for x in pg.evaluate("window.__writes") if x[1] == "filtros/senior-pm"])
    print("meta tras guardar:", pg.eval_on_selector_all(".filt", "els => els.map(e => e.textContent)")[0])

    # Revisar vigencia: con LinkedIn disponible otra vez
    pg.evaluate("""window.__calls = []""")
    pg.click("#btn-permitir") if pg.is_visible("#btn-permitir") else None
    b.close()

    # Segunda sesión: vigencia
    b = p.chromium.launch(channel="chrome", headless=True)
    pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.add_init_script(MOCK)
    pg.goto("file://" + PAGE + "#tablero")
    pg.wait_for_timeout(400)
    pg.click("#btn-vigencia")
    pg.wait_for_function("document.querySelector('#run-mover')", timeout=10000)
    print("vigencia:", pg.text_content("#run"))
    print("ver_oferta ids:", [c[1]["id"] for c in pg.evaluate("window.__calls") if c[0] == "ver_oferta"])
    print("enlace Bancosur:", pg.eval_on_selector_all("a.ext", "els => els.map(e => e.getAttribute('href')).filter(h => h.indexOf('gruposur') >= 0)"))
    pg.screenshot(path=SHOTS + "/3-vigencia.png")
    pg.click("#run-mover")
    pg.wait_for_timeout(300)
    w = [x for x in pg.evaluate("window.__writes") if x[1].startswith("ofertas/")]
    for x in w:
        print("write:", json.dumps(x, ensure_ascii=False)[:300])
    print("cerrada en tarjeta:", pg.eval_on_selector_all(".card .closed", "els => els.map(e => e.textContent)"))
    pg.screenshot(path=SHOTS + "/4-tablero.png")
    b.close()

    # Tercera: sin conector añadido
    b = p.chromium.launch(channel="chrome", headless=True)
    pg = b.new_page(viewport={"width": 390, "height": 800})
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.add_init_script("window.__watchErr = 'server_not_connected';" + MOCK)
    pg.goto("file://" + PAGE + "#tablero")
    pg.wait_for_timeout(400)
    print("sin conector:", pg.text_content("#st-pill"), "|", pg.text_content("#st-det"), "| vigencia disabled:", pg.is_disabled("#btn-vigencia"))
    pg.screenshot(path=SHOTS + "/5-movil-sin-conector.png")
    b.close()

    # Cuarta: falta permiso
    b = p.chromium.launch(channel="chrome", headless=True)
    pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.add_init_script("window.__watchErr = 'approval_required';" + MOCK)
    pg.goto("file://" + PAGE + "#tablero")
    pg.wait_for_timeout(400)
    print("permiso:", pg.text_content("#st-pill"), "| botón permitir:", pg.is_visible("#btn-permitir"))
    pg.evaluate("window.__watchErr = null")
    pg.click("#btn-permitir")
    pg.wait_for_timeout(300)
    print("tras permitir:", pg.text_content("#st-pill"))
    b.close()

print("ERRORES:", errors or "ninguno")
sys.exit(1 if errors else 0)
