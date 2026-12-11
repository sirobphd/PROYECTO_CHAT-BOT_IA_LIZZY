#!/usr/bin/env python3
"""LIZZY: servidor local con base de datos (SQLite).

- Sirve el chat (index.html) y la pantalla del administrador (admin.html).
- Guarda los temas del banco de respuestas y cada pregunta que reciben los ciudadanos.
- Solo usa la biblioteca estándar de Python 3.8 o superior: no hay que instalar nada.

Uso:  python server.py        (luego abre http://localhost:8000)
Variables opcionales: LIZZY_PORT (8000), LIZZY_HOST (127.0.0.1; 0.0.0.0 para la red local),
LIZZY_DB (lizzy.db en esta carpeta).
"""
import csv, hashlib, hmac, io, json, os, re, secrets, sqlite3, sys, threading, time
from datetime import datetime
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("LIZZY_DB") or os.path.join(BASE, "lizzy.db")
HOST = os.environ.get("LIZZY_HOST", "127.0.0.1")
PORT = int(os.environ.get("LIZZY_PORT", "8000"))
PUBLIC = {"/": "index.html", "/index.html": "index.html", "/admin": "admin.html", "/admin.html": "admin.html"}
CATS = {
    "lic": {"name": "Licencias y puntos", "tag": "LIC", "desc": "Obtener, renovar, canjear, puntos e infracciones"},
    "mul": {"name": "Multas y recursos", "tag": "MUL", "desc": "Valores, impugnaciones, apelaciones y consultas jurídicas"},
    "tra": {"name": "Trámites y operadoras", "tag": "TRA", "desc": "Turnos, cuenta propia, operadoras y ANTEscucha"},
}
SESSION_HOURS = 8
MAX_Q = 500

_lock = threading.Lock()
_sessions = {}      # token -> expiry
_rate = {}          # ip -> [timestamps]
_login_fail = {}    # ip -> [timestamps]


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def db():
    con = sqlite3.connect(DB_PATH, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con


def init_db():
    con = db()
    con.executescript("""
    CREATE TABLE IF NOT EXISTS temas(
      id TEXT PRIMARY KEY, cat TEXT NOT NULL, titulo TEXT NOT NULL, claves TEXT NOT NULL DEFAULT '[]',
      respuesta TEXT NOT NULL DEFAULT '', fuentes TEXT NOT NULL DEFAULT '[]', relacionados TEXT NOT NULL DEFAULT '[]',
      activo INTEGER NOT NULL DEFAULT 1, orden INTEGER NOT NULL DEFAULT 0, actualizado TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS preguntas(
      id INTEGER PRIMARY KEY AUTOINCREMENT, fecha TEXT NOT NULL, texto TEXT NOT NULL,
      tema_id TEXT, via TEXT NOT NULL DEFAULT 'texto', revisada INTEGER NOT NULL DEFAULT 0);
    CREATE INDEX IF NOT EXISTS ix_preg_fecha ON preguntas(fecha);
    CREATE TABLE IF NOT EXISTS config(clave TEXT PRIMARY KEY, valor TEXT NOT NULL);
    """)
    if con.execute("SELECT COUNT(*) FROM temas").fetchone()[0] == 0:
        seed = os.path.join(BASE, "kb_inicial.json")
        if os.path.exists(seed):
            with open(seed, encoding="utf-8") as f:
                data = json.load(f)
            for t in data["temas"]:
                con.execute("INSERT INTO temas(id,cat,titulo,claves,respuesta,fuentes,relacionados,activo,orden,actualizado) VALUES(?,?,?,?,?,?,?,1,?,?)",
                            (t["id"], t["cat"], t["titulo"], json.dumps(t["claves"], ensure_ascii=False), t["respuesta"],
                             json.dumps(t["fuentes"], ensure_ascii=False), json.dumps(t["relacionados"]), t.get("orden", 0), now()))
            print(f"Base de datos creada con {len(data['temas'])} temas iniciales.")
    con.commit()
    con.close()


def tema_dict(r):
    return {"id": r["id"], "cat": r["cat"], "titulo": r["titulo"], "claves": json.loads(r["claves"]),
            "respuesta": r["respuesta"], "fuentes": json.loads(r["fuentes"]), "relacionados": json.loads(r["relacionados"]),
            "activo": bool(r["activo"]), "orden": r["orden"], "actualizado": r["actualizado"]}


def hash_pw(pw, salt=None):
    salt = salt or secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), bytes.fromhex(salt), 200_000).hex()
    return f"{salt}${h}"


def check_pw(pw, stored):
    salt, _ = stored.split("$", 1)
    return hmac.compare_digest(hash_pw(pw, salt), stored)


def get_cfg(con, k):
    r = con.execute("SELECT valor FROM config WHERE clave=?", (k,)).fetchone()
    return r[0] if r else None


def slug(s):
    s = s.lower()
    for a, b in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u"), ("ñ", "n"), ("ü", "u")):
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:40] or "tema"


def clean_tema(body):
    """Valida y normaliza los datos de un tema que envía el administrador."""
    titulo = str(body.get("titulo", "")).strip()[:120]
    cat = body.get("cat")
    if not titulo:
        raise ValueError("El tema necesita un título.")
    if cat not in CATS:
        raise ValueError("Elige un área válida.")
    claves = [str(c).strip()[:80] for c in body.get("claves", []) if str(c).strip()][:80]
    if not claves:
        raise ValueError("Agrega al menos una palabra clave.")
    respuesta = str(body.get("respuesta", "")).strip()
    if not respuesta:
        raise ValueError("Escribe la respuesta.")
    if len(respuesta) > 40000:
        raise ValueError("La respuesta es demasiado larga.")
    respuesta = re.sub(r"(?is)<\s*(script|iframe|object|embed|style)\b.*?(</\s*\1\s*>|$)", "", respuesta)
    respuesta = re.sub(r"(?i)\son\w+\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)", "", respuesta)
    respuesta = re.sub(r"(?i)javascript:", "", respuesta)
    fuentes = []
    for f in body.get("fuentes", [])[:10]:
        l, u = str(f.get("l", "")).strip()[:120], str(f.get("u", "")).strip()[:500]
        if l and re.match(r"^https?://", u):
            fuentes.append({"l": l, "u": u})
    rel = [str(x) for x in body.get("relacionados", [])][:8]
    return {"titulo": titulo, "cat": cat, "claves": claves, "respuesta": respuesta, "fuentes": fuentes,
            "relacionados": rel, "activo": 1 if body.get("activo", True) else 0}


class Handler(SimpleHTTPRequestHandler):
    server_version = "LIZZY/2"

    def log_message(self, fmt, *args):
        pass

    # ---------- utilidades ----------
    def ip(self):
        return self.client_address[0]

    def is_local(self):
        return self.ip() in ("127.0.0.1", "::1", "::ffff:127.0.0.1")

    def send_json(self, obj, status=200, extra=None):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def err(self, msg, status=400):
        self.send_json({"error": msg}, status)

    def body(self):
        if "application/json" not in (self.headers.get("Content-Type") or ""):
            raise ValueError("Formato no válido.")
        n = int(self.headers.get("Content-Length") or 0)
        if n > 200_000:
            raise ValueError("Datos demasiado grandes.")
        return json.loads(self.rfile.read(n) or b"{}")

    def token(self):
        c = SimpleCookie(self.headers.get("Cookie") or "")
        return c["lizzy_admin"].value if "lizzy_admin" in c else None

    def is_admin(self):
        t = self.token()
        with _lock:
            exp = _sessions.get(t)
            if exp and exp > time.time():
                _sessions[t] = time.time() + SESSION_HOURS * 3600
                return True
            _sessions.pop(t, None)
        return False

    def new_session(self):
        t = secrets.token_urlsafe(32)
        with _lock:
            _sessions[t] = time.time() + SESSION_HOURS * 3600
        return {"Set-Cookie": f"lizzy_admin={t}; HttpOnly; SameSite=Strict; Path=/; Max-Age={SESSION_HOURS*3600}"}

    def limited(self, store, n, secs):
        with _lock:
            lst = [x for x in store.get(self.ip(), []) if x > time.time() - secs]
            store[self.ip()] = lst
            if len(lst) >= n:
                return True
            lst.append(time.time())
        return False

    # ---------- GET ----------
    def do_GET(self):
        u = urlparse(self.path)
        p = u.path
        if p == "/api/health":
            return self.send_json({"ok": True, "db": True})
        if p == "/api/kb":
            con = db()
            rows = con.execute("SELECT * FROM temas WHERE activo=1 ORDER BY cat, orden, titulo").fetchall()
            con.close()
            return self.send_json({"cats": CATS, "temas": [tema_dict(r) for r in rows]})
        if p == "/api/admin/estado":
            con = db()
            hay = get_cfg(con, "admin_pw") is not None
            con.close()
            return self.send_json({"configurado": hay, "sesion": self.is_admin(), "local": self.is_local()})
        if p.startswith("/api/admin/"):
            if not self.is_admin():
                return self.err("Inicia sesión.", 401)
            return self.admin_get(p, parse_qs(u.query))
        if p in PUBLIC:
            self.path = "/" + PUBLIC[p]
            return super().do_GET()
        if p.startswith("/assets/") and p.endswith((".jpg", ".png", ".svg")) and ".." not in p:
            return super().do_GET()
        self.send_error(404)

    def admin_get(self, p, qs):
        con = db()
        try:
            if p == "/api/admin/temas":
                rows = con.execute("SELECT * FROM temas ORDER BY cat, orden, titulo").fetchall()
                return self.send_json({"cats": CATS, "temas": [tema_dict(r) for r in rows]})
            if p == "/api/admin/preguntas":
                filtro = (qs.get("filtro") or ["todas"])[0]
                buscar = (qs.get("q") or [""])[0].strip()
                where, args = [], []
                if filtro == "sin":
                    where.append("tema_id IS NULL")
                if filtro == "pendientes":
                    where.append("revisada=0")
                if buscar:
                    where.append("texto LIKE ?")
                    args.append(f"%{buscar}%")
                sql = "SELECT * FROM preguntas" + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY id DESC LIMIT 500"
                rows = [dict(r) for r in con.execute(sql, args).fetchall()]
                hoy = datetime.now().strftime("%Y-%m-%d")
                st = con.execute("""SELECT COUNT(*) total, SUM(fecha LIKE ?) hoy, SUM(tema_id IS NULL) sin,
                                    SUM(revisada=0 AND tema_id IS NULL) pend FROM preguntas""", (hoy + "%",)).fetchone()
                top = [dict(r) for r in con.execute("""SELECT p.tema_id, t.titulo, COUNT(*) n FROM preguntas p
                        JOIN temas t ON t.id=p.tema_id GROUP BY p.tema_id ORDER BY n DESC LIMIT 5""").fetchall()]
                return self.send_json({"preguntas": rows, "stats": {k: (st[k] or 0) for k in ("total", "hoy", "sin", "pend")}, "top": top})
            if p == "/api/admin/preguntas.csv":
                rows = con.execute("""SELECT p.fecha, p.texto, p.via, COALESCE(t.titulo,'(sin respuesta)') tema, p.revisada
                                      FROM preguntas p LEFT JOIN temas t ON t.id=p.tema_id ORDER BY p.id""").fetchall()
                buf = io.StringIO()
                w = csv.writer(buf, delimiter=";")
                w.writerow(["fecha", "pregunta", "via", "tema respondido", "revisada"])
                for r in rows:
                    w.writerow([r["fecha"], r["texto"], r["via"], r["tema"], "si" if r["revisada"] else "no"])
                data = ("﻿" + buf.getvalue()).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/csv; charset=utf-8")
                self.send_header("Content-Disposition", 'attachment; filename="preguntas-lizzy.csv"')
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            return self.err("No encontrado.", 404)
        finally:
            con.close()

    # ---------- POST / PUT / DELETE ----------
    def do_POST(self):
        p = urlparse(self.path).path
        try:
            body = self.body()
        except Exception as e:
            return self.err(str(e) if isinstance(e, ValueError) else "Datos no válidos.")
        if p == "/api/preguntas":
            if self.limited(_rate, 30, 60):
                return self.err("Demasiadas preguntas seguidas.", 429)
            texto = str(body.get("texto", "")).strip()[:MAX_Q]
            if not texto:
                return self.err("Pregunta vacía.")
            tema = body.get("tema_id") or None
            via = body.get("via") if body.get("via") in ("texto", "voz") else "texto"
            con = db()
            if tema and not con.execute("SELECT 1 FROM temas WHERE id=?", (tema,)).fetchone():
                tema = None
            con.execute("INSERT INTO preguntas(fecha,texto,tema_id,via) VALUES(?,?,?,?)", (now(), texto, tema, via))
            con.commit()
            con.close()
            return self.send_json({"ok": True}, 201)
        if p == "/api/admin/configurar":
            con = db()
            try:
                if get_cfg(con, "admin_pw"):
                    return self.err("La contraseña ya fue creada.", 409)
                if not self.is_local():
                    return self.err("La contraseña inicial solo se crea desde la misma computadora del servidor.", 403)
                pw = str(body.get("password", ""))
                if len(pw) < 8:
                    return self.err("La contraseña debe tener al menos 8 caracteres.")
                con.execute("INSERT INTO config VALUES('admin_pw',?)", (hash_pw(pw),))
                con.commit()
            finally:
                con.close()
            return self.send_json({"ok": True}, extra=self.new_session())
        if p == "/api/admin/entrar":
            if self.limited(_login_fail, 8, 600):
                return self.err("Demasiados intentos. Espera unos minutos.", 429)
            con = db()
            stored = get_cfg(con, "admin_pw")
            con.close()
            if not stored or not check_pw(str(body.get("password", "")), stored):
                return self.err("Contraseña incorrecta.", 401)
            with _lock:
                _login_fail.pop(self.ip(), None)
            return self.send_json({"ok": True}, extra=self.new_session())
        if p == "/api/admin/salir":
            with _lock:
                _sessions.pop(self.token(), None)
            return self.send_json({"ok": True}, extra={"Set-Cookie": "lizzy_admin=; Path=/; Max-Age=0"})
        if not p.startswith("/api/admin/") or not self.is_admin():
            return self.err("Inicia sesión.", 401)
        con = db()
        try:
            if p == "/api/admin/temas":
                t = clean_tema(body)
                base_id = slug(t["titulo"])
                tid, i = base_id, 2
                while con.execute("SELECT 1 FROM temas WHERE id=?", (tid,)).fetchone():
                    tid, i = f"{base_id}-{i}", i + 1
                orden = con.execute("SELECT COALESCE(MAX(orden),0)+1 FROM temas WHERE cat=?", (t["cat"],)).fetchone()[0]
                self.save_tema(con, tid, t, orden, insert=True)
                return self.send_json({"ok": True, "id": tid}, 201)
            if p == "/api/admin/clave":
                stored = get_cfg(con, "admin_pw")
                if not check_pw(str(body.get("actual", "")), stored):
                    return self.err("La contraseña actual no es correcta.", 401)
                nueva = str(body.get("nueva", ""))
                if len(nueva) < 8:
                    return self.err("La nueva contraseña debe tener al menos 8 caracteres.")
                con.execute("UPDATE config SET valor=? WHERE clave='admin_pw'", (hash_pw(nueva),))
                con.commit()
                return self.send_json({"ok": True})
            return self.err("No encontrado.", 404)
        except ValueError as e:
            return self.err(str(e))
        finally:
            con.close()

    def save_tema(self, con, tid, t, orden, insert):
        vals = (t["cat"], t["titulo"], json.dumps(t["claves"], ensure_ascii=False), t["respuesta"],
                json.dumps(t["fuentes"], ensure_ascii=False), json.dumps(t["relacionados"]), t["activo"], now())
        if insert:
            con.execute("INSERT INTO temas(cat,titulo,claves,respuesta,fuentes,relacionados,activo,actualizado,id,orden) VALUES(?,?,?,?,?,?,?,?,?,?)", vals + (tid, orden))
        else:
            con.execute("UPDATE temas SET cat=?,titulo=?,claves=?,respuesta=?,fuentes=?,relacionados=?,activo=?,actualizado=? WHERE id=?", vals + (tid,))
        con.commit()

    def do_PUT(self):
        p = urlparse(self.path).path
        if not self.is_admin():
            return self.err("Inicia sesión.", 401)
        try:
            body = self.body()
        except Exception:
            return self.err("Datos no válidos.")
        con = db()
        try:
            m = re.match(r"^/api/admin/temas/([\w-]+)$", p)
            if m:
                if not con.execute("SELECT 1 FROM temas WHERE id=?", (m[1],)).fetchone():
                    return self.err("Ese tema ya no existe.", 404)
                self.save_tema(con, m[1], clean_tema(body), 0, insert=False)
                return self.send_json({"ok": True})
            m = re.match(r"^/api/admin/preguntas/(\d+)$", p)
            if m:
                con.execute("UPDATE preguntas SET revisada=? WHERE id=?", (1 if body.get("revisada") else 0, int(m[1])))
                con.commit()
                return self.send_json({"ok": True})
            return self.err("No encontrado.", 404)
        except ValueError as e:
            return self.err(str(e))
        finally:
            con.close()

    def do_DELETE(self):
        p = urlparse(self.path).path
        if not self.is_admin():
            return self.err("Inicia sesión.", 401)
        con = db()
        try:
            m = re.match(r"^/api/admin/temas/([\w-]+)$", p)
            if m:
                con.execute("DELETE FROM temas WHERE id=?", (m[1],))
                con.execute("UPDATE preguntas SET tema_id=NULL WHERE tema_id=?", (m[1],))
                for r in con.execute("SELECT id, relacionados FROM temas").fetchall():
                    rel = [x for x in json.loads(r["relacionados"]) if x != m[1]]
                    con.execute("UPDATE temas SET relacionados=? WHERE id=?", (json.dumps(rel), r["id"]))
                con.commit()
                return self.send_json({"ok": True})
            m = re.match(r"^/api/admin/preguntas/(\d+)$", p)
            if m:
                con.execute("DELETE FROM preguntas WHERE id=?", (int(m[1]),))
                con.commit()
                return self.send_json({"ok": True})
            return self.err("No encontrado.", 404)
        finally:
            con.close()


def main():
    os.chdir(BASE)
    init_db()
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    shown = "localhost" if HOST in ("127.0.0.1", "0.0.0.0") else HOST
    print(f"LIZZY está funcionando.\n  Chat:           http://{shown}:{PORT}\n  Administrador:  http://{shown}:{PORT}/admin\n"
          "Deja esta ventana abierta mientras uses LIZZY. Para detenerlo pulsa Ctrl+C.")
    if "--no-browser" not in sys.argv:
        try:
            import webbrowser
            webbrowser.open(f"http://localhost:{PORT}")
        except Exception:
            pass
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nLIZZY se detuvo.")


if __name__ == "__main__":
    main()
