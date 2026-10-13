from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

import requests
from pywikibot import Page

from scripts.extension_usage import (UsageLevel, api_get, classify, count_search_hits, format_count,
                                     make_source_search, render_usage_report)
from utils.general_utils import save_page, save_communities_page
from utils.wiki_scanner import get_wiki_scanner_database

CARGO_WIKIS_QUERY = """
select w.db_name, w.url, w.state
from wiki_extensions e
join all_wikis w on w.db_name = e.db_name,
     json_each(e.data, '$.extensions') as t
where t.value = 'cargo' and w.state != 'deleted'
order by w.db_name
"""


@dataclass
class CargoUsage:
    db_name: str
    url: str
    state: str
    tables: list[str] = field(default_factory=list)
    # Table name to row count; None if the count query failed
    rows: dict[str, int | None] = field(default_factory=dict)
    # Some wikis do not grant runcargoqueries to anonymous users
    query_denied: bool = False
    # Pages calling #cargo_store, which errors if Cargo is disabled
    store_pages: int | None = None
    query_pages: int | None = None
    lua_pages: int | None = None
    error: str | None = None

    @property
    def total_rows(self) -> int | None:
        if self.query_denied:
            return None
        return sum(r for r in self.rows.values() if r is not None)

    @property
    def level(self) -> UsageLevel:
        has_writes = len(self.tables) > 0 or (self.total_rows or 0) > 0 or (self.store_pages or 0) > 0
        # Lua modules using mw.ext.cargo are treated as reads since most of them
        # call mw.ext.cargo.query.
        has_reads = (self.query_pages or 0) + (self.lua_pages or 0) > 0
        return classify(has_writes, has_reads)


def scan_wiki(db_name: str, url: str, state: str) -> CargoUsage:
    usage = CargoUsage(db_name, url, state)
    session = requests.Session()
    try:
        # Tables starting with an underscore (e.g. _pageData) are populated by
        # Cargo itself rather than by wiki pages
        tables = api_get(session, url, {'action': 'cargotables'}).get('cargotables', [])
        usage.tables = [t for t in tables if not t.startswith('_')]
        for table in usage.tables:
            response = api_get(session, url, {
                'action': 'cargoquery',
                'tables': table,
                'fields': 'COUNT(*)=c',
            })
            if response.get('error', {}).get('code') == 'permissiondenied':
                usage.query_denied = True
                break
            try:
                usage.rows[table] = int(response['cargoquery'][0]['title']['c'])
            except (KeyError, IndexError, ValueError):
                usage.rows[table] = None

        source_search = make_source_search(session, url)
        usage.store_pages = count_search_hits(session, url, source_search("cargo_store"), "*")
        usage.query_pages = count_search_hits(session, url, source_search("cargo_query"), "*")
        usage.lua_pages = count_search_hits(session, url, source_search("mw.ext.cargo"), "828")
    except requests.exceptions.JSONDecodeError:
        usage.error = "non-JSON response (wiki not found?)"
    except Exception as e:
        usage.error = str(e)
    return usage


def main():
    wikis = get_wiki_scanner_database().execute(CARGO_WIKIS_QUERY).fetchall()
    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(lambda w: scan_wiki(*w), wikis))

    results.sort(key=lambda u: -(u.total_rows or 0))
    output = render_usage_report("Cargo", results, ["Tables", "Rows", "Store pages", "Query pages", "Lua pages"],
                                 lambda u: [str(len(u.tables)), format_count(u.total_rows),
                                            format_count(u.store_pages), format_count(u.query_pages),
                                            format_count(u.lua_pages)])
    save_communities_page("User:PetraMagna/cargo", output)


if __name__ == '__main__':
    main()
