import os
import unittest
from collections import Counter
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from unittest.mock import patch

os.environ.setdefault("TELEGRAM_BOT_TOKEN", "test-token")
os.environ.setdefault("TELEGRAM_CHAT_ID", "test-chat")
os.environ.setdefault("GEMINI_API_KEY", "test-key")

import agent


class SourceFeedTests(unittest.TestCase):
    def test_source_regions_have_four_sites_each(self):
        counts = Counter(source["region"] for source in agent.SOURCES)
        self.assertEqual(len(agent.SOURCES), 16)
        self.assertEqual(
            {source["domain"] for source in agent.SOURCES},
            {
                "defensenews.com", "breakingdefense.com", "twz.com", "defenseone.com",
                "armyrecognition.com", "navalnews.com", "janes.com", "defence24.com",
                "scmp.com", "idrw.org", "asianmilitaryreview.com", "thedefensepost.com",
                "israeldefense.co.il", "shephardmedia.com", "al-monitor.com", "tass.com",
            },
        )
        self.assertEqual(
            counts,
            {"AMERİKA": 4, "AVRUPA": 4, "ASYA": 4, "ORTA DOĞU": 4},
        )

    def test_rss_parser_keeps_recent_entries_and_region(self):
        now = datetime.now(timezone.utc)
        old = format_datetime(now - timedelta(days=3), usegmt=True)
        recent = format_datetime(now, usegmt=True)
        content = f"""<?xml version="1.0"?>
        <rss><channel>
          <item><title>Recent story</title><link>/recent</link>
            <pubDate>{recent}</pubDate></item>
          <item><title>Old story</title><link>/old</link>
            <pubDate>{old}</pubDate></item>
          <item><title>Undated story</title><link>/undated</link></item>
        </channel></rss>""".encode()
        source = {"name": "Test Source", "region": "ASYA"}

        articles = agent.parse_feed(content, "https://example.com/feed.xml", source)

        self.assertEqual(len(articles), 1)
        self.assertEqual(articles[0]["url"], "https://example.com/recent")
        self.assertEqual(articles[0]["region"], "ASYA")

    def test_atom_feed_parser_resolves_relative_links(self):
        published = datetime.now(timezone.utc).isoformat()
        content = f"""<?xml version="1.0"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <entry><title>Recent story</title><link href="/recent"/>
            <updated>{published}</updated><summary>Summary</summary></entry>
        </feed>""".encode()
        source = {"name": "Test Source", "region": "ASYA"}

        articles = agent.parse_feed(content, "https://example.com/feed.xml", source)

        self.assertEqual(articles[0]["url"], "https://example.com/recent")
        self.assertEqual(articles[0]["snippet"], "Summary")

    def test_google_news_fallback_is_used_when_official_feed_is_empty(self):
        source = {
            "name": "Janes",
            "domain": "janes.com",
            "region": "AVRUPA",
            "rss_url": "https://www.janes.com/feeds/news",
        }
        fallback_article = {"title": "Article", "url": "https://example.com/article"}
        with patch.object(agent, "fetch_feed", side_effect=[[], [fallback_article]]) as fetch:
            with patch.object(agent, "google_news_feed_url", return_value="https://news.google.com/test"):
                articles = agent.fetch_source(source)

        self.assertEqual(articles, [fallback_article])
        self.assertEqual(fetch.call_args_list[1].args[1], "https://news.google.com/test")

    def test_telegram_message_includes_region_label(self):
        message = agent.build_message(
            [{"title": "Test & title", "url": "https://example.com", "region": "ASYA"}],
            "Manuel",
        )

        self.assertIn("[ASYA] Test &amp; title", message)


if __name__ == "__main__":
    unittest.main()
