from services.cf_analytics import update_cf_analytics
from services.daily_page_views_chart import update_daily_page_views_chart
from services.daily_visitors_chart import update_daily_visitors_chart
from services.matomo import update_matomo_analytics
from services.monthly_wiki_count_chart import update_monthly_wiki_count_chart
from services.wiki_count_tracking import update_wiki_counts
from services.wiki_request_tracking import update_wiki_requests


def main():
    update_cf_analytics()
    update_wiki_requests()
    update_wiki_counts()
    update_matomo_analytics()
    # Depend on earlier updates
    update_daily_visitors_chart()
    update_daily_page_views_chart()
    update_monthly_wiki_count_chart()


if __name__ == "__main__":
    main()
