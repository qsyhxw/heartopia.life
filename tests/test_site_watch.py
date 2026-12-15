import io
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import site_watch  # noqa: E402


class FakeIssues:
    def __init__(self, prev_map=None):
        self.prev_map = prev_map or {}
        self.created = []

    def ensure_label(self, label, color):
        pass

    def last_state(self, label, key):
        return self.prev_map.get(key, (None, None))

    def create(self, title, body, label, key, state, close=False):
        self.created.append({
            "title": title,
            "body": body,
            "label": label,
            "key": key,
            "state": state,
            "close": close,
        })
        return f"https://example.invalid/issues/{len(self.created)}"


class SiteWatchTests(unittest.TestCase):
    def setUp(self):
        site_watch.NOTICES.clear()

    def test_is_bulk_lastmod_refresh(self):
        # 0 added, 1014/1617 updated (~62.7%) -> bulk noise
        self.assertTrue(site_watch.is_bulk_lastmod_refresh(0, 1014, 1617))
        # Any added URL must NOT be suppressed
        self.assertFalse(site_watch.is_bulk_lastmod_refresh(1, 1014, 1617))
        # Below min_count -> NOT suppressed
        self.assertFalse(site_watch.is_bulk_lastmod_refresh(0, 20, 34))
        # Below ratio -> NOT suppressed
        self.assertFalse(site_watch.is_bulk_lastmod_refresh(0, 100, 1617))
        # Exact threshold -> suppressed
        self.assertTrue(site_watch.is_bulk_lastmod_refresh(0, 50, 200, ratio=0.25, min_count=50))

    def test_run_competitors_bulk_lastmod_quietly_refreshes_baseline(self):
        old_urls = {f"https://hatopedia.com/p/{i}/": "2026-12-08" for i in range(200)}
        new_urls = {
            u: ("2026-12-14" if i < 120 else "2026-12-08")
            for i, u in enumerate(old_urls)
        }
        prev_state = {"n": len(old_urls), "packed": site_watch.pack(old_urls), "at": "2026-12-08T12:36Z"}
        issues = FakeIssues({"competitor:hatopedia.com": (prev_state, "https://example.invalid/issues/3")})
        cfg = {
            "site": "heartopia.life",
            "label": "competitor-watch",
            "bulk_lastmod_ratio": 0.25,
            "bulk_lastmod_min_count": 50,
            "competitors": [
                {"name": "hatopedia.com", "sitemap": "https://hatopedia.com/sitemap.xml"}
            ],
        }
        with mock.patch.object(site_watch, "allowed", return_value=True), \
             mock.patch.object(site_watch, "sitemap_urls", return_value=new_urls):
            failures = site_watch.run_competitors(cfg, issues)

        self.assertEqual(failures, [])
        self.assertEqual(len(issues.created), 1)
        self.assertTrue(issues.created[0]["close"])
        self.assertIn("[同行基线刷新]", issues.created[0]["title"])
        self.assertEqual(site_watch.NOTICES, [])

    def test_run_competitors_normal_update_and_addition_still_notify(self):
        old_urls = {f"https://hatopedia.com/p/{i}/": "2026-12-08" for i in range(200)}
        new_urls = dict(old_urls)
        new_urls["https://hatopedia.com/p/new-guide/"] = "2026-12-14"
        for i in range(120):
            new_urls[f"https://hatopedia.com/p/{i}/"] = "2026-12-14"
        prev_state = {"n": len(old_urls), "packed": site_watch.pack(old_urls), "at": "2026-12-08T12:36Z"}
        issues = FakeIssues({"competitor:hatopedia.com": (prev_state, "https://example.invalid/issues/3")})
        cfg = {
            "site": "heartopia.life",
            "label": "competitor-watch",
            "competitors": [
                {"name": "hatopedia.com", "sitemap": "https://hatopedia.com/sitemap.xml"}
            ],
        }
        with mock.patch.object(site_watch, "allowed", return_value=True), \
             mock.patch.object(site_watch, "sitemap_urls", return_value=new_urls):
            failures = site_watch.run_competitors(cfg, issues)

        self.assertEqual(failures, [])
        self.assertEqual(len(issues.created), 1)
        self.assertFalse(issues.created[0]["close"])
        self.assertIn("新增 1 / 更新 120", issues.created[0]["title"])
        self.assertEqual(len(site_watch.NOTICES), 1)

    def test_partial_failure_policy(self):
        cfg = {
            "site": "heartopia.life",
            "allow_partial_failure": True,
            "competitors": [
                {"name": "a.com", "sitemap": "https://a.com/sitemap.xml"},
                {"name": "b.com", "sitemap": "https://b.com/sitemap.xml"},
                {"name": "c.com", "sitemap": "https://c.com/sitemap.xml", "enabled": False},
            ],
        }
        # 1 of 2 enabled failed -> do not fail whole run
        self.assertFalse(site_watch.should_fail_run(cfg, "competitors", ["a.com: timeout"]))
        # 2 of 2 enabled failed -> fail run
        self.assertTrue(site_watch.should_fail_run(cfg, "competitors", ["a.com: timeout", "b.com: timeout"]))
        # sentinel mode always fails on any failure
        self.assertTrue(site_watch.should_fail_run(cfg, "sentinel", ["src: timeout"]))

        # When NOTICES is empty and notify_failures=False, send_digest skips sending
        buf = io.StringIO()
        with mock.patch("sys.stdout", buf):
            site_watch.send_digest(cfg, "competitors", ["a.com: timeout"], dry=True, notify_failures=False)
        self.assertEqual(buf.getvalue(), "")

        # When NOTICES is non-empty, send_digest still includes failures context
        site_watch.note("同行 b.com：新增 1 / 更新 0", "https://example.invalid/issues/9", "   - https://b.com/new")
        buf2 = io.StringIO()
        with mock.patch("sys.stdout", buf2):
            site_watch.send_digest(cfg, "competitors", ["a.com: timeout"], dry=True, notify_failures=False)
        self.assertIn("a.com: timeout", buf2.getvalue())


if __name__ == "__main__":
    unittest.main()
