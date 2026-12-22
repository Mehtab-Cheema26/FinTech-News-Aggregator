# FinTech News Aggregator

A Django web application for exploring finance and technology topics across Reddit discussions, Google Search results, and X/Twitter posts. Enter a topic such as **AAPL**, **Bitcoin**, or **stock market news** to retrieve results from all three sources, grouped by platform with links to the original content.

[![FinTech demo: searching tech stocks and viewing article results](assets/fintech-demo.gif)](https://youtu.be/D14vTvsakPw)

<sub>[Watch the full demo on YouTube](https://youtu.be/D14vTvsakPw)</sub>

*Preview: searching tech stocks and viewing article results in the original interface. Browser tabs, address bar, and profile controls are cropped out. The current version cleans up setup and result rendering.*

**Tech stack:** Python · Django · HTTPX · Requests · Pandas · HTML · CSS

## What it does

- Sends one topic to three providers and displays each provider's results in a separate section.
- Shows Reddit titles, subreddit names, scores, and timestamps; Google result titles and links; and X/Twitter post text, authors, age, and like counts.
- Keeps available results visible when another provider fails or lacks credentials.
- Provides a responsive, server-rendered interface with no JavaScript build step.

Google results come from **Custom Search**, not a dedicated Google News API. The displayed Google date is the retrieval date, not the article's publication date. Results are fetched when you submit a search; there is no live stream or background refresh.

## Run locally

Use **Python 3.12**. Run the commands from the repository root, where `manage.py` lives.

```bash
git clone https://github.com/Mehtab-Cheema26/FinTech-News-Aggregator.git
cd FinTech-News-Aggregator
python -m venv .venv
```

Activate the environment:

| Windows PowerShell | macOS / Linux |
| --- | --- |
| `.\.venv\Scripts\Activate.ps1` | `source .venv/bin/activate` |

```bash
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Open **http://127.0.0.1:8000/**. The homepage loads without credentials. Live searches require network access and provider availability; configure the optional credentials below before searching Google or X/Twitter.

### API configuration

Copy `.env.example` to **`.env` at the repository root**, beside `manage.py`:

```bash
# macOS / Linux
cp .env.example .env
```

```powershell
# Windows PowerShell
Copy-Item .env.example .env
```

| Variable | Used for |
| --- | --- |
| `GOOGLE_API_KEY` | Google Custom Search JSON API key |
| `GOOGLE_SEARCH_ENGINE_ID` | Google Programmable Search Engine identifier |
| `TWITTER_BEARER_TOKEN` | X/Twitter API bearer token with recent-search access |

Reddit uses its public search JSON endpoint without a key. Access can be blocked or rate limited. Google and X/Twitter access depends on your account, permissions, quotas, and current API availability; having a token alone does not guarantee results. Missing credentials produce a message for that provider while the other providers can still return results. Keep `.env` private; it is ignored by Git.

## How it works

```text
Search form → Django view → provider requests → local CSV results → Django template
```

The main form posts to `/searched` and queries all three providers sequentially. The existing `/google` and `/twitter` routes also remain available for individual-source POST requests. Provider modules write fresh CSV files; the view reads those files only after a successful fetch. Initial page loads do not call providers or erase cached files.

```text
manage.py                 Django entry point
buttonpython/
  settings.py             Environment loading and Django configuration
  urls.py                 Homepage and search routes
  views.py                Query validation and result rendering
  google.py               Google Custom Search integration
  reddit_post.py          Reddit search and pagination
  twitter_post.py         X/Twitter recent-search integration
templates/home.html       Search interface and provider result sections
tests/test_search.py      Mocked provider and request tests
requirements.txt          Pinned dependencies
.env.example              Configuration template; no API credentials
```

## Validation and limitations

```bash
python manage.py check
python manage.py test tests
```

Tests cover combined search, partial failures, missing credentials, empty results, input validation, CSRF protection, and result escaping. External requests are mocked, so tests need no API keys and make no paid API calls. GitHub Actions runs the same checks on pushes and pull requests.

This is a **local development prototype**. Searches run synchronously and use shared CSV files; concurrent users can overwrite one another's results. A deployed service would need request-isolated storage, background fetching, rate limiting, and production configuration. Development defaults enable Django debug mode; configure the secret key, hosts, HTTPS, and server before deployment. Live provider responses are not guaranteed by the mocked tests.

## Repository consolidation

This is the maintained repository for the project. It combines the original `FinTech-News-Aggregator` demo with the cleaner Django layout from `Finance-news-full-site`. Both development histories are retained. Duplicate project packages, generated datasets, bytecode, and the old database have been removed from the current tree; runtime files are ignored.
