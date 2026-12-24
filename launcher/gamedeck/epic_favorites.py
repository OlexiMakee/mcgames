"""The Favourites of the signed-in Epic account. Without arguments: [[namespace, item number]] as JSON. With
add|remove <namespace> <item number> <app name>, any number of times: changes them.

legendary has the sign-in but no command for this, so this asks Epic with legendary's own session, in a process of its
own: the launcher itself does not need all of legendary in memory."""

import json
import sys

from legendary.core import LegendaryCore

COLLECTION = "/library/api/public/collection/EGS_STATIC_FAV_COLLECTION/item/account/"


def pages(ask):
    """ask(cursor) -> one answer of Epic. It hands out a long list in parts, as it does with the library.
    -> [[namespace, item number, app name]], without a name where the mark was made without one."""
    out, cursor = [], None
    while True:
        d = ask(cursor)
        out += [[x["sandbox"], x["catalogId"], x.get("artifactId", "")] for x in d["records"]]
        cursor = (d.get("responseMetadata") or {}).get("nextCursor")
        if not cursor:
            return out


def changes(have, wanted):
    """-> [(what, path)] that Epic still has to do. A mark is taken away under the very name it was made with: Epic
    answers 404 to any other, and half of the marks have no name at all."""
    out = []
    for what, space, item, app in wanted:
        names = [x[2] for x in have if x[:2] == [space, item]]
        for name in names if what == "remove" else [] if names else [app]:
            out.append((what, "/sandbox/%s/catalog/%s" % (space, item) + ("/artifact/" + name if name else "")))
    return out


def main(args):
    core = LegendaryCore()
    if not core.login():
        raise SystemExit("not signed in")
    url, web = "https://" + core.egs._library_host + COLLECTION + core.egs.user["account_id"], core.egs.session

    def ask(cursor):
        r = web.get(url, params={"cursor": cursor} if cursor else {}, timeout=20)
        r.raise_for_status()
        return r.json()

    have = pages(ask)
    for what, path in changes(have, zip(*[iter(args)] * 4, strict=True)):
        (web.post if what == "add" else web.delete)(url + path, timeout=20).raise_for_status()
    if not args:
        print(json.dumps([x[:2] for x in have]))


if __name__ == "__main__":
    main(sys.argv[1:])
