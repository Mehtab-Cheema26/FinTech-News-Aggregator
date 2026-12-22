import time
import csv
import httpx
from datetime import datetime
import os

import pandas as pd


def fetch_reddit_data(search_query="stocks"): # subreddit="stocks"
    base_url = "https://www.reddit.com"
    endpoint =  "/search.json"    # f"/r/{subreddit}"
    # category =  "/hot"
    url = base_url + endpoint  # + category + ".json"

    after_post_id = None
    dataset = []

    try:
        # Update the file path to be relative to the script location
        csv_path = os.path.join(os.path.dirname(__file__), 'reddit_python.csv')

        for _ in range(5):
            params = {
                'q': search_query,
                'limit': 5,
                'sort': 'top',
                'type': 'link',
                't': 'day',
                'after': after_post_id
            }

            # Add User-Agent header to avoid Reddit API blocking
            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
            }

            response = httpx.get(url, params=params, headers=headers, timeout=10.0)
            # if response.status_code == 404:
            #     print(f"Subreddit '{subreddit}' not found")
            #     return False
            if response.status_code != 200:
                print(f"Error accessing Reddit: {response.status_code}")
                return False

            json_data = response.json()
            dataset.extend([rec['data'] for rec in json_data['data']['children']])

            after_post_id = json_data['data']['after']
            if not after_post_id:
                break
            time.sleep(0.5)

        # Select only needed columns before saving to CSV
        columns = ['title', 'url', 'created_utc', 'subreddit', 'score', 'num_comments']
        df = pd.DataFrame(dataset, columns=columns)
        df = df[['title', 'url', 'created_utc', 'subreddit', 'score', 'num_comments']]  # Only keep required columns
        df.to_csv(csv_path, index=False)
        return True

    except Exception as e:
        print(f"Error in fetch_reddit_data: {str(e)}")
        return False


if __name__ == "__main__":
    fetch_reddit_data()
