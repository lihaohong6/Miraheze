from services.daily_visitors_chart import build_rows
from services.json_page import JsonPage

CHART_DATA_PAGE = "Data:Daily_page_views.data"

COLUMN_SOURCES = {
    'matomo': "User:PetraMagnaBot/matomo_page_views.json",
    'cf': "User:PetraMagnaBot/cf_page_views.json",
}


def update_daily_page_views_chart():
    page = JsonPage(CHART_DATA_PAGE)
    if not page.page.exists():
        raise ValueError(f"{CHART_DATA_PAGE} does not exist. Create it with a schema first.")
    fields = [field['name'] for field in page.data['schema']['fields']]
    sources = {name: JsonPage(title).data for name, title in COLUMN_SOURCES.items()}
    page.data['data'] = build_rows(fields, sources)
    page.save()


if __name__ == "__main__":
    update_daily_page_views_chart()
