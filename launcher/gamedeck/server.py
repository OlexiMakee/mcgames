"""Local JSON API for the window. Loopback only; every call needs the per-start token."""
import json
import secrets
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .paths import WEB
from .store import event

TYPES = {".ttf": "font/ttf", ".html": "text/html", ".js": "text/javascript", ".css": "text/css"}
KNOWN = {"not_installed", "other_game", "steam_did_not_start", "game_is_running", "epic_sign_in", "bad_code", "bad_settings",
         "language_loading", "epic_busy", "component_missing", "kill_failed", "rockstar_failed",
         "windows_running", "setup_missing"}


def actions(svc):
    return {
        "launch": lambda b: svc.launch(b["key"], bool(b.get("replace"))),
        "install": lambda b: svc.install(b["key"]),
        "stop": lambda b: svc.stop_game(b.get("key")),
        "display": lambda b: svc.set_display(b["key"], b["display"]),
        "kill_all": lambda b: svc.kill_all(),
        "moved": lambda b: svc.window_moved(b["key"], b["display"]),
        "stop_steam": lambda b: svc.stop_steam(),
        "files": lambda b: svc.show_files(b["key"]),
        "overlay": lambda b: svc.set_overlay(b["key"], bool(b["on"])),
        "hud": lambda b: svc.toggle_overlay(),
        "refresh": lambda b: svc.refresh(),
        "config": lambda b: svc.set_config(**b),
        "profile": lambda b: svc.set_user(b["key"], {"graphicsBackend": b["graphicsBackend"]}),
        "suggestion": lambda b: svc.decide(b["id"], bool(b["accept"])),
        "language": lambda b: svc.set_language(b["key"], b["language"]),
        "level": lambda b: svc.set_level(b["key"], b["level"]),
        "feedback": lambda b: svc.give_feedback(b["session"], b["rating"], b.get("problems", [])),
        "install_components": lambda b: svc.install_components(b["key"]),
        "vibration": lambda b: svc.set_vibration(b["key"], bool(b["on"])),
        "setup": lambda b: svc.install_setup(),
        "open_steam": lambda b: svc.open_steam(),
        "mic": lambda b: svc.set_mic(b["status"]),
        "mic_settings": lambda b: svc.open_mic_settings(),
        "epic_login": lambda b: svc.epic_login(b["code"]),
    }


def make(svc, port=0):
    token, acts = secrets.token_urlsafe(24), actions(svc)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def reply(self, code, body, ctype="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", ctype + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def allowed(self):
            # Host check stops DNS rebinding; the token stops other pages and programs.
            host = (self.headers.get("Host") or "").split(":")[0]
            return host == "127.0.0.1" and secrets.compare_digest(self.headers.get("X-Token") or "", token)

        def do_GET(self):
            u = urlparse(self.path)
            if not u.path.startswith("/api/"):
                f = WEB / (u.path.lstrip("/") or "index.html")
                if f.parent != WEB or not f.is_file():
                    return self.reply(404, {"error": "not_found"})
                return self.reply(200, f.read_bytes(), TYPES.get(f.suffix, "application/octet-stream"))
            if not self.allowed():
                return self.reply(403, {"error": "forbidden"})
            if u.path == "/api/state":
                return self.reply(200, svc.state())
            if u.path == "/api/live":
                return self.reply(200, svc.live())
            if u.path == "/api/game":
                try:
                    return self.reply(200, svc.game(parse_qs(u.query)["key"][0]))
                except KeyError:
                    return self.reply(404, {"error": "not_found"})
            self.reply(404, {"error": "not_found"})

        def do_POST(self):
            if not self.allowed():
                return self.reply(403, {"error": "forbidden"})
            act = acts.get(self.path.removeprefix("/api/"))
            if not act:
                return self.reply(404, {"error": "not_found"})
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                n = act(body)
                self.reply(200, {"ok": True, "result": n if isinstance(n, int) else None})
            except (RuntimeError, ValueError, KeyError, TypeError, StopIteration, OSError,
                    subprocess.SubprocessError) as e:
                code = str(e) if str(e) in KNOWN else "failed"
                if code == "failed":
                    event("error", action=self.path, error="%s: %s" % (type(e).__name__, str(e)[:300]))
                self.reply(400, {"error": code, "detail": str(e)[:300]})

    return ThreadingHTTPServer(("127.0.0.1", port), Handler), token


def serve(svc):
    httpd, token = make(svc)
    print(json.dumps({"port": httpd.server_address[1], "token": token}), flush=True)
    svc.refresh_if_stale()

    # The window holds our stdin; when it quits or crashes, stdin closes and we follow.
    threading.Thread(target=lambda: (sys.stdin.read(), httpd.shutdown()), daemon=True).start()
    httpd.serve_forever()
