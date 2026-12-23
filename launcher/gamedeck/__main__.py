"""Command line: python -m gamedeck <command>. JSON on stdout, exit 1 on a refused action."""

import argparse
import json
import sys

from . import reports, setup
from .server import serve
from .service import Service


def run_setup():
    """Progress for the terminal; the window has its own."""
    last = [None]

    def report(step, done, total):
        now = (step, 10 * done // total if total else None)
        if now != last[0]:
            last[0] = now
            print("  %s%s" % (step, "" if now[1] is None else " %d%%" % (10 * now[1])), flush=True)

    failed = setup.install(report)
    for name, ok in setup.state():
        print(
            "%s %s%s"
            % (
                "ok     " if ok and name not in failed else "missing",
                name,
                ": " + failed[name] if name in failed else "",
            )
        )
    return 1 if failed else 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="gamedeck")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("serve", help="API for the window; prints port and token")
    sub.add_parser("state", help="library, hardware and open suggestions")
    sub.add_parser("refresh", help="update the library and web evidence now")
    sub.add_parser("setup", help="install or repair Whisky, Wine, DXMT, Windows Steam")
    sub.add_parser("hud", help="show or hide the numbers over the running game")
    for name, text in (
        ("game", "profile, evidence and history of one game"),
        ("launch", "apply profile and play"),
        ("apply", "write the profile into Whisky without playing"),
    ):
        sub.add_parser(name, help=text).add_argument("key", help="steam:<appid> or epic:<app name>")
    todo = sub.add_parser("reports", help="open bugs and wishes from the window, or close one")
    todo.add_argument("--done", metavar="ID")
    todo.add_argument("--note", default="", help="what was done")
    a = ap.parse_args(argv)
    if a.cmd == "reports":
        if a.done:
            reports.close(a.done, a.note)
        print(json.dumps(reports.opened(), ensure_ascii=False, indent=1))
        return 0
    if a.cmd == "setup":
        return run_setup()
    svc = Service(watch=a.cmd == "serve")
    if a.cmd == "serve":
        serve(svc)
        return 0
    try:
        out = {
            "state": svc.state,
            "refresh": lambda: svc.refresh(background=False),
            "hud": svc.toggle_overlay,
            "game": lambda: svc.game(a.key),
            "launch": lambda: svc.player.launch(a.key),
            "apply": lambda: svc.profiles.write(a.key),
        }[a.cmd]()
    except (RuntimeError, ValueError, KeyError) as e:
        print(json.dumps({"error": str(e)}))
        return 1
    print(json.dumps(out, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
