from itertools import groupby

from pywikibot import Page, Site

from communities.wiki_db import db_fetch
from utils.general_utils import save_json_page
from utils.wiki_scanner import run_wiki_scanner_query


def build_top_wikis_data() -> dict:
    rows = run_wiki_scanner_query("top_wikis_per_extension")
    item_ids = db_fetch()
    wikis: dict[str, dict[str, str]] = {}
    extensions: dict[str, list[str]] = {}
    for ext, group in groupby(rows, key=lambda row: row[0]):
        dbs = []
        for _, db, site_name in group:
            dbs.append(db)
            if db not in wikis:
                wiki = {"name": site_name}
                if db in item_ids:
                    wiki["item"] = item_ids[db]
                wikis[db] = wiki
        extensions[ext] = dbs
    return {
        "wikis": dict(sorted(wikis.items())),
        "extensions": extensions,
    }


def main():
    s = Site("communities", "communities")
    s.login()
    p = Page(s, "Module:TopWikisByExtension/data.json")
    save_json_page(p, build_top_wikis_data(),
                   summary="update top wikis per extension")


if __name__ == '__main__':
    main()
