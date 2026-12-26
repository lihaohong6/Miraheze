from datetime import date, timedelta

from services.json_page import JsonPage

CHART_DATA_PAGE = "Data:Daily_unique_visitors.data"

COLUMN_SOURCES = {
    'matomo': "User:PetraMagnaBot/matomo_unique_visitors.json",
    'cf': "User:PetraMagnaBot/cf_unique_visitors.json",
}


def build_rows(fields: list[str], sources: dict[str, dict[str, int]]) -> list[list]:
    unknown = set(fields) - {'date'} - sources.keys()
    if 'date' not in fields or unknown:
        raise ValueError(f"Unsupported columns in {CHART_DATA_PAGE}: {fields}")
    for name, source in sources.items():
        if not source:
            raise ValueError(f"No data available for column {name}")

    known_dates = set().union(*sources.values())
    start, end = date.fromisoformat(min(known_dates)), date.fromisoformat(max(known_dates))
    dates = [(start + timedelta(days=i)).isoformat() for i in range((end - start).days + 1)]
    return [[day if field == 'date' else sources[field].get(day) for field in fields]
            for day in dates]


def update_daily_visitors_chart():
    page = JsonPage(CHART_DATA_PAGE)
    fields = [field['name'] for field in page.data['schema']['fields']]
    sources = {name: JsonPage(title).data for name, title in COLUMN_SOURCES.items()}
    page.data['data'] = build_rows(fields, sources)
    page.save()


if __name__ == "__main__":
    update_daily_visitors_chart()
