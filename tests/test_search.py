import csv
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from django.test import Client, SimpleTestCase

from buttonpython import google, reddit_post, twitter_post, views


class SearchTests(SimpleTestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.patch('buttonpython.views.DATA_DIR', self.directory)
        self.fetchers = {
            name: self.patch(f'buttonpython.views.{function}', return_value=True)
            for name, function in (
                ('reddit', 'fetch_reddit_data'), ('google', 'fetch_google_data'),
                ('twitter', 'fetch_twitter_posts'),
            )
        }
        self.write_csv('reddit_python.csv',
                       ['title', 'url', 'created_utc', 'subreddit', 'score'],
                       [['Reddit result', 'https://example.com/reddit', '1700000000', 'stocks', '42']])
        self.write_csv('google_search_results.csv', ['title', 'link', 'date'],
                       [['Google result', 'https://example.com/google', '2026-12-22']])
        self.write_csv('tweets_data.csv', ['Tweet Text', 'Creator', 'Time Posted', 'Likes', 'Tweet Link'],
                       [['Twitter result', 'tester', '2024-01-01T12:00:00Z', '7', 'https://example.com/post']])

    def patch(self, target, *args, **kwargs):
        patcher = patch(target, *args, **kwargs)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def write_csv(self, filename, headers, rows):
        with (self.directory / filename).open('w', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            writer.writerow(headers)
            writer.writerows(rows)

    def test_get_routes_do_not_fetch_or_erase_data(self):
        before = (self.directory / 'tweets_data.csv').read_bytes()
        for route in ('/', '/searched', '/google', '/twitter'):
            self.assertEqual(self.client.get(route).status_code, 200)
        for fetcher in self.fetchers.values():
            fetcher.assert_not_called()
        self.assertEqual((self.directory / 'tweets_data.csv').read_bytes(), before)

    def test_main_search_renders_all_three_sources(self):
        response = self.client.post('/searched', {'subreddit': ' AAPL '})
        for source in ('Reddit result', 'Google result', 'Twitter result'):
            self.assertContains(response, source)
        for fetcher in self.fetchers.values():
            fetcher.assert_called_once_with('AAPL')

    def test_twitter_results_remain_visible_if_google_fails(self):
        self.fetchers['google'].return_value = False
        response = self.client.post('/searched', {'subreddit': 'AAPL'})
        self.assertContains(response, 'Twitter result')
        self.assertContains(response, 'Results unavailable')
        self.assertNotContains(response, 'Google result')

    def test_failed_fetch_does_not_show_stale_tweets(self):
        self.fetchers['twitter'].return_value = False
        response = self.client.post('/searched', {'subreddit': 'AAPL'})
        self.assertNotContains(response, 'Twitter result')
        self.assertContains(response, 'Google result')

    def test_missing_csv_does_not_break_other_sources(self):
        (self.directory / 'reddit_python.csv').unlink()
        response = self.client.post('/searched', {'subreddit': 'AAPL'})
        self.assertContains(response, 'Could not load search results')
        self.assertContains(response, 'Google result')
        self.assertContains(response, 'Twitter result')

    def test_invalid_queries_do_not_call_providers(self):
        for query in ('', '   ', 'x' * 201):
            response = self.client.post('/searched', {'subreddit': query})
            self.assertEqual(response.status_code, 200)
        for fetcher in self.fetchers.values():
            fetcher.assert_not_called()

    def test_source_specific_routes_preserved(self):
        self.assertContains(self.client.post('/google', {'google_query': 'AAPL'}), 'Google result')
        self.fetchers['reddit'].assert_not_called()
        self.fetchers['twitter'].assert_not_called()
        self.assertContains(self.client.post('/twitter', {'tweets': 'AAPL'}), 'Twitter result')

    def test_csrf_token_is_required_and_valid_form_works(self):
        client = Client(enforce_csrf_checks=True)
        client.get('/')
        self.assertEqual(client.post('/searched', {'subreddit': 'AAPL'}).status_code, 403)
        response = client.post('/searched', {'subreddit': 'AAPL', 'csrfmiddlewaretoken': client.cookies['csrftoken'].value})
        self.assertContains(response, 'Reddit result')

    def test_result_text_is_escaped(self):
        self.write_csv('google_search_results.csv', ['title', 'link', 'date'],
                       [['<script>alert(1)</script>', 'https://example.com', '2026-12-22']])
        response = self.client.post('/google', {'google_query': 'AAPL'})
        self.assertContains(response, '&lt;script&gt;alert(1)&lt;/script&gt;')
        self.assertNotContains(response, '<script>alert(1)</script>')


class ProviderTests(SimpleTestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        for module in (google, reddit_post, twitter_post):
            patcher = patch.object(module, '__file__', str(self.directory / 'provider.py'))
            patcher.start()
            self.addCleanup(patcher.stop)

    @patch.dict(os.environ, {}, clear=True)
    @patch('buttonpython.google.httpx.get')
    @patch('buttonpython.twitter_post.requests.get')
    def test_missing_credentials_skip_external_requests(self, twitter_get, google_get):
        self.assertFalse(google.fetch_google_data('stocks'))
        self.assertFalse(twitter_post.fetch_twitter_posts('stocks'))
        google_get.assert_not_called()
        twitter_get.assert_not_called()

    @patch.dict(os.environ, {'GOOGLE_API_KEY': 'test-only-key', 'GOOGLE_SEARCH_ENGINE_ID': 'test-only-id'})
    @patch('buttonpython.google.httpx.get')
    def test_google_no_matches_writes_empty_results_without_logging_key(self, get):
        get.return_value = Mock(status_code=200, json=Mock(return_value={}))
        with patch('builtins.print') as output:
            self.assertTrue(google.fetch_google_data('unknown'))
        self.assertNotIn('test-only-key', str(output.call_args_list))
        self.assertEqual((self.directory / 'google_search_results.csv').read_text().strip(), 'title,link,date')

    @patch('buttonpython.reddit_post.httpx.get')
    @patch('buttonpython.reddit_post.time.sleep')
    def test_reddit_stops_pagination_and_handles_empty_results(self, sleep, get):
        get.return_value = Mock(status_code=200, json=Mock(return_value={'data': {'children': [], 'after': None}}))
        self.assertTrue(reddit_post.fetch_reddit_data('unknown'))
        get.assert_called_once()
        sleep.assert_not_called()
        self.assertEqual((self.directory / 'reddit_python.csv').read_text().strip(),
                         'title,url,created_utc,subreddit,score,num_comments')

    @patch.dict(os.environ, {'TWITTER_BEARER_TOKEN': 'test-only-token'})
    @patch('buttonpython.twitter_post.requests.get')
    def test_twitter_encodes_query_and_handles_no_matches(self, get):
        get.return_value = Mock(json=Mock(return_value={'meta': {'result_count': 0}}))
        self.assertTrue(twitter_post.fetch_twitter_posts('stocks & crypto'))
        self.assertEqual(get.call_args.kwargs['params']['query'], 'stocks & crypto')
        self.assertEqual((self.directory / 'tweets_data.csv').read_text().strip(),
                         'Tweet Text,Creator,Time Posted,Likes,Tweet Link')

    @patch.dict(os.environ, {'TWITTER_BEARER_TOKEN': 'test-only-token'})
    @patch('buttonpython.twitter_post.requests.get')
    def test_twitter_failure_reports_false(self, get):
        import requests
        get.side_effect = requests.Timeout('request timed out')
        self.assertFalse(twitter_post.fetch_twitter_posts('stocks'))
