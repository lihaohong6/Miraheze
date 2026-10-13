from itertools import groupby

from airium import Airium

from communities.list_wikis import TABLE_CLASSES, get_wiki_name_column
from utils.general_utils import save_page, save_communities_page
from utils.wiki_scanner import run_wiki_scanner_query


def list_top_wikis_by_extension() -> str:
    rows = run_wiki_scanner_query("top_wikis_by_extension")
    sections = []
    for ext, wikis in groupby(rows, key=lambda row: row[0]):
        a = Airium(base_indent="")
        with a.table(klass=TABLE_CLASSES):
            with a.tr():
                a.th(_t="Name")
                a.th(_t="Active users")
                a.th(_t="Article count")
            for _, db, active_users, articles in wikis:
                with a.tr():
                    a.td(_t=get_wiki_name_column(db))
                    a.td(_t=str(active_users))
                    a.td(_t=str(articles))
        sections.append(f"== {ext} ==\n{a}")
    return "\n\n".join(sections)


if __name__ == '__main__':
    save_communities_page("User:PetraMagna/extensions", list_top_wikis_by_extension())
