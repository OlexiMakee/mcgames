"""Local JSON API for the window. Loopback only; every call needs the per-start token."""

import json
import secrets
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import remove, reports
from .paths import WEB
from .store import event

TYPES = {".ttf": "font/ttf", ".html": "text/html", ".js": "text/javascript", ".css": "text/css"}
KNOWN = {
    "not_installed",
    "other_game",
    "no_answer",
    "steam_downloads",
    "steam_saves",
    "installer_did_not_start",
    "game_is_running",
    "epic_sign_in",
    "bad_code",
    "bad_settings",
    "language_loading",
    "epic_busy",
    "component_missing",
    "kill_failed",
    "rockstar_failed",
    "service_failed",
    "windows_running",
    "setup_missing",
    "uninstall_incomplete",
    "gog_sign_in",
    "gog_busy",
    "bad_gog_code",
    "client_missing",
    "remove_source",
    "download_runs",
    "uninstall_in_client",
    "epic_import",
    "sound_missing",
    "sound_failed",
    "downloads_denied",
    "toolkit_unknown",
    "toolkit_not_found",
    "whisky_open",
}


def actions(svc):
    return {
        "launch": lambda b: svc.player.launch(b["key"], bool(b.get("replace"))),
        "display": lambda b: svc.player.set_display(b["key"], b["display"]),
        "moved": lambda b: svc.player.window_moved(b["key"], b["display"]),
        "stop": lambda b: svc.running.stop(b.get("key")),
        "kill_all": lambda b: svc.running.kill_all(),
        "install": lambda b: svc.games.install(b["key"]),
        "uninstall": lambda b: svc.games.uninstall(b["key"]),
        "install_components": lambda b: svc.components.install(b["key"]),
        "setup": lambda b: svc.parts.install(),
        "toolkit": lambda b: svc.toolkit.install(),
        "toolkit_cancel": lambda b: svc.toolkit.cancel(),
        "profile": lambda b: svc.profiles.set_backend(b["key"], b["graphicsBackend"]),
        "category": lambda b: svc.set_category(b["key"], b["category"]),
        "favorite": lambda b: svc.favorites.set(b["key"], bool(b["on"])),
        "level": lambda b: svc.profiles.set_level(b["key"], b["level"]),
        "language": lambda b: svc.languages.choose(b["key"], b["language"]),
        "suggestion": lambda b: svc.learning.decide(b["id"], bool(b["accept"])),
        "feedback": lambda b: svc.learning.give_feedback(b["session"], b["rating"], b.get("problems", [])),
        "overlay": lambda b: svc.set_overlay(b["key"], bool(b["on"])),
        "hud": lambda b: svc.toggle_overlay(),
        "vibration": lambda b: svc.set_vibration(b["key"], bool(b["on"])),
        "sound": lambda b: svc.set_sound(b["key"], b["kind"], b["device"]),
        "sound_test": lambda b: svc.test_sound(b["kind"], b.get("device")),
        "files": lambda b: svc.show_files(b["key"]),
        "config": lambda b: svc.set_config(**b),
        "refresh": lambda b: svc.refresh(),
        "remove": lambda b: svc.remove(b["parts"]),
        "report": lambda b: reports.add(b["kind"], b["text"], b["where"]),
        "mic": lambda b: svc.set_mic(b["status"]),
        "remote": lambda b: svc.remote.tell(b["status"]),
        "remote_settings": lambda b: svc.remote.open_settings(),
        "mic_settings": lambda b: svc.open_mic_settings(),
        "open_client": lambda b: svc.clients.open(b["id"]),
        "shop": lambda b: svc.open_shop(b["key"]),
        "close_client": lambda b: svc.clients.close(b["id"]),
        "install_client": lambda b: svc.install_client(b["id"]),
        "epic_login": lambda b: svc.epic_login(b["code"]),
        "gog_login": lambda b: svc.gog_login(b["code"]),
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
            pages = {
                "/api/state": lambda: svc.state(),
                "/api/live": lambda: svc.live(),
                "/api/game": lambda: svc.game(parse_qs(u.query)["key"][0]),
                "/api/removal": lambda: remove.choices(),
                "/api/size": lambda: svc.size(parse_qs(u.query)["key"][0]),
            }
            if u.path not in pages:
                return self.reply(404, {"error": "not_found"})
            try:
                self.reply(200, pages[u.path]())
            except KeyError:
                self.reply(404, {"error": "not_found"})
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as e:
                # A store may be rewriting its file at this moment; the next poll reads it.
                self.reply(503, {"error": "failed", "detail": str(e)[:300]})

        def do_POST(self):
            if not self.allowed():
                return self.reply(403, {"error": "forbidden"})
            act = acts.get(self.path.removeprefix("/api/"))
            if not act:
                return self.reply(404, {"error": "not_found"})
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)) or b"{}")
                n = act(body)
                self.reply(200, {"ok": True, "result": n if isinstance(n, (int, dict)) else None})
            except (
                RuntimeError,
                ValueError,
                KeyError,
                TypeError,
                StopIteration,
                OSError,
                subprocess.SubprocessError,
            ) as e:
                code = str(e) if str(e) in KNOWN else "failed"
                if code == "failed":
                    event("error", action=self.path, error="%s: %s" % (type(e).__name__, str(e)[:300]))
                self.reply(400, {"error": code, "detail": str(e)[:300]})

    return ThreadingHTTPServer(("127.0.0.1", port), Handler), token


def serve(svc):
    httpd, token = make(svc)
    print(json.dumps({"port": httpd.server_address[1], "token": token}), flush=True)
    svc.refresh()  # Every start, in the background; pages about single games stay cached for two weeks

    # The window holds our stdin; when it quits or crashes, stdin closes and we follow.
    threading.Thread(target=lambda: (sys.stdin.read(), httpd.shutdown()), daemon=True).start()
    httpd.serve_forever()
    svc.keeper.leave()
