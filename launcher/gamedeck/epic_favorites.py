"""The games in the Favourites of the signed-in Epic account, as JSON: [[namespace, item number]].

legendary has the sign-in but no command for this, so this asks Epic with legendary's own session, in a process of its
own: the launcher itself does not need all of legendary in memory."""

import json

from legendary.core import LegendaryCore

COLLECTION = "/library/api/public/collection/EGS_STATIC_FAV_COLLECTION/item/account/"


def pages(ask):
    """ask(cursor) -> one answer of Epic. It hands out a long list in parts, as it does with the library."""
    out, cursor = [], None
    while True:
        d = ask(cursor)
        out += [[x["sandbox"], x["catalogId"]] for x in d["records"]]
        cursor = (d.get("responseMetadata") or {}).get("nextCursor")
        if not cursor:
            return out


def main():
    core = LegendaryCore()
    if not core.login():
        raise SystemExit("not signed in")
    url = "https://" + core.egs._library_host + COLLECTION + core.egs.user["account_id"]

    def ask(cursor):
        r = core.egs.session.get(url, params={"cursor": cursor} if cursor else {}, timeout=20)
        r.raise_for_status()
        return r.json()

    print(json.dumps(pages(ask)))


if __name__ == "__main__":
    main()
