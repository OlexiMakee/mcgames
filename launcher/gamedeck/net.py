"""Requests to public services: text, JSON and files, without anything about the person in them."""

import hashlib
import json
import time
import urllib.error
import urllib.parse
import urllib.request

from .paths import CACHE

# Generic agent on purpose: never identify the user to outside services.
UA = {"User-Agent": "Mozilla/5.0 (gamedeck)"}


def get_text(url, timeout=25, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503) or i == tries - 1:
                raise
        except urllib.error.URLError, TimeoutError:
            if i == tries - 1:
                raise
        time.sleep(4 * (i + 1))


def get_bytes(url, timeout=60):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def get_json(url, **kw):
    return json.loads(get_text(url, **kw))


def query(base, **params):
    return get_json(base + "?" + urllib.parse.urlencode(params))


def fetch(url, dest, sha256=None, progress=lambda done, total: None):
    """A file over HTTPS. A cut-off or changed one is never kept."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    part, seen = dest.with_name(dest.name + ".part"), hashlib.sha256()
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r, part.open("wb") as f:
        size, got = int(r.headers.get("Content-Length") or 0), 0
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
            seen.update(chunk)
            got += len(chunk)
            progress(got, size)
    if size and got != size or sha256 and seen.hexdigest() != sha256:
        part.unlink()
        raise OSError("%s: broken or changed download, %d of %d bytes" % (dest.name, got, size))
    part.replace(dest)
    return dest


def installer(item, progress):
    """A pinned file: {url, sha256}."""
    return fetch(item["url"], CACHE / "installers" / item["url"].rsplit("/", 1)[1], item.get("sha256"), progress)
