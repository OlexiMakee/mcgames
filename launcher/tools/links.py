"""Are the pages of other companies in recipes/links.json still there? GitHub asks once a week.

Only "not found" counts. Apple also answers scripts with 403 or 429 when it is asked too often; that says nothing about
the page."""

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

GONE = (404, 410)


def answer(url):
    try:
        with urllib.request.urlopen(
            urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30
        ) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except OSError as e:
        return type(e).__name__


if __name__ == "__main__":
    links = json.loads((Path(__file__).parent.parent / "recipes/links.json").read_text("utf-8"))
    answers = {url: answer(url) for part in links.values() for url in part.values()}
    for url, code in answers.items():
        print(code, url)
    sys.exit(any(code in GONE for code in answers.values()))
