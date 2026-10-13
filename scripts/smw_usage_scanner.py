import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

import requests

from scripts.extension_usage import (UsageLevel, api_get, classify, count_search_hits, format_count,
                                     make_source_search, render_usage_report)
from utils.general_utils import save_communities_page
from utils.wiki_scanner import get_wiki_scanner_database

SMW_WIKIS_QUERY = """
select w.db_name, w.url, w.state
from wiki_extensions e
join all_wikis w on w.db_name = e.db_name,
     json_each(e.data, '$.extensions') as t
where t.value = 'semanticmediawiki' and w.state != 'deleted'
order by w.db_name
"""


@dataclass
class SmwUsage:
    db_name: str
    url: str
    state: str
    # User-defined property name to number of stored values. Predefined
    # properties (e.g. _MDAT) and imported vocabularies (e.g. Foaf:name) are
    # excluded because every SMW wiki has them.
    properties: dict[str, int] = field(default_factory=dict)
    subobjects: int = 0
    # Inline queries (#ask/#show) recorded by the query profiler
    queries: int = 0
    concepts: int = 0
    lua_pages: int | None = None
    error: str | None = None

    @property
    def used_properties(self) -> int:
        return sum(1 for count in self.properties.values() if count > 0)

    @property
    def total_values(self) -> int:
        return sum(self.properties.values())

    @property
    def level(self) -> UsageLevel:
        has_writes = self.total_values > 0 or self.subobjects > 0
        # Lua modules using mw.smw are treated as reads since most of them call
        # mw.smw.ask or mw.smw.getQueryResult.
        has_reads = self.queries + self.concepts + (self.lua_pages or 0) > 0
        return classify(has_writes, has_reads)


def get_user_properties(session: requests.Session, url: str) -> dict[str, int]:
    properties = {}
    offset = 0
    while True:
        response = api_get(session, url, {
            'action': 'smwbrowse',
            'browse': 'property',
            'params': json.dumps({'limit': 500, 'offset': offset, 'search': '', 'usageCount': True}),
        })
        if 'error' in response:
            raise RuntimeError(response['error'].get('info', response['error'].get('code')))
        for key, value in response['query'].items():
            if key.startswith('_') or ':' in key:
                continue
            properties[key] = int(value.get('usageCount') or 0)
        offset = response.get('query-continue-offset', 0)
        if not offset:
            return properties


def scan_wiki(db_name: str, url: str, state: str) -> SmwUsage:
    usage = SmwUsage(db_name, url, state)
    session = requests.Session()
    try:
        usage.properties = get_user_properties(session, url)
        info = api_get(session, url, {
            'action': 'smwinfo',
            'info': 'querycount|conceptcount|subobjectcount',
        })['info']
        usage.queries = info.get('querycount', 0)
        usage.concepts = info.get('conceptcount', 0)
        usage.subobjects = info.get('subobjectcount', 0)

        # Semantic Scribunto exposes SMW to Lua as mw.smw
        source_search = make_source_search(session, url)
        usage.lua_pages = count_search_hits(session, url, source_search("mw.smw"), "828")
    except requests.exceptions.JSONDecodeError:
        usage.error = "non-JSON response (wiki not found?)"
    except Exception as e:
        usage.error = str(e)
    return usage


def main():
    wikis = get_wiki_scanner_database().execute(SMW_WIKIS_QUERY).fetchall()
    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(lambda w: scan_wiki(*w), wikis))

    results.sort(key=lambda u: -u.total_values)
    output = render_usage_report("SMW", results,
                                 ["Properties", "Values", "Subobjects", "Queries", "Concepts", "Lua pages"],
                                 lambda u: [str(u.used_properties), str(u.total_values), str(u.subobjects),
                                            str(u.queries), str(u.concepts), format_count(u.lua_pages)])
    save_communities_page("User:PetraMagna/smw", output)


if __name__ == '__main__':
    main()
