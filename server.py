"""
LIZZY - servidor local opcional.

Sirve la página del chatbot (index.html) y, si hay una clave de API de Claude,
responde las preguntas abiertas con IA a través de /api/chat.
Sin clave, el chatbot funciona igual con su guía de temas.

Uso:
    pip install -r requirements.txt
    python server.py

Variables de entorno opcionales:
    ANTHROPIC_API_KEY   clave de API de Claude (o escríbela en clave_api.txt)
    LIZZY_MODEL         modelo a usar (por defecto claude-opus-5-5)
    LIZZY_PORT          puerto (por defecto 8000)
    LIZZY_HOST          interfaz (por defecto 127.0.0.1; usa 0.0.0.0 para la red local)
"""

import json
import os
import sys
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE = Path(__file__).resolve().parent
MODEL = os.environ.get("LIZZY_MODEL", "claude-opus-5-5")
PORT = int(os.environ.get("LIZZY_PORT", "8000"))
HOST = os.environ.get("LIZZY_HOST", "127.0.0.1")
MAX_TURNS = 8
MAX_CHARS = 2000

SYSTEM_PROMPT = (BASE / "lizzy_prompt.txt").read_text(encoding="utf-8")


def load_key():
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key:
        f = BASE / "clave_api.txt"
        if f.exists():
            key = f.read_text(encoding="utf-8").strip()
    return key or None


API_KEY = load_key()
client = None
if API_KEY:
    try:
        import anthropic

        client = anthropic.Anthropic(api_key=API_KEY, max_retries=2, timeout=90.0)
    except ImportError:
        print("Aviso: falta la librería 'anthropic'. Ejecuta: pip install -r requirements.txt")
        print("LIZZY funcionará solo con la guía de temas.")


def clean_messages(raw):
    """Valida el historial que envía la página: roles válidos, textos cortos, empieza y termina en 'user'."""
    msgs = []
    for m in raw if isinstance(raw, list) else []:
        role = m.get("role") if isinstance(m, dict) else None
        content = m.get("content") if isinstance(m, dict) else None
        if role in ("user", "assistant") and isinstance(content, str) and content.strip():
            msgs.append({"role": role, "content": content.strip()[:MAX_CHARS]})
    msgs = msgs[-MAX_TURNS:]
    while msgs and msgs[0]["role"] != "user":
        msgs.pop(0)
    # Une turnos consecutivos del mismo rol
    merged = []
    for m in msgs:
        if merged and merged[-1]["role"] == m["role"]:
            merged[-1]["content"] += "\n\n" + m["content"]
        else:
            merged.append(dict(m))
    if not merged or merged[-1]["role"] != "user":
        return None
    return merged


def ask_claude(messages):
    import anthropic

    try:
        resp = client.beta.messages.create(
            model=MODEL,
            max_tokens=4096,  # respuestas de chat cortas
            system=SYSTEM_PROMPT,
            output_config={"effort": "low"},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=messages,
        )
    except anthropic.AuthenticationError:
        return 401, {"code": "auth"}
    except anthropic.PermissionDeniedError:
        return 403, {"code": "auth"}
    except anthropic.RateLimitError:
        return 429, {"code": "rate_limited"}
    except anthropic.APIStatusError as e:
        print(f"Error de la API ({e.status_code}): {e.message}")
        return 502, {"code": "upstream_error"}
    except anthropic.APIConnectionError:
        return 503, {"code": "offline"}

    if resp.stop_reason == "refusal":
        return 422, {"code": "refused"}
    text = "".join(b.text for b in resp.content if b.type == "text").strip()
    if not text:
        return 502, {"code": "upstream_error"}
    return 200, {"text": text, "truncated": resp.stop_reason == "max_tokens"}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(BASE), **kw)

    def _json(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.split("?")[0] == "/api/health":
            return self._json(200, {"ok": True, "ai": client is not None, "model": MODEL if client else None})
        # No servir archivos sensibles
        if any(x in self.path for x in ("clave_api", "server.py", ".env")):
            return self._json(404, {"code": "not_found"})
        return super().do_GET()

    def do_POST(self):
        if self.path.split("?")[0] != "/api/chat":
            return self._json(404, {"code": "not_found"})
        if client is None:
            return self._json(503, {"code": "not_configured"})
        try:
            length = min(int(self.headers.get("Content-Length", "0")), 100_000)
            data = json.loads(self.rfile.read(length) or b"{}")
        except (ValueError, json.JSONDecodeError):
            return self._json(400, {"code": "bad_request"})
        messages = clean_messages(data.get("messages"))
        if not messages:
            return self._json(400, {"code": "bad_request"})
        status, payload = ask_claude(messages)
        if payload.get("code") == "refused":
            status = 422
        return self._json(status, payload)

    def log_message(self, fmt, *args):
        if "/api/" in (args[0] if args else ""):
            sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))


def main():
    url = f"http://{'localhost' if HOST in ('127.0.0.1', '0.0.0.0') else HOST}:{PORT}/"
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    print("LIZZY está funcionando en", url)
    print("IA:", f"activada ({MODEL})" if client else "desactivada (solo guía de temas). Añade tu clave en clave_api.txt para activarla.")
    print("Para detener, cierra esta ventana o pulsa Ctrl+C.")
    if os.environ.get("LIZZY_NO_BROWSER") != "1":
        try:
            webbrowser.open(url)
        except Exception:
            pass
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
