import io
import json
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

    def test_hoyoverse_cms_pinned_item_immunity_and_change_detection(self):
        # Pinned older item (165795, Dec 4) sits at index 0; newer post (168315, Dec 11) is at index 1.
        src = {
            "id": "petit-planet-cms-news",
            "name": "Petit Planet CMS",
            "type": "hoyoverse_cms",
            "url": "https://example.invalid/cms",
            "url_template": "https://planet.hoyoverse.com/en-us/home?detail={id}",
            "affected": ["/petit-planet/"],
        }
        base_payload = {
            "retcode": 0,
            "data": {
                "list": [
                    {"iInfoId": 165795, "sTitle": "Starsea Call Probability Details", "dtStartTime": "2026-12-04 09:00:00"},
                    {"iInfoId": 168315, "sTitle": "Fan Creations Guide v1.0", "dtStartTime": "2026-12-11 18:00:00"},
                    {"iInfoId": 168255, "sTitle": "Season of Snowfall Travel Pass", "dtStartTime": "2026-12-10 10:30:00"},
                ]
            },
        }
        with mock.patch.object(site_watch, "http_get", return_value=json.dumps(base_payload).encode("utf-8")):
            fp1, summary1, rows1 = site_watch.snapshot(src)

        self.assertEqual(rows1[0]["id"], "168315")
        self.assertEqual(rows1[0]["url"], "https://planet.hoyoverse.com/en-us/home?detail=168315")
        self.assertEqual(len(fp1), 16)

        # Unchanged run must produce zero issues and zero notices
        prev_state = {"fp": fp1, "summary": summary1, "at": "2026-12-16T08:00Z"}
        issues_same = FakeIssues({"sentinel:petit-planet-cms-news": (prev_state, "https://example.invalid/issues/10")})
        cfg = {"site": "heartopia.life", "label": "auto-sentinel", "sources": [src]}
        with mock.patch.object(site_watch, "http_get", return_value=json.dumps(base_payload).encode("utf-8")):
            failures_same = site_watch.run_sentinel(cfg, issues_same)
        self.assertEqual(failures_same, [])
        self.assertEqual(issues_same.created, [])
        self.assertEqual(site_watch.NOTICES, [])

        # Editing an existing announcement's content must also trigger change detection
        edited_payload = {
            "retcode": 0,
            "data": {
                "list": [
                    {"iInfoId": 165795, "sTitle": "Starsea Call Probability Details", "dtStartTime": "2026-12-04 09:00:00", "sContent": "Updated end date to Feb 24"},
                    {"iInfoId": 168315, "sTitle": "Fan Creations Guide v1.0", "dtStartTime": "2026-12-11 18:00:00"},
                    {"iInfoId": 168255, "sTitle": "Season of Snowfall Travel Pass", "dtStartTime": "2026-12-10 10:30:00"},
                ]
            },
        }
        issues_edited = FakeIssues({"sentinel:petit-planet-cms-news": (prev_state, "https://example.invalid/issues/10")})
        with mock.patch.object(site_watch, "http_get", return_value=json.dumps(edited_payload).encode("utf-8")):
            failures_edited = site_watch.run_sentinel(cfg, issues_edited)
        self.assertEqual(failures_edited, [])
        self.assertEqual(len(issues_edited.created), 1)
        self.assertIn("[内容修订]", issues_edited.created[0]["body"])
        self.assertIn("165795", issues_edited.created[0]["body"])
        site_watch.NOTICES.clear()

        # New announcement arrives below pinned index 0 -> must still trigger change Issue + notice
        updated_payload = {
            "retcode": 0,
            "data": {
                "list": [
                    {"iInfoId": 165795, "sTitle": "Starsea Call Probability Details", "dtStartTime": "2026-12-04 09:00:00"},
                    {"iInfoId": 169001, "sTitle": "Version 1.1 Update Maintenance Notice", "dtStartTime": "2026-12-20 10:00:00"},
                    {"iInfoId": 168315, "sTitle": "Fan Creations Guide v1.0", "dtStartTime": "2026-12-11 18:00:00"},
                ]
            },
        }
        issues_new = FakeIssues({"sentinel:petit-planet-cms-news": (prev_state, "https://example.invalid/issues/10")})
        with mock.patch.object(site_watch, "http_get", return_value=json.dumps(updated_payload).encode("utf-8")):
            failures_new = site_watch.run_sentinel(cfg, issues_new)
        self.assertEqual(failures_new, [])
        self.assertEqual(len(issues_new.created), 1)
        self.assertFalse(issues_new.created[0]["close"])
        self.assertIn("Version 1.1 Update Maintenance Notice", issues_new.created[0]["title"])
        self.assertIn("https://planet.hoyoverse.com/en-us/home?detail=169001", issues_new.created[0]["body"])
        self.assertEqual(len(site_watch.NOTICES), 1)

    def test_hoyoverse_cms_pagination_merges_multiple_pages(self):
        src = {
            "id": "petit-planet-cms-news",
            "type": "hoyoverse_cms",
            "url": "https://example.invalid/cms?iChanId=1280&iPage=1&iPageSize=2",
            "max_pages": 3,
            "url_template": "https://planet.hoyoverse.com/en-us/home?detail={id}",
        }
        pages = {
            "iPage=1": {"retcode": 0, "data": {"iTotal": 3, "list": [
                {"iInfoId": 100, "sTitle": "Post A", "dtStartTime": "2026-12-01 09:00:00"},
                {"iInfoId": 101, "sTitle": "Post B", "dtStartTime": "2026-12-02 09:00:00"},
            ]}},
            "iPage=2": {"retcode": 0, "data": {"iTotal": 3, "list": [
                {"iInfoId": 102, "sTitle": "Post C", "dtStartTime": "2026-12-03 09:00:00"},
            ]}},
        }
        def fake_get(url):
            for k, v in pages.items():
                if k in url:
                    return json.dumps(v).encode("utf-8")
            raise AssertionError("Unexpected page URL: " + url)
        with mock.patch.object(site_watch, "http_get", side_effect=fake_get):
            _, summary, rows = site_watch.snapshot(src)
        self.assertEqual([r["id"] for r in rows], ["102", "101", "100"])
        self.assertEqual(len(summary["ids"]), 3)

    def test_hoyoverse_cms_rejects_bad_or_empty_payload(self):
        src = {"id": "pp-cms", "type": "hoyoverse_cms", "url": "https://example.invalid/cms"}
        for bad in (
            {"retcode": -1, "data": {"list": []}},
            {"retcode": 0, "data": {"list": []}},
            {"retcode": 0, "data": None},
        ):
            with mock.patch.object(site_watch, "http_get", return_value=json.dumps(bad).encode("utf-8")):
                with self.assertRaises(site_watch.WatchError):
                    site_watch.snapshot(src)

    def test_json_keys_neighbors_watch_and_min_items_guard(self):
        src = {
            "id": "petit-planet-official-neighbors",
            "name": "Petit Planet Neighbors",
            "type": "json_keys",
            "url": "https://example.invalid/m20260717.json",
            "key_regex": r"^c-(name|type|avatar)-\d+$",
            "group_regex": r"^c-(name|type|avatar)-(\d+)$",
            "required_group_parts": ["name", "type", "avatar"],
            "min_groups": 10,
            "min_items": 30,
            "affected": ["/petit-planet/neighbors/"],
        }
        base_doc = {}
        for i in range(1, 11):
            base_doc[f"c-name-{i}"] = f"Neighbor{i}"
            base_doc[f"c-type-{i}"] = f"Role{i}"
            base_doc[f"c-avatar-{i}"] = f"https://example.invalid/a{i}.png"
        base_doc["unrelated"] = "ignored"
        with mock.patch.object(site_watch, "http_get", return_value=json.dumps(base_doc).encode("utf-8")):
            fp1, summary1, rows1 = site_watch.snapshot(src)
        self.assertEqual(rows1, [])
        self.assertEqual(len(summary1["values"]), 30)

        # Updating a role + adding complete neighbor 11 -> diff reports all
        next_doc = dict(base_doc)
        next_doc["c-type-1"] = "Master Cultivator"
        next_doc["c-name-11"] = "Starlight"
        next_doc["c-type-11"] = "Astronomer"
        next_doc["c-avatar-11"] = "https://example.invalid/a11.png"
        prev_state = {"fp": fp1, "summary": summary1, "at": "2026-12-16T08:00Z"}
        issues = FakeIssues({"sentinel:petit-planet-official-neighbors": (prev_state, "https://example.invalid/issues/11")})
        cfg = {"site": "heartopia.life", "label": "auto-sentinel", "sources": [src]}
        with mock.patch.object(site_watch, "http_get", return_value=json.dumps(next_doc).encode("utf-8")):
            failures = site_watch.run_sentinel(cfg, issues)
        self.assertEqual(failures, [])
        self.assertEqual(len(issues.created), 1)
        self.assertIn("`c-type-1`: `Role1` → `Master Cultivator`", issues.created[0]["body"])
        self.assertIn("`c-name-11`: `None` → `Starlight`", issues.created[0]["body"])
        self.assertEqual(len(site_watch.NOTICES), 1)

        # Shrinking roster to 9 neighbors (27 fields) -> must raise WatchError
        shrunk_doc = {k: v for k, v in base_doc.items() if not k.endswith("-10")}
        with mock.patch.object(site_watch, "http_get", return_value=json.dumps(shrunk_doc).encode("utf-8")):
            with self.assertRaises(site_watch.WatchError):
                site_watch.snapshot(src)

        # Missing one required part (avatar on neighbor 11 while total >= 30) -> must raise WatchError
        incomplete_doc = dict(base_doc)
        incomplete_doc["c-name-11"] = "Starlight"
        incomplete_doc["c-type-11"] = "Astronomer"
        with mock.patch.object(site_watch, "http_get", return_value=json.dumps(incomplete_doc).encode("utf-8")):
            with self.assertRaises(site_watch.WatchError):
                site_watch.snapshot(src)

    def test_steam_news_detects_in_place_revision_and_upgrades_legacy_baseline(self):
        src = {
            "id": "loftia-steam-news",
            "name": "Loftia Steam News",
            "type": "steam_news",
            "appid": 2320980,
            "count": 10,
            "affected": ["/loftia/"],
        }
        payload_v1 = {
            "appnews": {
                "newsitems": [
                    {"appid": 2320980, "gid": "1851729137131814", "title": "Frosted Skies Maintenance", "url": "https://steam/1", "date": 1797379200, "contents": "Starts at 16:00 UTC."},
                    {"appid": 2320980, "gid": "1851095567582842", "title": "Patch #5 Notes", "url": "https://steam/2", "date": 1796515200, "contents": "Old notes."},
                ]
            }
        }
        cfg = {"site": "heartopia.life", "label": "auto-sentinel", "sources": [src]}
        # Legacy single-GID baseline should upgrade quietly when head GID unchanged
        legacy_prev = {"fp": "1851729137131814", "summary": {"ids": ["1851729137131814", "1851095567582842"]}, "at": "2026-12-16T08:00Z"}
        issues_upgrade = FakeIssues({"sentinel:loftia-steam-news": (legacy_prev, "https://example.invalid/issues/12")})
        with mock.patch.object(site_watch, "http_get", return_value=json.dumps(payload_v1).encode("utf-8")):
            failures = site_watch.run_sentinel(cfg, issues_upgrade)
        self.assertEqual(failures, [])
        self.assertEqual(len(issues_upgrade.created), 1)
        self.assertTrue(issues_upgrade.created[0]["close"])
        self.assertEqual(site_watch.NOTICES, [])

        # Editing the existing announcement's contents with the same GID must trigger a [修订] change Issue
        upgraded_state = issues_upgrade.created[0]["state"]
        payload_v2 = json.loads(json.dumps(payload_v1))
        payload_v2["appnews"]["newsitems"][0]["contents"] = "Delayed to 18:00 UTC + full Pet Penguin patch notes."
        issues_rev = FakeIssues({"sentinel:loftia-steam-news": (upgraded_state, "https://example.invalid/issues/13")})
        with mock.patch.object(site_watch, "http_get", return_value=json.dumps(payload_v2).encode("utf-8")):
            failures_rev = site_watch.run_sentinel(cfg, issues_rev)
        self.assertEqual(failures_rev, [])
        self.assertEqual(len(issues_rev.created), 1)
        self.assertFalse(issues_rev.created[0]["close"])
        self.assertIn("[修订]", issues_rev.created[0]["body"])
        self.assertEqual(len(site_watch.NOTICES), 1)

    def test_competitors_own_url_prefix_and_majority_failure_and_filter_before_limit(self):
        # Majority failure (2 of 3 enabled) must fail even with allow_partial_failure=True
        cfg_3 = {
            "site": "heartopia.life/loftia",
            "allow_partial_failure": True,
            "competitors": [
                {"name": "a.com", "sitemap": "https://a.com/s.xml"},
                {"name": "b.com", "sitemap": "https://b.com/s.xml"},
                {"name": "c.com", "sitemap": "https://c.com/s.xml"},
            ],
        }
        self.assertFalse(site_watch.should_fail_run(cfg_3, "competitors", ["a.com: timeout"]))
        self.assertTrue(site_watch.should_fail_run(cfg_3, "competitors", ["a.com: timeout", "b.com: timeout"]))

        # Filter before limit: 5 irrelevant URLs precede 2 matching URLs, limit=2 must still collect both matching URLs
        xml_body = (
            '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            + "".join(f"<url><loc>https://comp.test/ja/page-{i}</loc></url>" for i in range(5))
            + "<url><loc>https://comp.test/guides/fishing</loc></url>"
            + "<url><loc>https://comp.test/guides/cooking</loc></url>"
            + "</urlset>"
        ).encode("utf-8")
        stats = {"raw": 0, "matched": 0, "truncated": False}
        with mock.patch.object(site_watch, "http_get", return_value=xml_body):
            found = site_watch.sitemap_urls(
                "https://comp.test/sitemap.xml", 2,
                include_re=site_watch.re.compile(r"^https://comp\.test/guides/"),
                stats=stats,
            )
        self.assertEqual(len(found), 2)
        self.assertEqual(stats["raw"], 7)

        # own_url_prefix='/loftia/' must NOT match Heartopia /hobbies/fishing/ or /database/pets/
        own_map = {
            "https://heartopia.life/hobbies/fishing/": "2026-12-01",
            "https://heartopia.life/database/pets/": "2026-12-01",
            "https://heartopia.life/loftia/fishing/": "2026-12-16",
        }
        old_comp = {"https://comp.test/guides/fishing": "2026-12-01"}
        new_comp = {
            "https://comp.test/guides/fishing": "2026-12-01",
            "https://comp.test/guides/pets": "2026-12-16",
        }
        prev_state = {"n": 1, "packed": site_watch.pack(old_comp), "at": "2026-12-01T00:00Z"}
        issues = FakeIssues({"competitor:comp.test": (prev_state, "https://example.invalid/issues/1")})
        cfg = {
            "site": "heartopia.life/loftia",
            "label": "competitor-watch",
            "own_sitemap": "https://heartopia.life/sitemap.xml",
            "own_url_prefix": "/loftia/",
            "competitors": [{"name": "comp.test", "sitemap": "https://comp.test/sitemap.xml"}],
        }

        def fake_sitemap(u, limit, **kwargs):
            return own_map if "heartopia.life" in u else new_comp

        with mock.patch.object(site_watch, "allowed", return_value=True), \
             mock.patch.object(site_watch, "sitemap_urls", side_effect=fake_sitemap):
            failures = site_watch.run_competitors(cfg, issues)
        self.assertEqual(failures, [])
        self.assertEqual(len(issues.created), 1)
        body = issues.created[0]["body"]
        self.assertNotIn("/database/pets/", body)
        self.assertIn("**未找到相近URL**", body)

    def test_json_optional_fields_prelaunch_and_change(self):
        src = {
            "id": "witchbrook-steam-store",
            "type": "json",
            "url": "https://store.steampowered.com/api/appdetails?appids=1846700&cc=us&l=english",
            "fields": [
                "1846700.data.release_date.coming_soon",
                "1846700.data.release_date.date",
                "1846700.data.platforms",
            ],
            "optional_fields": [
                "1846700.data.price_overview.final_formatted",
                "1846700.data.demos",
            ],
        }
        prelaunch = json.dumps({
            "1846700": {
                "success": True,
                "data": {
                    "release_date": {"coming_soon": True, "date": "Jan 28, 2027"},
                    "platforms": {"windows": True, "mac": False, "linux": False},
                },
            }
        }).encode("utf-8")
        launched = json.dumps({
            "1846700": {
                "success": True,
                "data": {
                    "release_date": {"coming_soon": False, "date": "Jan 28, 2027"},
                    "platforms": {"windows": True, "mac": False, "linux": False},
                    "price_overview": {"final_formatted": "$24.99"},
                    "demos": [{"appid": 999999}],
                },
            }
        }).encode("utf-8")
        broken_required = json.dumps({
            "1846700": {
                "success": True,
                "data": {
                    "release_date": {"coming_soon": True, "date": ""},
                    "platforms": {"windows": True, "mac": False, "linux": False},
                },
            }
        }).encode("utf-8")

        with mock.patch.object(site_watch, "http_get", return_value=prelaunch):
            fp1, sum1, _ = site_watch.snapshot(src)
        self.assertIsNone(sum1["values"]["1846700.data.price_overview.final_formatted"])
        self.assertIsNone(sum1["values"]["1846700.data.demos"])

        with mock.patch.object(site_watch, "http_get", return_value=launched):
            fp2, sum2, _ = site_watch.snapshot(src)
        self.assertNotEqual(fp1, fp2)
        self.assertFalse(sum2["values"]["1846700.data.release_date.coming_soon"])
        self.assertEqual(sum2["values"]["1846700.data.price_overview.final_formatted"], "$24.99")

        with mock.patch.object(site_watch, "http_get", return_value=broken_required):
            with self.assertRaises(site_watch.WatchError):
                site_watch.snapshot(src)

    def test_sentinel_config_includes_witchbrook_sources(self):
        cfg_path = Path(__file__).resolve().parents[1] / "config" / "sentinel.json"
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        by_id = {s["id"]: s for s in cfg["sources"]}
        self.assertIn("witchbrook-steam-news", by_id)
        self.assertIn("witchbrook-steam-store", by_id)
        self.assertEqual(by_id["witchbrook-steam-news"]["appid"], 1846700)
        self.assertGreaterEqual(len(by_id["witchbrook-steam-news"]["affected"]), 5)
        self.assertIn("1846700.data.price_overview.final_formatted", by_id["witchbrook-steam-store"]["optional_fields"])

    def test_steam_appdetails_403_falls_back_to_store_browse_with_identical_fingerprint(self):
        src = {
            "id": "rmwtd-steam-store",
            "type": "json",
            "url": "https://store.steampowered.com/api/appdetails?appids=5215890&cc=us&l=english",
            "fields": [
                "5215890.data.price_overview.final_formatted",
                "5215890.data.price_overview.discount_percent",
                "5215890.data.platforms",
                "5215890.data.release_date.date",
            ],
            "optional_fields": ["5215890.data.demos"],
        }
        appdetails_doc = json.dumps({
            "5215890": {
                "success": True,
                "data": {
                    "price_overview": {"final_formatted": "$2.24", "discount_percent": 25},
                    "platforms": {"windows": True, "mac": False, "linux": True},
                    "release_date": {"coming_soon": False, "date": "Dec 18, 2026"},
                    "demos": [{"appid": 5262830, "description": ""}],
                },
            }
        }).encode("utf-8")
        browse_doc = json.dumps({
            "response": {
                "store_items": [{
                    "appid": 5215890,
                    "name": "Run Man: Wash the Dish",
                    "platforms": {"windows": True, "steamos_linux": True},
                    "release": {"steam_release_date": 1797650187},
                    "best_purchase_option": {
                        "formatted_final_price": "$2.24",
                        "formatted_original_price": "$2.99",
                        "discount_pct": 25,
                    },
                    "related_items": {"demo_appid": [5262830]},
                }]
            }
        }).encode("utf-8")

        with mock.patch.object(site_watch, "http_get", return_value=appdetails_doc):
            fp_direct, sum_direct, _ = site_watch.snapshot(src)

        def fake_get(url, **kwargs):
            if "store.steampowered.com/api/appdetails" in url:
                err = site_watch.urllib.error.HTTPError(url, 403, "Forbidden", {}, None)
                raise site_watch.WatchError(f"fetch failed {url}: {err}") from err
            if "api.steampowered.com/IStoreBrowseService/GetItems/v1/" in url:
                return browse_doc
            raise AssertionError("Unexpected URL: " + url)

        with mock.patch.object(site_watch, "http_get", side_effect=fake_get):
            fp_fallback, sum_fallback, _ = site_watch.snapshot(src)

        self.assertEqual(fp_fallback, fp_direct)
        self.assertEqual(sum_fallback, sum_direct)

    def test_steam_appdetails_fallback_handles_prelaunch_and_does_not_mask_404(self):
        src = {
            "id": "witchbrook-steam-store",
            "type": "json",
            "url": "https://store.steampowered.com/api/appdetails?appids=1846700&cc=us&l=english",
            "fields": [
                "1846700.data.release_date.coming_soon",
                "1846700.data.release_date.date",
                "1846700.data.platforms",
            ],
            "optional_fields": [
                "1846700.data.price_overview.final_formatted",
                "1846700.data.price_overview.discount_percent",
                "1846700.data.demos",
            ],
        }
        browse_prelaunch = json.dumps({
            "response": {
                "store_items": [{
                    "appid": 1846700,
                    "name": "Witchbrook",
                    "platforms": {"windows": True},
                    "release": {"steam_release_date": 1801137600, "is_coming_soon": True, "coming_soon_display": "date_full"},
                }]
            }
        }).encode("utf-8")

        def fake_429(url, **kwargs):
            if "store.steampowered.com/api/appdetails" in url:
                err = site_watch.urllib.error.HTTPError(url, 429, "Too Many Requests", {}, None)
                raise site_watch.WatchError(f"fetch failed {url}: {err}") from err
            return browse_prelaunch

        with mock.patch.object(site_watch, "http_get", side_effect=fake_429):
            _, summary, _ = site_watch.snapshot(src)
        self.assertEqual(summary["values"], {
            "1846700.data.release_date.coming_soon": True,
            "1846700.data.release_date.date": "Jan 28, 2027",
            "1846700.data.platforms": {"windows": True, "mac": False, "linux": False},
            "1846700.data.price_overview.final_formatted": None,
            "1846700.data.price_overview.discount_percent": None,
            "1846700.data.demos": None,
        })

        def fake_404(url, **kwargs):
            err = site_watch.urllib.error.HTTPError(url, 404, "Not Found", {}, None)
            raise site_watch.WatchError(f"fetch failed {url}: {err}") from err

        with mock.patch.object(site_watch, "http_get", side_effect=fake_404):
            with self.assertRaises(site_watch.WatchError):
                site_watch.snapshot(src)

        self.assertEqual(site_watch._format_steam_release_date({"custom_release_date_message": "Winter 2027"}), "Winter 2027")
        self.assertEqual(site_watch._format_steam_release_date({"is_coming_soon": True, "coming_soon_display": "date_quarter", "steam_release_date": 1801137600}), "Q1 2027")
        self.assertEqual(site_watch._format_steam_release_date({"coming_soon_display": "text_tba"}), "To be announced")

    def test_long_json_description_produces_short_readable_issue_title(self):
        long_desc = ("🍱 Pack the cutest bento! " + "⭐" * 30 + "\n") * 20
        src = {
            "id": "bento-off-roblox-api",
            "name": "Bento Off! Roblox API",
            "type": "json",
            "url": "https://games.roblox.com/v1/games?universeIds=10787410522",
            "fields": ["data.0.description", "data.0.updated"],
            "optional_fields": ["data.0.isContentRestricted"],
            "affected": ["/bento-off/"],
        }
        old_payload = {
            "data": [{
                "description": long_desc,
                "updated": "2027-01-01T15:58:29.711Z",
                "isContentRestricted": False,
            }]
        }
        new_payload_updated_only = {
            "data": [{
                "description": long_desc,
                "updated": "2027-01-02T06:48:52.048Z",
                "isContentRestricted": False,
            }]
        }
        new_payload_both = {
            "data": [{
                "description": long_desc + "\nNEW CODE: YUM",
                "updated": "2027-01-02T08:00:00.000Z",
                "isContentRestricted": False,
            }]
        }
        with mock.patch.object(site_watch, "http_get", return_value=json.dumps(old_payload).encode("utf-8")):
            fp_old, sum_old, _ = site_watch.snapshot(src)
        self.assertGreater(len(fp_old), 1024)

        cfg = {"site": "heartopia.life", "label": "auto-sentinel", "sources": [src]}
        prev_state = {"fp": fp_old, "summary": sum_old, "at": "2027-01-02T00:37Z"}

        # Case 1: Only updated timestamp changed -> title shows concise field -> value
        issues1 = FakeIssues({"sentinel:bento-off-roblox-api": (prev_state, "https://example.invalid/issues/98")})
        with mock.patch.object(site_watch, "http_get", return_value=json.dumps(new_payload_updated_only).encode("utf-8")):
            failures1 = site_watch.run_sentinel(cfg, issues1)
        self.assertEqual(failures1, [])
        self.assertEqual(len(issues1.created), 1)
        title1 = issues1.created[0]["title"]
        self.assertLessEqual(len(title1), site_watch.TITLE_LIMIT)
        self.assertIn("data.0.updated → 2027-01-02T06:48:52.048Z", title1)
        self.assertNotIn("\\ud83c", title1)

        # Case 2: Both description and updated changed -> title lists changed keys concisely
        site_watch.NOTICES.clear()
        issues2 = FakeIssues({"sentinel:bento-off-roblox-api": (prev_state, "https://example.invalid/issues/98")})
        with mock.patch.object(site_watch, "http_get", return_value=json.dumps(new_payload_both).encode("utf-8")):
            failures2 = site_watch.run_sentinel(cfg, issues2)
        self.assertEqual(failures2, [])
        title2 = issues2.created[0]["title"]
        self.assertLessEqual(len(title2), site_watch.TITLE_LIMIT)
        self.assertIn("data.0.description", title2)
        self.assertIn("data.0.updated", title2)
        self.assertNotIn("\\ud83c", title2)

    def test_issues_create_sanitizes_and_truncates_title_and_http_error_includes_detail(self):
        # sanitize_title collapses newlines and truncates at TITLE_LIMIT
        raw = "line1\nline2\t" + "x" * 500
        cleaned = site_watch.sanitize_title(raw)
        self.assertNotIn("\n", cleaned)
        self.assertLessEqual(len(cleaned), site_watch.TITLE_LIMIT)
        self.assertTrue(cleaned.endswith("…"))

        # Issues.create sends sanitized title to GitHub API
        issues = site_watch.Issues(dry_run=False)
        issues.repo = "qsyhxw/heartopia.life"
        issues.token = "tok"
        issues.dry = False
        captured = {}

        def fake_call(method, path, payload=None):
            captured["method"] = method
            captured["path"] = path
            captured["payload"] = payload
            return {"number": 999, "html_url": "https://example.invalid/issues/999"}

        with mock.patch.object(issues, "_call", side_effect=fake_call):
            issues.create(raw, "body", "auto-sentinel", "sentinel:test", {"fp": "abc"})
        self.assertLessEqual(len(captured["payload"]["title"]), site_watch.TITLE_LIMIT)
        self.assertNotIn("\n", captured["payload"]["title"])

        # Issues._call preserves HTTPError code while attaching response body detail
        err = site_watch.urllib.error.HTTPError(
            "https://api.github.com/repos/a/b/issues",
            422,
            "Unprocessable Entity",
            {},
            io.BytesIO(b'{"message":"Validation Failed","errors":[{"field":"title"}]}'),
        )
        with mock.patch.object(site_watch.urllib.request, "urlopen", side_effect=err):
            with self.assertRaises(site_watch.urllib.error.HTTPError) as ctx:
                issues._call("POST", "/repos/a/b/issues", {"title": "x"})
        self.assertEqual(ctx.exception.code, 422)
        self.assertIn("Validation Failed", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
