import http.client
import json
import threading

import pytest

from gamedeck import server


class Fake:
    def __init__(self):
        self.calls = []
        self.player = self

    def live(self):
        return {"ok": 1}

    def launch(self, key, replace=False):
        self.calls.append(key)
        raise RuntimeError("not_installed")


@pytest.fixture
def api():
    svc = Fake()
    h, token = server.make(svc)
    threading.Thread(target=h.serve_forever, daemon=True).start()

    def req(method, path, body=None, **headers):
        c = http.client.HTTPConnection("127.0.0.1", h.server_address[1], timeout=5)
        c.request(method, path, body and json.dumps(body), headers)
        r = c.getresponse()
        return r.status, r.read()

    yield svc, token, req
    h.shutdown()


def test_token_and_host_are_required(api):
    svc, token, req = api
    assert req("GET", "/api/live")[0] == 403
    assert req("POST", "/api/launch", {"key": "k"})[0] == 403
    assert req("GET", "/api/live", **{"X-Token": token, "Host": "evil.example"})[0] == 403
    assert req("GET", "/api/live", **{"X-Token": token})[0] == 200
    assert svc.calls == []


def test_errors_are_codes(api):
    svc, token, req = api
    status, body = req("POST", "/api/launch", {"key": "k"}, **{"X-Token": token})
    assert status == 400 and json.loads(body)["error"] == "not_installed"


def test_static_files_stay_inside_web(api):
    req = api[2]
    assert req("GET", "/")[0] == 200
    assert req("GET", "/../data/config.json")[0] == 404


def test_a_failed_reading_is_an_answer_not_a_broken_connection(api):
    svc, token, req = api

    def broken():
        raise OSError("busy")

    svc.live = broken
    assert req("GET", "/api/live", **{"X-Token": token})[0] == 503


def test_page_asks_only_for_actions_that_exist():
    import re

    from gamedeck.paths import WEB

    code = "".join(p.read_text("utf-8") for p in WEB.glob("*.js"))
    asked = set(re.findall(r'\b(?:act|call)\("([a-z_]+)"', code)) - {"live", "state", "removal"}
    assert len(asked) > 15 and asked <= set(server.actions(None))


def test_every_page_module_is_served(api):
    import re

    req = api[2]
    names = re.findall(r'from "\./(\w+\.js)"', "".join(p.read_text("utf-8") for p in server.WEB.glob("*.js")))
    assert names and all(req("GET", "/" + n)[0] == 200 for n in set(names))
