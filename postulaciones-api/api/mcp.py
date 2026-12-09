"""Servidor MCP (Streamable HTTP, sin sesiones) del conector "Postulaciones".

URL para claude.ai:  https://<tu-proyecto>.vercel.app/mcp/<MCP_TOKEN>
(vercel.json la reescribe a /api/mcp?k=<MCP_TOKEN>). Sin el token correcto responde 404
y no toca LinkedIn. Las herramientas están en _conector.py.
"""
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse
import hmac
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _conector as con  # noqa: E402

VERSIONES = ("2025-06-18", "2025-03-26", "2024-11-05")
SERVIDOR = {"name": "postulaciones", "title": "Postulaciones", "version": "1.0.0"}
INSTRUCCIONES = (
    "Conector de búsqueda de empleo en LinkedIn (modo público, sin sesión) con límites anti-bloqueo: "
    "20–40 s entre peticiones, 50 al día y pausas largas ante un 429 o 999. Cada llamada a buscar_ofertas o "
    "ver_oferta hace como mucho 1 petición. Consulta estado_linkedin antes de una serie de llamadas. "
    "Si una respuesta trae resultado 'esperar' u 'ocupado', espera esperar_s segundos antes de repetir; "
    "si trae 'pausa', no insistas hasta la hora indicada. Si Apify está configurado, buscar_ofertas lo usa "
    "como plan B mientras LinkedIn está en pausa (fuente 'apify')."
)
MAX_BODY = 256 * 1024


def token_de(path):
    q = parse_qs(urlparse(path).query)
    if q.get("k"):
        return q["k"][0]
    m = re.search(r"/mcp/([A-Za-z0-9_-]+)", urlparse(path).path)
    return m.group(1) if m else ""


def autorizado(path):
    esperado = os.environ.get("MCP_TOKEN", "")
    dado = token_de(path)
    return bool(esperado) and len(esperado) >= 32 and hmac.compare_digest(dado.encode(), esperado.encode())


def _ok(mid, result):
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def _err(mid, code, message):
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}


def atender(msg, store_fn):
    """Un mensaje JSON-RPC -> respuesta (o None si es una notificación)."""
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or not isinstance(msg.get("method"), str):
        return _err(msg.get("id") if isinstance(msg, dict) else None, -32600, "Petición JSON-RPC inválida")
    mid, method, params = msg.get("id"), msg["method"], msg.get("params") or {}
    if "id" not in msg:
        return None  # notificaciones (notifications/initialized, cancelled…): sin respuesta
    if method == "initialize":
        pedida = params.get("protocolVersion") if isinstance(params, dict) else None
        return _ok(mid, {
            "protocolVersion": pedida if pedida in VERSIONES else VERSIONES[0],
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": SERVIDOR,
            "instructions": INSTRUCCIONES,
        })
    if method == "ping":
        return _ok(mid, {})
    if method == "tools/list":
        return _ok(mid, {"tools": [{k: v for k, v in t.items() if k != "fn"} for t in con.TOOLS]})
    if method == "tools/call":
        if not isinstance(params, dict) or not isinstance(params.get("name"), str):
            return _err(mid, -32602, "Falta el nombre de la herramienta")
        if params["name"] not in con.TOOLS_BY_NAME:
            return _err(mid, -32602, "Herramienta desconocida: " + params["name"])
        try:
            payload, es_error = con.llamar(params["name"], params.get("arguments"), store_fn())
        except Exception as e:  # Redis caído u otro fallo inesperado
            payload, es_error = {"error": "Fallo interno del conector ({}).".format(type(e).__name__)}, True
        texto = payload["error"] if es_error else json.dumps(payload, ensure_ascii=False)
        result = {"content": [{"type": "text", "text": texto}], "isError": es_error}
        if not es_error:
            result["structuredContent"] = payload
        return _ok(mid, result)
    return _err(mid, -32601, "Método no soportado: " + method)


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if not autorizado(self.path):
            return self._send(404, {"error": "no encontrado"})
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        if n <= 0 or n > MAX_BODY:
            return self._send(400, _err(None, -32700, "Cuerpo vacío o demasiado grande"))
        try:
            msg = json.loads(self.rfile.read(n).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            return self._send(400, _err(None, -32700, "JSON inválido"))
        if isinstance(msg, list):  # lotes (protocolo 2025-03-26)
            out = [r for r in (atender(m, con.almacen_desde_entorno) for m in msg) if r is not None]
            return self._send(200, out) if out else self._send(202, None)
        out = atender(msg, con.almacen_desde_entorno)
        return self._send(200, out) if out is not None else self._send(202, None)

    def do_GET(self):
        # Sin flujo SSE: este servidor solo responde a POST.
        if not autorizado(self.path):
            return self._send(404, {"error": "no encontrado"})
        self.send_response(405)
        self.send_header("Allow", "POST")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_DELETE(self):
        self.do_GET()

    def _send(self, code, payload):
        data = b"" if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        if payload is not None:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if data:
            self.wfile.write(data)

    def log_message(self, fmt, *args):
        # No escribir la URL (lleva el token) en los registros de Vercel.
        sys.stderr.write("mcp {} {}\n".format(self.command, args[1] if len(args) > 1 else ""))
