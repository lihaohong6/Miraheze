from services.json_page import JsonPage

CHART_DATA_PAGE = "Data:Monthly_wiki_count.data"

COLUMN_SOURCES = {
    'wikis': "User:PetraMagnaBot/number_of_wikis.json",
    'active': "User:PetraMagnaBot/number_of_active_wikis.json",
}


def last_reading_per_month(source: dict[str, int]) -> dict[str, int]:
    return {day[:7]: source[day] for day in sorted(source)}


def months_between(start: str, end: str) -> list[str]:
    year, month = map(int, start.split('-'))
    months = []
    while (current := f"{year:04}-{month:02}") <= end:
        months.append(current)
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return months


def build_rows(fields: list[str], sources: dict[str, dict[str, int]]) -> list[list]:
    unknown = set(fields) - {'date'} - sources.keys()
    if 'date' not in fields or unknown:
        raise ValueError(f"Unsupported columns in {CHART_DATA_PAGE}: {fields}")
    for name, source in sources.items():
        if not source:
            raise ValueError(f"No data available for column {name}")

    monthly = {name: last_reading_per_month(source) for name, source in sources.items()}
    known_months = set().union(*monthly.values())
    return [[month if field == 'date' else monthly[field].get(month) for field in fields]
            for month in months_between(min(known_months), max(known_months))]


def update_monthly_wiki_count_chart():
    page = JsonPage(CHART_DATA_PAGE)
    if not page.page.exists():
        raise ValueError(f"{CHART_DATA_PAGE} does not exist. Create it with a schema first.")
    fields = [field['name'] for field in page.data['schema']['fields']]
    sources = {name: JsonPage(title).data for name, title in COLUMN_SOURCES.items()}
    page.data['data'] = build_rows(fields, sources)
    page.save()


if __name__ == "__main__":
    update_monthly_wiki_count_chart()
