"""Fetch X/Twitter recent-search results into the prototype's CSV cache."""

import csv
import logging
import os
from pathlib import Path

import requests

logger = logging.getLogger(__name__)


def fetch_twitter_posts(twitterTopic="stocks"):
    token = os.getenv("TWITTER_BEARER_TOKEN")
    if not token:
        return False
    params = {
        "query": twitterTopic,
        "max_results": 10,
        "tweet.fields": "created_at,public_metrics",
        "expansions": "author_id",
        "user.fields": "username",
    }
    try:
        response = requests.get(
            "https://api.twitter.com/2/tweets/search/recent",
            params=params,
            headers={"Authorization": f"Bearer {token}"},
            timeout=10,
        )
        response.raise_for_status()
        data = response.json()
        users = {user["id"]: user["username"] for user in data.get("includes", {}).get("users", [])}
        with Path(__file__).with_name("tweets_data.csv").open("w", newline="", encoding="utf-8") as csv_file:
            writer = csv.writer(csv_file)
            writer.writerow(["Tweet Text", "Creator", "Time Posted", "Likes", "Tweet Link"])
            for tweet in data.get("data", []):
                creator = users.get(tweet.get("author_id"), "Unknown author")
                writer.writerow([
                    tweet.get("text", ""), creator, tweet.get("created_at", ""),
                    tweet.get("public_metrics", {}).get("like_count", 0),
                    f"https://twitter.com/i/web/status/{tweet['id']}",
                ])
        return True
    except (requests.RequestException, ValueError, KeyError, TypeError, OSError) as error:
        logger.warning("Twitter search failed (%s)", type(error).__name__)
        return False


if __name__ == "__main__":
    fetch_twitter_posts()
