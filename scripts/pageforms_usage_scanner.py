from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import requests

from scripts.extension_usage import (UsageLevel, api_get, classify, count_search_hits, format_count,
                                     make_source_search, render_usage_report)
from utils.general_utils import save_communities_page
from utils.wiki_scanner import get_wiki_scanner_database

PAGEFORMS_WIKIS_QUERY = """
select w.db_name, w.url, w.state
from wiki_extensions e
join all_wikis w on w.db_name = e.db_name,
     json_each(e.data, '$.extensions') as t
where t.value = 'pageforms' and w.state != 'deleted'
order by w.db_name
"""

FORM_NAMESPACE = 106

# Ways for a reader to reach a form. Special:FormEdit links can point to a
# form without any parser function.
FORM_LINK_TERMS = ["forminput", "formlink", "formredlink", "queryformlink", "FormEdit"]
ARRAYMAP_TERMS = ["arraymap", "arraymaptemplate"]

LEVEL_TEXT = {
    UsageLevel.UNUSED: ("Completely unused", "No forms and no Page Forms parser functions. The extension can be "
                                             "disabled outright."),
    UsageLevel.WRITE_ONLY: ("Unreachable forms", "Forms exist or #arraymap is used, but no page links to a form. "
                                                 "Disabling the extension outright would break #arraymap calls."),
    UsageLevel.READ_WRITE: ("Forms in use", "Pages link to forms, set a default form or use #autoedit."),
}


@dataclass
class PageFormsUsage:
    db_name: str
    url: str
    state: str
    forms: int = 0
    # Search hit counts are summed over several terms, so a page matching
    # more than one term is counted more than once
    link_pages: int | None = None
    default_form_pages: int | None = None
    autoedit_pages: int | None = None
    arraymap_pages: int | None = None
    error: str | None = None

    @property
    def level(self) -> UsageLevel:
        has_writes = self.forms > 0 or (self.arraymap_pages or 0) > 0
        has_reads = (self.link_pages or 0) + (self.default_form_pages or 0) + (self.autoedit_pages or 0) > 0
        return classify(has_writes, has_reads)


def count_forms(session: requests.Session, url: str) -> int:
    count = 0
    params = {
        'action': 'query',
        'list': 'allpages',
        'apnamespace': FORM_NAMESPACE,
        'apfilterredir': 'nonredirects',
        'aplimit': 'max',
    }
    while True:
        response = api_get(session, url, params)
        if 'error' in response:
            raise RuntimeError(response['error'].get('info', response['error'].get('code')))
        count += len(response['query']['allpages'])
        if 'continue' not in response:
            return count
        params |= response['continue']


def sum_search_hits(session: requests.Session, url: str, searches: list[str]) -> int | None:
    counts = [count_search_hits(session, url, search, "*") for search in searches]
    if any(c is None for c in counts):
        return None
    return sum(counts)


def scan_wiki(db_name: str, url: str, state: str) -> PageFormsUsage:
    usage = PageFormsUsage(db_name, url, state)
    session = requests.Session()
    try:
        usage.forms = count_forms(session, url)

        source_search = make_source_search(session, url)
        usage.link_pages = sum_search_hits(session, url, [source_search(t) for t in FORM_LINK_TERMS])
        usage.default_form_pages = count_search_hits(session, url, source_search("default_form"), "*")
        usage.autoedit_pages = count_search_hits(session, url, source_search("autoedit"), "*")
        usage.arraymap_pages = sum_search_hits(session, url, [source_search(t) for t in ARRAYMAP_TERMS])
    except requests.exceptions.JSONDecodeError:
        usage.error = "non-JSON response (wiki not found?)"
    except Exception as e:
        usage.error = str(e)
    return usage


def main():
    wikis = get_wiki_scanner_database().execute(PAGEFORMS_WIKIS_QUERY).fetchall()
    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(lambda w: scan_wiki(*w), wikis))

    results.sort(key=lambda u: -u.forms)
    output = render_usage_report("Page Forms", results,
                                 ["Forms", "Form link pages", "Default form pages", "Autoedit pages",
                                  "Arraymap pages"],
                                 lambda u: [str(u.forms), format_count(u.link_pages),
                                            format_count(u.default_form_pages), format_count(u.autoedit_pages),
                                            format_count(u.arraymap_pages)],
                                 LEVEL_TEXT)
    save_communities_page("User:PetraMagna/pageforms", output)


if __name__ == '__main__':
    main()
