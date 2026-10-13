from enum import Enum
from typing import Callable, Iterable, Protocol

import requests
from airium import Airium

from communities.list_wikis import get_wiki_name_column
from utils.general_utils import headers

TABLE_CLASSES = "wikitable sortable"


class UsageLevel(Enum):
    UNUSED = ("Completely unused", "No stored data and no queries. The extension can be disabled outright.")
    WRITE_ONLY = ("Write only", "Data is stored but never queried. Disabling the extension outright would "
                                "cause errors on pages that store data.")
    # Wikis with queries but no stored data also land here since disabling the
    # extension would break those queries.
    READ_WRITE = ("Read and write", "Stored data is queried.")

    def __init__(self, label: str, description: str):
        self.label = label
        self.description = description


def classify(has_writes: bool, has_reads: bool) -> UsageLevel:
    if has_reads:
        return UsageLevel.READ_WRITE
    if has_writes:
        return UsageLevel.WRITE_ONLY
    return UsageLevel.UNUSED


class ScannedWiki(Protocol):
    db_name: str
    state: str
    error: str | None

    @property
    def level(self) -> UsageLevel: ...


def api_get(session: requests.Session, url: str, params: dict) -> dict:
    response = session.get(url + "/w/api.php", params=params | {'format': 'json'}, headers=headers, timeout=30)
    response.raise_for_status()
    return response.json()


def count_search_hits(session: requests.Session, url: str, search: str, namespaces: str) -> int | None:
    response = api_get(session, url, {
        'action': 'query',
        'list': 'search',
        'srsearch': search,
        'srnamespace': namespaces,
        'srwhat': 'text',
        'srlimit': 1,
        'srprop': '',
        'srinfo': 'totalhits',
    })
    if 'error' in response:
        return None
    return response['query']['searchinfo']['totalhits']


def make_source_search(session: requests.Session, url: str) -> Callable[[str], str]:
    # CirrusSearch only searches wikitext with insource:, while the default
    # MySQL search backend indexes wikitext directly.
    extensions = api_get(session, url, {
        'action': 'query',
        'meta': 'siteinfo',
        'siprop': 'extensions',
    })['query']['extensions']
    has_cirrus = any(e.get('name') == 'CirrusSearch' for e in extensions)
    return lambda term: f'insource:"{term}"' if has_cirrus else f'"{term}"'


def format_count(value: int | None) -> str:
    return "?" if value is None else str(value)


def render_usage_report[T: ScannedWiki](extension: str, results: Iterable[T], columns: list[str],
                                        row: Callable[[T], list[str]],
                                        level_text: dict[UsageLevel, tuple[str, str]] | None = None) -> str:
    # level_text overrides the (label, description) of levels whose default
    # wording only fits extensions that store data
    level_text = level_text or {}

    def label(level: UsageLevel) -> str:
        return level_text.get(level, (level.label, level.description))[0]

    def description(level: UsageLevel) -> str:
        return level_text.get(level, (level.label, level.description))[1]

    results = list(results)
    scanned = [u for u in results if u.error is None]
    failed = [u for u in results if u.error is not None]

    summary = ", ".join(f"{sum(1 for u in scanned if u.level == level)} {label(level).lower()}"
                        for level in reversed(UsageLevel))
    sections = [f"{len(scanned)} {extension} wikis scanned: {summary}. {len(failed)} failed to scan."]

    for level in reversed(UsageLevel):
        wikis = [u for u in scanned if u.level == level]
        if not wikis:
            sections.append(f"== {label(level)} (0) ==\n{description(level)}\n\nNone.")
            continue
        a = Airium(base_indent="")
        with a.table(klass=TABLE_CLASSES):
            with a.tr():
                a.th(_t="Wiki")
                a.th(_t="State")
                for column in columns:
                    a.th(_t=column)
            for u in wikis:
                with a.tr():
                    a.td(_t=get_wiki_name_column(u.db_name))
                    a.td(_t=u.state)
                    for value in row(u):
                        a.td(_t=value)
        sections.append(f"== {label(level)} ({len(wikis)}) ==\n{description(level)}\n{a}")

    if failed:
        a = Airium(base_indent="")
        with a.table(klass=TABLE_CLASSES):
            with a.tr():
                a.th(_t="Wiki")
                a.th(_t="State")
                a.th(_t="Error")
            for u in failed:
                with a.tr():
                    a.td(_t=get_wiki_name_column(u.db_name))
                    a.td(_t=u.state)
                    a.td(_t=f"<nowiki>{u.error}</nowiki>")
        sections.append(f"== Failed to scan ({len(failed)}) ==\n{a}")

    return "\n\n".join(sections)
