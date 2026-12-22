"""Search views for the original CSV-backed, local development prototype."""

import csv
import logging
from datetime import datetime, timezone
from pathlib import Path

from django.shortcuts import render

from .google import fetch_google_data
from .reddit_post import fetch_reddit_data
from .twitter_post import fetch_twitter_posts

logger = logging.getLogger(__name__)
DATA_DIR = Path(__file__).resolve().parent


def button(request):
    # Loading the page must not erase another search's data or call providers.
    return render(request, "home.html")


def _read_results(source):
    filename = {
        "reddit": "reddit_python.csv",
        "google": "google_search_results.csv",
        "twitter": "tweets_data.csv",
    }[source]
    with (DATA_DIR / filename).open(encoding="utf-8", newline="") as csv_file:
        rows = list(csv.DictReader(csv_file))
    if source == "google":
        return [dict(title=row["title"], url=row["link"], date=row["date"]) for row in rows]
    if source == "reddit":
        return [dict(
            title=row["title"], url=row["url"], subreddit=row["subreddit"],
            score=row["score"],
            date=datetime.fromtimestamp(float(row["created_utc"]), timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        ) for row in rows]
    results = []
    for row in rows:
        timestamp = datetime.fromisoformat(row["Time Posted"].replace("Z", "+00:00"))
        minutes_ago = max(0, int((datetime.now(timezone.utc) - timestamp).total_seconds() / 60))
        results.append(dict(text=row["Tweet Text"], creator=row["Creator"], date=minutes_ago,
                            likes=row["Likes"], url=row["Tweet Link"]))
    return results


def _search(request, field, sources):
    if request.method != "POST":
        return button(request)
    query = request.POST.get(field, "").strip()
    if not query:
        return render(request, "home.html", {"search_error": "Enter a topic to search."})
    if len(query) > 200:
        return render(request, "home.html", {"search_error": "Use a topic of 200 characters or fewer."})

    fetchers = {"reddit": fetch_reddit_data, "google": fetch_google_data, "twitter": fetch_twitter_posts}
    context = {"search_query": query, "searched_sources": sources}
    for source in sources:
        try:
            if not fetchers[source](query):
                context[f"{source}_error"] = "Results unavailable. Check API access, credentials, and rate limits."
                continue
            context[source] = _read_results(source)
        except (OSError, ValueError, KeyError, TypeError, csv.Error):
            logger.warning("Could not read %s search results", source)
            context[f"{source}_error"] = "Could not load search results. Try again."
    return render(request, "home.html", context)


def get_reddit_posts(request):
    """The original main search queries all three sources."""
    return _search(request, "subreddit", ("reddit", "google", "twitter"))


def get_twitter_posts(request):
    return _search(request, "tweets", ("twitter",))


def get_google(request):
    return _search(request, "google_query", ("google",))
