"""Prueba el chat del tablero (opción B) y «Pedir CV» en Chromium sin interfaz, con Claude simulado.

Uso: .venv/bin/python tests/tablero/probar_chat.py [tablero.html] [carpeta-capturas]
Toma el simulador de probar_tablero.py y le agrega `sample` con herramientas."""
import json
import re
import sys
from playwright.sync_api import sync_playwright

import os
import tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
PAGE = sys.argv[1] if len(sys.argv) > 1 else os.path.normpath(os.path.join(HERE, "..", "..", "tablero", "postulaciones.html"))
SHOTS = sys.argv[2] if len(sys.argv) > 2 else os.environ.get("CAPTURAS") or tempfile.mkdtemp(prefix="tablero-capturas-")
base = open(sys.argv[3] if len(sys.argv) > 3 else os.path.join(HERE, "probar_tablero.py")).read()
MOCK = re.search(r'MOCK = r"""(.*?)"""', base, re.S).group(1)
MOCK = MOCK.replace('descripciones: {}', 'descripciones: {}, solicitudes: {}')

SAMPLE = r"""
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  window.__sampleCalls = [];
  const sample = async function (input, opts) {
    window.__sampleCalls.push({input, tools: (opts.tools || []).map(t => t.name), cache: opts.cache, modelTier: opts.modelTier});
    const tools = {}; (opts.tools || []).forEach(t => tools[t.name] = t);
    const ctx = {signal: opts.signal};
    let text = "";
    const say = s => { text += s; opts.onText && opts.onText({text, delta: s}); };
    const sc = window.__chatScript || "eco";
    await sleep(150);
    if (sc === "basic") {
      say("Voy a buscar.");
      window.__r1 = await tools.buscar_ofertas.execute({palabras_clave: "Senior Product Manager", dias: 3}, ctx);
      say("\n\nEncontré " + window.__r1.resultados.length + " resultados.");
      window.__r2 = await tools.mover_ofertas.execute({cambios: [{id: "9903600659", columna: "caducada"}, {id: "nope", columna: "final"}]}, ctx);
      window.__r3 = await tools.pedir_cv.execute({id: "9048050622", nota: "en inglés"}, ctx);
      window.__r4 = await tools.decidir_candidatas.execute({decisiones: [{id: "1111111111", decision: "descartar"}, {id: "9048050622", decision: "elegir"}]}, ctx);
      window.__r5 = await tools.ver_oferta.execute({id: "https://www.linkedin.com/jobs/view/9048050622"}, ctx);
      try { await tools.ver_oferta.execute({id: "gruposur-100200300"}, ctx); } catch (e) { window.__r6 = String(e.message); }
      say("\n\nListo. Mira https://www.linkedin.com/jobs/view/2222222222. **Fin**");
      return {text, truncated: false, modelTierApplied: "default"};
    }
    if (sc === "stop") {
      say("Empiezo a pensar");
      return new Promise((res, rej) => opts.signal.addEventListener("abort", () => rej({code: "cancelled", text})));
    }
    if (sc === "buscar2") {
      window.__ctx = input[0].content.split("Estado del tablero ahora (JSON):\n")[1];
      try { window.__rb = await tools.buscar_ofertas.execute({palabras_clave: "Senior Product Manager", dias: 2}, ctx); }
      catch (e) { window.__rb = "Error: " + e.message; }
      say("hecho");
      return {text, truncated: false, modelTierApplied: "default"};
    }
    if (sc === "notgranted") return Promise.reject({code: "not_granted", message: "x"});
    say("Eco: " + input[input.length - 1].content);
    return {text, truncated: false, modelTierApplied: "default"};
  };
  sample.limits = () => Promise.resolve(window.__noTools ? {maxPromptBytes: 262144} : {maxPromptBytes: 262144, tools: {maxCount: 8}});
"""
MOCK = MOCK.replace('const sample = function () { return Promise.resolve({text:""}); };', SAMPLE)
MOCK = MOCK.replace('if (tool === "estado_linkedin") return Promise.resolve({payload: estado});', 'if (tool === "estado_linkedin") return window.__estadoErr ? Promise.reject({code: window.__estadoErr}) : Promise.resolve({payload: estado});')
assert "__estadoErr" in MOCK
assert "window.__sampleCalls" in MOCK

errors = []


def page(p, w=1280, h=900, pre=""):
    b = p.chromium.launch(channel="chrome", headless=True)
    pg = b.new_page(viewport={"width": w, "height": h})
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.on("console", lambda m: errors.append("console: " + m.text) if m.type == "error" else None)
    pg.add_init_script(pre + MOCK)
    return b, pg


with sync_playwright() as p:
    b, pg = page(p)
    pg.goto("file://" + PAGE + "#chat")
    pg.wait_for_timeout(500)
    print("pestaña actual:", pg.get_attribute("#tab-chat", "aria-current"), "| vista visible:", pg.is_visible("#view-chat"), "| tablero oculto:", pg.is_hidden("#view-tablero"))
    print("ayuda:", pg.text_content("#chat-help")[:90])
    print("sugerencias:", pg.eval_on_selector_all("#chat-sugs .chip", "els => els.map(e => e.textContent)"))
    print("enviar habilitado:", pg.is_enabled("#chat-send"), "| detener oculto:", pg.is_hidden("#chat-stop"))
    pg.screenshot(path=SHOTS + "/c1-vacio.png")

    pg.evaluate("window.__chatScript = 'basic'")
    pg.fill("#chat-in", "Busca Senior PM y ordena el tablero")
    pg.press("#chat-in", "Enter")
    pg.wait_for_selector(".cbox .btn.primary", timeout=20000)
    print("paso búsqueda:", pg.eval_on_selector_all(".step", "els => els.map(e => e.textContent)"))
    print("confirmación 1:", pg.text_content(".cbox"))
    print("foco en Sí:", pg.evaluate("document.activeElement && document.activeElement.textContent"))
    pg.screenshot(path=SHOTS + "/c2-confirmar.png", full_page=True)
    pg.click(".cbox:not(.done) .btn.primary")
    pg.wait_for_selector(".cbox:not(.done)", timeout=5000)
    print("confirmación 2:", pg.text_content(".cbox:not(.done)"))
    pg.click(".cbox:not(.done) .btn:not(.primary)")   # No al CV
    pg.wait_for_selector(".cbox:not(.done)", timeout=5000)
    print("confirmación 3:", pg.text_content(".cbox:not(.done)"))
    pg.click(".cbox:not(.done) .btn.primary")
    pg.wait_for_function("document.querySelector('#chat-stop').hidden", timeout=15000)
    pg.wait_for_timeout(400)
    r1 = pg.evaluate("window.__r1")
    print("r1:", json.dumps({k: v for k, v in r1.items() if k != "resultados"}, ensure_ascii=False), [(x["id"], x["estado"]) for x in r1["resultados"]])
    for k in ("__r2", "__r3", "__r4"):
        print(k, json.dumps(pg.evaluate("window." + k), ensure_ascii=False))
    r5 = pg.evaluate("window.__r5")
    print("r5:", json.dumps(r5, ensure_ascii=False)[:300])
    print("r6:", pg.evaluate("window.__r6"))
    print("pasos:", pg.eval_on_selector_all(".step", "els => els.map(e => e.className + ' | ' + e.textContent)"))
    print("texto bot:", pg.eval_on_selector_all(".msg.bot .seg", "els => els.map(e => e.textContent).filter(Boolean)"))
    print("enlaces en chat:", pg.eval_on_selector_all(".msg.bot a", "els => els.map(e => e.getAttribute('href'))"))
    print("notas:", pg.eval_on_selector_all(".msg.bot .chatnote", "els => els.map(e => e.textContent)"))
    print("pensando visible al final:", pg.eval_on_selector_all(".think", "els => els.map(e => !e.hidden)"))
    w = pg.evaluate("window.__writes")
    for x in w:
        print("write:", json.dumps(x, ensure_ascii=False)[:260])
    calls = pg.evaluate("window.__sampleCalls")
    c0 = calls[0]
    print("herramientas:", c0["tools"], "| cache:", c0["cache"], "| tier:", c0["modelTier"])
    inst = c0["input"][0]["content"]
    print("instrucciones (inicio):", inst[:120].replace("\n", " "))
    estado = json.loads(inst.split("Estado del tablero ahora (JSON):\n")[1])
    print("contexto tablero:", [(x["id"], x["columna"], x.get("fuera_de_linkedin")) for x in estado["tablero"]])
    print("contexto candidatas:", [(x["id"], x["estado"]) for x in estado["candidatas_ultimos_7_dias"]], "| linkedin:", estado["linkedin"])
    print("turnos:", [t["role"] for t in c0["input"]])
    pg.screenshot(path=SHOTS + "/c3-respuesta.png", full_page=True)

    # Segundo mensaje: la conversación lleva la respuesta anterior con las acciones
    pg.evaluate("window.__chatScript = 'eco'")
    pg.fill("#chat-in", "gracias")
    pg.click("#chat-send")
    pg.wait_for_function("window.__sampleCalls.length >= 3 || (window.__sampleCalls.length >= 2 && document.querySelector('#chat-stop').hidden)", timeout=10000)
    pg.wait_for_timeout(300)
    calls = pg.evaluate("window.__sampleCalls")
    c1 = calls[-1]
    print("turnos 2º mensaje:", [t["role"] for t in c1["input"]])
    print("respuesta guardada:", c1["input"][2]["content"][-260:].replace("\n", " "))
    print("fit (sample.json):", "Ofertas (JSON)" in (pg.evaluate("window.__prompt") or ""))

    # Detener
    pg.evaluate("window.__chatScript = 'stop'")
    pg.fill("#chat-in", "algo largo")
    pg.press("#chat-in", "Enter")
    pg.wait_for_selector("#chat-stop:not([hidden])")
    pg.wait_for_timeout(300)
    pg.click("#chat-stop")
    pg.wait_for_function("document.querySelector('#chat-stop').hidden", timeout=5000)
    print("tras detener:", pg.eval_on_selector_all(".msg.bot", "els => els[els.length - 1].textContent"))

    # Por día: la búsqueda del chat
    pg.click("#tab-por-dia")
    pg.wait_for_timeout(200)
    print("por día:", pg.eval_on_selector_all(".block h3", "els => els.map(e => e.textContent)")[:3])
    # Tablero: enlaces y aviso de CV
    pg.click("#tab-tablero")
    pg.wait_for_timeout(200)
    print("enlaces tarjetas:", pg.eval_on_selector_all(".card a.ext", "els => els.map(e => e.textContent)"))
    print("tarjetas:", pg.eval_on_selector_all(".card", "els => els.map(e => e.dataset.id + ':' + (e.closest('.col') || {}).dataset.col)"))
    # Pedir CV desde el detalle
    pg.click("#cv-9048050622")
    pg.wait_for_timeout(200)
    print("detalle sin CV:", pg.text_content("#dt-body .empty")[:80])
    pg.click("#sol-open")
    print("foco en nota:", pg.evaluate("document.activeElement.id"))
    pg.fill("#sol-nota", "Destaca pagos")
    pg.click("#sol-send")
    pg.wait_for_timeout(300)
    print("solicitud:", json.dumps([x for x in pg.evaluate("window.__writes") if x[1].startswith("solicitudes/")], ensure_ascii=False)[:400])
    print("caja tras pedir:", pg.text_content(".solbox"))
    print("foco tras pedir:", pg.evaluate("document.activeElement.id"))
    pg.screenshot(path=SHOTS + "/c4-pedido.png")
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(200)
    print("aviso en tarjeta:", pg.eval_on_selector_all(".solb", "els => els.map(e => e.textContent)"))
    pg.click("#cv-9048050622")
    pg.click("#sol-cancel-9048050622")
    pg.wait_for_timeout(300)
    print("tras cancelar:", pg.text_content(".solbox")[:60], "| aviso:", pg.eval_on_selector_all(".solb", "els => els.length"))
    b.close()

    # Sin permiso para Claude
    b, pg = page(p)
    pg.goto("file://" + PAGE + "#chat")
    pg.wait_for_timeout(400)
    pg.evaluate("window.__chatScript = 'notgranted'")
    pg.fill("#chat-in", "hola")
    pg.press("#chat-in", "Enter")
    pg.wait_for_timeout(600)
    print("sin permiso:", pg.text_content("#chat-help"), "| enviar deshabilitado:", pg.is_disabled("#chat-send"), "| nota:", pg.eval_on_selector_all(".chatnote", "els => els.map(e => e.textContent)"))
    b.close()

    # Sin herramientas en esta vista
    b, pg = page(p, pre="window.__noTools = true;")
    pg.goto("file://" + PAGE + "#chat")
    pg.wait_for_timeout(400)
    print("ayuda sin herramientas:", pg.text_content("#chat-help")[-110:])
    pg.click("#chat-sugs .chip")
    pg.wait_for_function("window.__sampleCalls.length >= 1 && document.querySelector('#chat-stop').hidden", timeout=5000)
    c = pg.evaluate("window.__sampleCalls")[0]
    print("sin herramientas → tools:", c["tools"], "| regla:", "no tienes herramientas" in c["input"][0]["content"])
    b.close()

    # Como en el tablero real: el estado del conector no llegó (error al vigilar) y el chat busca 2 días
    for err in ("upstream_error", "approval_required"):
        b, pg = page(p, pre="window.__watchErr = '%s'; window.__estadoErr = %s;" % (err, "'approval_required'" if err == "approval_required" else "null"))
        pg.goto("file://" + PAGE + "#chat")
        pg.wait_for_timeout(500)
        print("[%s] franja antes:" % err, pg.text_content("#st-pill"))
        pg.evaluate("window.__chatScript = 'buscar2'")
        pg.fill("#chat-in", "busca senior pm de 2 días")
        pg.press("#chat-in", "Enter")
        pg.wait_for_function("window.__rb !== undefined", timeout=20000)
        rb = pg.evaluate("window.__rb")
        print("[%s] contexto linkedin:" % err, json.loads(pg.evaluate("window.__ctx"))["linkedin"])
        print("[%s] resultado:" % err, rb if isinstance(rb, str) else json.dumps({k: v for k, v in rb.items() if k != "resultados"}, ensure_ascii=False))
        print("[%s] llamadas:" % err, [(c[0], c[1].get("dias")) for c in pg.evaluate("window.__calls")])
        print("[%s] franja después:" % err, pg.text_content("#st-pill"), "| paso:", pg.eval_on_selector_all(".step", "els => els.map(e => e.textContent)"))
        b.close()

    # Móvil
    b, pg = page(p, 390, 800)
    pg.goto("file://" + PAGE + "#chat")
    pg.wait_for_timeout(400)
    pg.screenshot(path=SHOTS + "/c5-movil.png", full_page=True)
    print("desborde móvil:", pg.evaluate("document.documentElement.scrollWidth > window.innerWidth"))
    b.close()

print("ERRORES:", errors or "ninguno")
sys.exit(1 if errors else 0)
