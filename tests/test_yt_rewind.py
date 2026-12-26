"""Comprehensive unit tests for yt_takeout_rewind."""
from __future__ import annotations

import json
import tempfile
import unittest
import zipfile
from pathlib import Path

from examples.generate_demo_takeout import build_demo_zip
from yt_takeout_rewind import (
    analyze_takeout,
    parse_takeout_html,
    render_markdown,
    render_standalone_html,
    sanitize_takeout,
)
from yt_takeout_rewind.cli import main as cli_main


class TestTakeoutRewind(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        cls.tmp_dir = Path(cls._tmp.name)
        cls.demo_zip = build_demo_zip(cls.tmp_dir / "demo_takeout.zip")

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_four_stream_separation_and_ads_filtering(self):
        rep = analyze_takeout(self.demo_zip, tz_name="Europe/Warsaw", speeds_spec="en=2.0,pl=2.5,de=1.0")
        self.assertEqual(rep["meta"]["ads_filtered"], 1)
        # 180 community posts must NOT inflate regular video count
        self.assertEqual(rep["community_posts"]["total"], 180)
        # 2024 had 220 searches vs 5 watches -> flagged as paused watch-history year
        self.assertIn(2024, rep["meta"]["paused_history_years_detected"])
        # Deleted videos counted in Digital Graveyard
        self.assertEqual(rep["youtube"]["removed_count"], 3)
        # Artist "- Topic" and "Official - Topic" suffixes stripped
        ytm_artists = {c["creator"] for c in rep["youtube_music"]["top_creators"]}
        self.assertIn("Orbit Culture", ytm_artists)
        self.assertIn("Draconian", ytm_artists)
        self.assertIn("Insomnium", ytm_artists)

    def test_speed_adjusted_time_dilation(self):
        rep_1x = analyze_takeout(self.demo_zip, speeds_spec="en=1.0,pl=1.0,de=1.0")
        rep_fast = analyze_takeout(self.demo_zip, speeds_spec="en=2.0,pl=2.5,de=1.0")
        self.assertEqual(rep_1x["youtube"]["wall_hours"], rep_fast["youtube"]["wall_hours"])
        self.assertAlmostEqual(rep_1x["youtube"]["hours_saved"], 0.0, places=1)
        self.assertGreater(rep_fast["youtube"]["content_1x_hours"], rep_fast["youtube"]["wall_hours"] * 1.9)
        self.assertGreater(rep_fast["youtube"]["hours_saved"], 50.0)

    def test_micro_eras_offline_bursts_and_subscription_paradox(self):
        rep = analyze_takeout(self.demo_zip, speeds_spec="en=2.0,pl=2.5,de=1.0")
        era_creators = {e["creator"] for e in rep["youtube"]["micro_eras"]}
        self.assertIn("MetricsLab", era_creators)

        bursts = rep["youtube_music"]["offline_sync_bursts"]
        self.assertGreaterEqual(bursts["burst_count"], 1)
        self.assertGreaterEqual(bursts["songs_in_bursts"], 12)

        unsub = {c["channel"] for c in rep["subscriptions_paradox"]["top_unsubscribed_binges"]}
        self.assertIn("Kanał Analiz", unsub)
        self.assertIn("NeverWatchedChannel", rep["subscriptions_paradox"]["subscribed_zero_watches"])

    def test_default_html_and_multilingual_takeout_parsing(self):
        sample_html = """<!DOCTYPE html><html><body>
        <div class="outer-cell mdl-cell mdl-cell--12-col mdl-shadow--2dp">
          <div class="mdl-grid">
            <div class="header-cell mdl-cell mdl-cell--12-col"><p class="mdl-typography--title">YouTube<br></p></div>
            <div class="content-cell mdl-cell mdl-cell--6-col mdl-typography--body-1">
              Obejrzano: <a href="https://www.youtube.com/watch?v=pl_1">Dlaczego matematyka działa</a><br>
              <a href="https://www.youtube.com/channel/UC_PL">Kanał Nauki</a><br>
              Dec 23, 2026, 11:17:43 AM UTC
            </div>
          </div>
        </div>
        <div class="outer-cell mdl-cell mdl-cell--12-col mdl-shadow--2dp">
          <div class="mdl-grid">
            <div class="header-cell mdl-cell mdl-cell--12-col"><p class="mdl-typography--title">YouTube Music<br></p></div>
            <div class="content-cell mdl-cell mdl-cell--6-col mdl-typography--body-1">
              Angesehen: <a href="https://music.youtube.com/watch?v=m_1">Unbreakable</a><br>
              <a href="https://www.youtube.com/channel/UC_LS">Lorna Shore - Topic</a><br>
              Dec 23, 2026, 11:22:10 AM UTC
            </div>
          </div>
        </div>
        <div class="outer-cell mdl-cell mdl-cell--12-col mdl-shadow--2dp">
          <div class="mdl-grid">
            <div class="header-cell mdl-cell mdl-cell--12-col"><p class="mdl-typography--title">YouTube<br></p></div>
            <div class="content-cell mdl-cell mdl-cell--6-col mdl-typography--body-1">
              Wyświetlono: <a href="https://www.youtube.com/post/Ugkx_1">Community meme</a><br>
              Dec 23, 2026, 11:25:00 AM UTC
            </div>
          </div>
        </div>
        </body></html>"""
        parsed = parse_takeout_html(sample_html)
        self.assertEqual(len(parsed), 3)

        html_zip = self.tmp_dir / "html_takeout.zip"
        with zipfile.ZipFile(html_zip, "w") as zf:
            zf.writestr("Takeout/YouTube and YouTube Music/history/watch-history.html", sample_html)

        rep = analyze_takeout(html_zip, speeds_spec="en=1.0,pl=2.5,de=1.0")
        self.assertEqual(rep["meta"]["watch_format"], "html")
        self.assertEqual(rep["youtube"]["total_plays"], 1)
        self.assertEqual(rep["youtube_music"]["total_plays"], 1)
        self.assertEqual(rep["community_posts"]["total"], 1)
        self.assertEqual(rep["youtube_music"]["top_creators"][0]["creator"], "Lorna Shore")

    def test_sanitizer_strips_sensitive_files_and_blurs_hours(self):
        safe_zip = self.tmp_dir / "safe.zip"
        res = sanitize_takeout(
            self.demo_zip,
            safe_zip,
            only_music=True,
            since_year=2025,
            keep_searches=False,
            blur_timestamps_to_hour=True,
        )
        self.assertGreater(res["kept_watch_entries"], 0)
        with zipfile.ZipFile(safe_zip, "r") as zf:
            names = zf.namelist()
            for forbidden in ("search-history", "live chats", "channel.csv", "Secret Diary Mix", "playlists.csv", "subscriptions.csv"):
                self.assertFalse(any(forbidden.lower() in n.lower() for n in names), f"Leaked {forbidden}")
            self.assertTrue(any("Public Workout Mix" in n for n in names))
            wh = json.loads(zf.read("Takeout/YouTube and YouTube Music/history/watch-history.json").decode("utf-8"))
            self.assertTrue(all(x["header"] == "YouTube Music" for x in wh))
            self.assertTrue(all(x["time"].endswith(":00:00.000Z") for x in wh))

    def test_exclude_shorts_and_monthly_granularity(self):
        rep_all = analyze_takeout(self.demo_zip, exclude_shorts=False, granularity="month")
        rep_ns = analyze_takeout(self.demo_zip, exclude_shorts=True, granularity="month")
        # 2023 RapidShortsCreator (120 Shorts plays) should be wiped when exclude_shorts=True
        self.assertEqual(rep_all["shorts_impact"]["shorts_count"], 120)
        self.assertLess(rep_ns["youtube"]["total_plays"], rep_all["youtube"]["total_plays"])
        ns_channels = {c["creator"] for c in rep_ns["youtube"]["top_creators"]}
        self.assertNotIn("RapidShortsCreator", ns_channels)
        self.assertGreater(len(rep_ns["youtube"]["by_period"]), 4)
        self.assertGreater(len(rep_ns["youtube_music"]["monthly_champions"]), 3)

    def test_cli_markdown_html_and_audit(self):
        md_out = self.tmp_dir / "out.md"
        html_out = self.tmp_dir / "out.html"
        share_html_out = self.tmp_dir / "share.html"
        audit_out = self.tmp_dir / "audit.json"
        self.assertEqual(cli_main(["analyze", str(self.demo_zip), "--speeds", "en=2.0,pl=2.5,de=1.0", "--exclude-shorts", "--granularity", "month", "-o", str(md_out)]), 0)
        self.assertEqual(cli_main(["html", str(self.demo_zip), "--offline", "-o", str(html_out)]), 0)
        self.assertEqual(cli_main(["html", str(self.demo_zip), "--offline", "--shareable", "-o", str(share_html_out)]), 0)
        self.assertEqual(cli_main(["audit", str(self.demo_zip), "-o", str(audit_out)]), 0)
        md_txt = md_out.read_text(encoding="utf-8")
        self.assertIn("Long-Form Only (Shorts Excluded)", md_txt)
        self.assertIn("YouTube Breakdown by Month", md_txt)
        self.assertIn("YouTube &amp; YT Music Wrapped", html_out.read_text(encoding="utf-8"))
        share_txt = share_html_out.read_text(encoding="utf-8")
        self.assertNotIn("Secret Diary Mix", share_txt)
        self.assertNotIn("rust systems programming lecture", share_txt)
        self.assertIn('"shareable_redacted": true', share_txt)
        audit_data = json.loads(audit_out.read_text(encoding="utf-8"))
        self.assertEqual(audit_data["privacy_audit"]["private_playlists"], ["Secret Diary Mix"])


    def test_offline_cover_enrichment_is_safe_and_bundle_in_sync(self):
        import importlib.util

        from yt_takeout_rewind import covers

        rep_all = analyze_takeout(self.demo_zip, granularity="month")
        rep_ns = analyze_takeout(self.demo_zip, exclude_shorts=True, granularity="month")
        orig = covers._http_get
        covers._http_get = lambda *a, **k: None  # simulate no network
        try:
            self.assertEqual(covers.enrich_reports_with_covers_and_bios(rep_all, rep_ns), 0)
        finally:
            covers._http_get = orig
        html = render_standalone_html(rep_all, rep_ns, shareable=True)
        for site in ("open.spotify.com", "music.apple.com", "last.fm", "rateyourmusic.com"):
            self.assertIn(site, html)
        self.assertNotIn("opacity:0;", html)

        root = Path(__file__).resolve().parent.parent
        spec = importlib.util.spec_from_file_location("bundle_skill", root / "tools" / "bundle_skill.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        bundled = (root / "skills" / "yt-takeout-rewind" / "scripts" / "yt_rewind.py").read_text(encoding="utf-8")
        self.assertEqual(bundled, mod.build(), "Run python3 tools/bundle_skill.py to refresh the skill script")

    def test_music_cover_falls_back_to_youtube_thumbnail(self):
        from yt_takeout_rewind import covers

        rep_all = analyze_takeout(self.demo_zip, granularity="month")
        rep_ns = analyze_takeout(self.demo_zip, exclude_shorts=True, granularity="month")
        fake_thumb = "data:image/jpeg;base64,FAKE"
        orig_mus = covers.fetch_music_cover_and_genre
        orig_yt = covers.fetch_youtube_thumbnail
        orig_bio = covers.fetch_wikipedia_blurb
        covers.fetch_music_cover_and_genre = lambda *a, **k: ("", "")
        covers.fetch_youtube_thumbnail = lambda vids, *a, **k: fake_thumb if vids else ""
        covers.fetch_wikipedia_blurb = lambda *a, **k: ""
        try:
            resolved = covers.enrich_reports_with_covers_and_bios(rep_all, rep_ns)
        finally:
            covers.fetch_music_cover_and_genre = orig_mus
            covers.fetch_youtube_thumbnail = orig_yt
            covers.fetch_wikipedia_blurb = orig_bio

        self.assertGreater(resolved, 0)
        artists = rep_all["youtube_music"]["top_creators"]
        songs = rep_all["youtube_music"]["top_items"]
        self.assertTrue(any(a.get("cover") == fake_thumb for a in artists))
        self.assertTrue(any(s.get("cover") == fake_thumb for s in songs))

    def test_music_cover_strict_artist_and_track_matching(self):
        from yt_takeout_rewind import covers

        fake_itunes = json.dumps({
            "results": [
                {
                    "artistName": "Wrong Tribute Band",
                    "trackName": "To the Hellfire (Tribute Cover)",
                    "artworkUrl100": "https://example.com/wrong_100x100bb.jpg",
                    "primaryGenreName": "Pop",
                },
                {
                    "artistName": "Lorna Shore",
                    "trackName": "Sun//Eater",
                    "artworkUrl100": "https://example.com/other_track_100x100bb.jpg",
                    "primaryGenreName": "Deathcore",
                },
                {
                    "artistName": "Lorna Shore",
                    "trackName": "To the Hellfire",
                    "artworkUrl100": "https://example.com/right_100x100bb.jpg",
                    "primaryGenreName": "Metal",
                },
            ]
        }).encode("utf-8")
        fake_img = b"IMG" * 700
        seen_urls: list[str] = []
        orig_get = covers._http_get

        def fake_get(url: str, *a, **k):
            seen_urls.append(url)
            if "itunes.apple.com/search" in url:
                return fake_itunes
            if "right_400x400bb.jpg" in url:
                return fake_img
            return None

        covers._http_get = fake_get
        try:
            uri, genre = covers.fetch_music_cover_and_genre(
                "Lorna Shore To the Hellfire (Official Video)",
                artist_hint="Lorna Shore",
                track_hint="To the Hellfire (Official Video)",
            )
            # Unrelated artist must return empty instead of falling back to results[0]
            bad_uri, _ = covers.fetch_music_cover_and_genre(
                "Completely Unknown Artist",
                artist_hint="Completely Unknown Artist",
                track_hint="Random Song",
            )
        finally:
            covers._http_get = orig_get

        self.assertTrue(uri.startswith("data:image/jpeg;base64,"))
        self.assertEqual(genre, "Metal")
        self.assertTrue(any("right_400x400bb.jpg" in u for u in seen_urls))
        self.assertEqual(bad_uri, "")

    def test_shorts_session_and_channel_threshold_excludes_shorts_creator(self):
        # Simulate a Shorts-heavy creator (like Sambucha): 70% rapid swipes + 30% end-of-session long gaps
        from datetime import datetime, timedelta, timezone

        watch = []
        base = datetime(2025, 4, 1, 18, 0, tzinfo=timezone.utc)
        for s in range(5):
            st = base + timedelta(days=s)
            # 2 rapid Shorts followed by 1 end-of-session Short (gap to next day > 1800s)
            for k in range(3):
                watch.append({
                    "header": "YouTube",
                    "title": f"Watched Fun Fact #{s}_{k}",
                    "titleUrl": f"https://www.youtube.com/watch?v=sam_{s}_{k}",
                    "subtitles": [{"name": "ShortsHeavyGuy", "url": "https://www.youtube.com/channel/UC_SAM"}],
                    "time": (st + timedelta(seconds=k * 45)).isoformat().replace("+00:00", "Z"),
                })
        # Also include a real long-form channel
        for d in range(10):
            watch.append({
                "header": "YouTube",
                "title": f"Watched Deep Linear Algebra Lecture #{d}",
                "titleUrl": f"https://www.youtube.com/watch?v=long_{d}",
                "subtitles": [{"name": "MathChannel", "url": "https://www.youtube.com/channel/UC_MATH"}],
                "time": (base + timedelta(days=d, hours=2)).isoformat().replace("+00:00", "Z"),
            })
            watch.append({
                "header": "YouTube",
                "title": f"Watched Followup Essay #{d}",
                "titleUrl": f"https://www.youtube.com/watch?v=long_next_{d}",
                "subtitles": [{"name": "MathChannel", "url": "https://www.youtube.com/channel/UC_MATH"}],
                "time": (base + timedelta(days=d, hours=2, minutes=20)).isoformat().replace("+00:00", "Z"),
            })

        sam_zip = self.tmp_dir / "shorts_heavy.zip"
        with zipfile.ZipFile(sam_zip, "w") as zf:
            zf.writestr("Takeout/YouTube and YouTube Music/history/watch-history.json", json.dumps(watch))

        rep_ns = analyze_takeout(sam_zip, exclude_shorts=True)
        ns_channels = {c["creator"] for c in rep_ns["youtube"]["top_creators"]}
        self.assertNotIn("ShortsHeavyGuy", ns_channels)
        self.assertIn("MathChannel", ns_channels)

    def test_hours_per_day_interests_derived_bio_and_html_guards(self):
        rep_all = analyze_takeout(self.demo_zip, speeds_spec="en=2.0,pl=2.5,de=1.0", granularity="month")
        rep_ns = analyze_takeout(self.demo_zip, speeds_spec="en=2.0,pl=2.5,de=1.0", exclude_shorts=True, granularity="month")

        self.assertIn("daily_averages", rep_ns)
        self.assertGreater(rep_ns["daily_averages"]["combined_hours_per_active_day"], 0)
        self.assertGreater(rep_ns["youtube"]["avg_wall_hours_per_active_day"], 0)
        self.assertTrue(rep_ns["summary_blurb"])

        self.assertIn("major_interests", rep_ns)
        self.assertGreater(len(rep_ns["major_interests"]), 0)
        topic_names = {t["name"] for t in rep_ns["major_interests"]}
        self.assertIn("Science & Math", topic_names)

        top_ch = rep_ns["youtube"]["top_creators"][0]
        self.assertTrue(top_ch.get("derived_bio"))
        self.assertGreater(len(top_ch.get("top_videos", [])), 0)

        md = render_markdown(rep_ns)
        self.assertIn("Daily Averages (Hours / Day)", md)
        self.assertIn("Major Interests & Topics You Follow", md)

        html = render_standalone_html(rep_all, rep_ns, shareable=True)
        for token in (
            "min-width: 0",
            "fitText(",
            "What you're into",
            "Average per active day",
            "Show more",
            "newQuizRound()",
            "retryQuizRound()",
            "artists-list",
            "channels-list",
            "yr-pills",
            "#3b9ae1",
            "Hide channel",
        ):
            self.assertIn(token, html)
        for forbidden in ("#e8a849", "Sound Town", "SOUND TOWN", "Most rewatched videos"):
            self.assertNotIn(forbidden, html)

        # Verify per-year snapshots exist and include subtopics
        self.assertIn("by_year_detail", rep_ns)
        self.assertIn("2025", rep_ns["by_year_detail"])
        yr25 = rep_ns["by_year_detail"]["2025"]
        self.assertIn("major_interests", yr25)
        self.assertIn("daily_averages", yr25)
        self.assertTrue(any("subtopics" in t for t in yr25["major_interests"]))

        # Verify both SKILL.md copies stay identical
        root = Path(__file__).resolve().parent.parent
        s1 = (root / "skills" / "yt-takeout-rewind" / "SKILL.md").read_text(encoding="utf-8")
        s2 = (root / ".agents" / "skills" / "yt-takeout-rewind" / "SKILL.md").read_text(encoding="utf-8")
        self.assertEqual(s1, s2, "Keep skills/yt-takeout-rewind/SKILL.md and .agents/skills/yt-takeout-rewind/SKILL.md in sync")

    def test_rejects_solemn_cover_and_excludes_sambucha_and_short_thumbnails(self):
        from datetime import datetime, timedelta, timezone
        from yt_takeout_rewind import covers

        # 1. Regression: "Solemn" cover must never be picked for "Lorna Shore - To the Hellfire"
        fake_itunes = json.dumps({
            "results": [
                {
                    "artistName": "Solemn",
                    "trackName": "To the Hellfire",
                    "artworkUrl100": "https://example.com/solemn_100x100bb.jpg",
                    "primaryGenreName": "Anime",
                },
            ]
        }).encode("utf-8")
        orig_get = covers._http_get
        covers._http_get = lambda url, *a, **k: fake_itunes if "itunes.apple.com" in url else None
        try:
            uri, _ = covers.fetch_music_cover_and_genre(
                "Lorna Shore To the Hellfire",
                artist_hint="Lorna Shore",
                track_hint="To the Hellfire",
            )
        finally:
            covers._http_get = orig_get
        self.assertEqual(uri, "")

        # 2. Sambucha excluded in No Shorts even with sparse long gaps; non-Short-only thumbnail vids
        base = datetime(2025, 6, 1, 12, 0, tzinfo=timezone.utc)
        watch = []
        for d in range(5):
            watch.append({
                "header": "YouTube",
                "title": f"Watched Random Fact #{d}",
                "titleUrl": f"https://www.youtube.com/watch?v=sam_{d}",
                "subtitles": [{"name": "Sambucha", "url": "https://www.youtube.com/channel/UC_SAM"}],
                "time": (base + timedelta(days=d)).isoformat().replace("+00:00", "Z"),
            })
        for d in range(4):
            # One explicit Short and one normal long-form video for MixedChannel
            watch.append({
                "header": "YouTube",
                "title": f"Watched Quick Clip #{d} #shorts",
                "titleUrl": f"https://www.youtube.com/shorts/short_vid_{d}",
                "subtitles": [{"name": "MixedChannel", "url": "https://www.youtube.com/channel/UC_MIX"}],
                "time": (base + timedelta(days=d, hours=2)).isoformat().replace("+00:00", "Z"),
            })
            watch.append({
                "header": "YouTube",
                "title": f"Watched Full Documentary #{d}",
                "titleUrl": f"https://www.youtube.com/watch?v=long_vid_{d}",
                "subtitles": [{"name": "MixedChannel", "url": "https://www.youtube.com/channel/UC_MIX"}],
                "time": (base + timedelta(days=d, hours=3)).isoformat().replace("+00:00", "Z"),
            })
        watch.append({
            "header": "YouTube",
            "title": "Watched Manual Hide Target",
            "titleUrl": "https://www.youtube.com/watch?v=hide_1",
            "subtitles": [{"name": "HideMeManually", "url": "https://www.youtube.com/channel/UC_HIDE"}],
            "time": (base + timedelta(days=6, hours=1)).isoformat().replace("+00:00", "Z"),
        })

        tz_zip = self.tmp_dir / "sambucha_and_mixed.zip"
        with zipfile.ZipFile(tz_zip, "w") as zf:
            zf.writestr("Takeout/YouTube and YouTube Music/history/watch-history.json", json.dumps(watch))

        rep_ns = analyze_takeout(tz_zip, exclude_shorts=True, exclude_channels={"HideMeManually"})
        ns_names = {c["creator"] for c in rep_ns["youtube"]["top_creators"]}
        self.assertNotIn("Sambucha", ns_names)
        self.assertNotIn("HideMeManually", ns_names)
        self.assertIn("MixedChannel", ns_names)

        rep_all = analyze_takeout(tz_zip, exclude_shorts=False)
        mixed = next(c for c in rep_all["youtube"]["top_creators"] if c["creator"] == "MixedChannel")
        self.assertTrue(all(v.startswith("long_vid_") for v in mixed["vids"]))
        self.assertFalse(any(v.startswith("short_vid_") for v in mixed["vids"]))

    def test_long_form_cover_priority_niche_not_into_and_nba_not_gaming(self):
        from datetime import datetime, timedelta, timezone

        base = datetime(2025, 5, 1, 14, 0, tzinfo=timezone.utc)
        watch = []
        # End-of-session clip with a huge gap (>1800s) vs genuine 15-min watched long-form videos
        for d in range(5):
            # Genuine long-form video followed 15 minutes later by next video
            watch.append({
                "header": "YouTube",
                "title": f"Watched Hypertrophy Training Program #{d}",
                "titleUrl": f"https://www.youtube.com/watch?v=real_long_{d}",
                "subtitles": [{"name": "FitnessLab", "url": "https://www.youtube.com/channel/UC_FIT"}],
                "time": (base + timedelta(days=d)).isoformat().replace("+00:00", "Z"),
            })
            watch.append({
                "header": "YouTube",
                "title": f"Watched NBA Game Winner Highlights #{d}",
                "titleUrl": f"https://www.youtube.com/watch?v=nba_vid_{d}",
                "subtitles": [{"name": "Chaz NBA", "url": "https://www.youtube.com/channel/UC_NBA"}],
                "time": (base + timedelta(days=d, minutes=15)).isoformat().replace("+00:00", "Z"),
            })
        # One standalone clip from FitnessLab with no follow-up (gets default 480s tail, gap > 1800s)
        watch.append({
            "header": "YouTube",
            "title": "Watched Quick Gym Tip",
            "titleUrl": "https://www.youtube.com/watch?v=end_clip_99",
            "subtitles": [{"name": "FitnessLab", "url": "https://www.youtube.com/channel/UC_FIT"}],
            "time": (base + timedelta(days=20)).isoformat().replace("+00:00", "Z"),
        })

        zpath = self.tmp_dir / "niche_and_covers.zip"
        with zipfile.ZipFile(zpath, "w") as zf:
            zf.writestr("Takeout/YouTube and YouTube Music/history/watch-history.json", json.dumps(watch))

        rep = analyze_takeout(zpath, exclude_shorts=True)
        fit_ch = next(c for c in rep["youtube"]["top_creators"] if c["creator"] == "FitnessLab")
        # First thumbnail candidate must be a genuinely watched 15-min video, not the end-of-session clip
        self.assertTrue(fit_ch["vids"][0].startswith("real_long_"))
        self.assertIn("niche_interests", rep)
        self.assertIn("not_into", rep)
        niche_names = {n["name"] for n in rep["niche_interests"]}
        self.assertIn("NBA & Basketball", niche_names)
        self.assertIn("Hypertrophy & Lifting Science", niche_names)
        # NBA "game winner" must NOT be classified as Gaming
        topic_names = {t["name"] for t in rep["major_interests"]}
        self.assertNotIn("Gaming", topic_names)
        # Not-into should include mainstream blind spots like Anime & Manga and Cooking & Recipes
        not_into_names = {x["name"] for x in rep["not_into"]}
        self.assertIn("Anime & Manga", not_into_names)
        self.assertIn("Cooking & Recipes", not_into_names)

        # Verify per-year detail includes niche_interests and not_into, and HTML renders both
        yr25 = rep["by_year_detail"]["2025"]
        self.assertIn("niche_interests", yr25)
        self.assertIn("not_into", yr25)
        html = render_standalone_html(rep, rep, shareable=True)
        self.assertIn("Smaller &amp; niche interests", html)
        self.assertIn("What you're not into", html)

    def test_defaults_and_expanded_patterns(self):
        from yt_takeout_rewind.engine import (
            ANTI_INTEREST_PATTERNS,
            KNOWN_SHORTS_FIRST_CHANNELS,
            NICHE_TOPIC_PATTERNS,
            OSINT_CATEGORIES,
        )

        rep = analyze_takeout(self.demo_zip)
        self.assertEqual(rep["meta"]["timezone"], "UTC")
        self.assertIn("sambucha", KNOWN_SHORTS_FIRST_CHANNELS)

        niche_names = {n for n, _ in NICHE_TOPIC_PATTERNS}
        for expected in (
            "Hypertrophy & Lifting Science",
            "NBA & Basketball",
            "World Politics & Current Affairs",
            "Chess & Strategy Games",
            "Spaceflight & Astronomy",
            "Urbanism & Transit",
            "Photography & Filmmaking",
            "Personal Finance & Investing",
            "Culinary Technique & Food Science",
            "Motorsport & F1",
            "Retro Tech & Restoration",
        ):
            self.assertIn(expected, niche_names)
        self.assertNotIn("Polish & European Politics/Media", niche_names)

        anti_names = {n for n, _ in ANTI_INTEREST_PATTERNS}
        self.assertEqual(len(ANTI_INTEREST_PATTERNS), 14)
        for expected in ("Anime & Manga", "Cooking & Recipes", "ASMR & Mukbang", "Crypto & Day Trading", "Travel Vlogs", "Board Games & Tabletop"):
            self.assertIn(expected, anti_names)

        self.assertEqual(
            set(OSINT_CATEGORIES.keys()),
            {"health_body_sleep", "relationships_social", "locations_travel_uni", "career_finance_crypto", "exams_academics"},
        )
        from yt_takeout_rewind.engine import TOPIC_PATTERNS
        uni_rx = next(rx for name, rx in TOPIC_PATTERNS if name == "University & Study")
        self.assertNotIn("tum|", uni_rx.pattern)

    def test_duration_telemetry_shorts_by_year_loyalty_and_subscriptions(self):
        from datetime import datetime, timedelta, timezone

        watch = []
        # 2023: MainstayCh (6 plays), FadedCh (6 plays), Explorer1..3 (1 play each)
        b23 = datetime(2023, 5, 1, 10, 0, tzinfo=timezone.utc)
        for i in range(6):
            watch.append({
                "header": "YouTube",
                "title": f"Watched Woodworking Dovetailed Box #{i}",
                "titleUrl": f"https://www.youtube.com/watch?v=main23_{i}",
                "subtitles": [{"name": "MainstayCh", "url": "https://www.youtube.com/channel/UC_MAIN"}],
                "time": (b23 + timedelta(days=i, minutes=0)).isoformat().replace("+00:00", "Z"),
            })
            watch.append({
                "header": "YouTube",
                "title": f"Watched Old Pottery Wheel Lesson #{i}",
                "titleUrl": f"https://www.youtube.com/watch?v=fade23_{i}",
                "subtitles": [{"name": "FadedCh", "url": "https://www.youtube.com/channel/UC_FADE"}],
                "time": (b23 + timedelta(days=i, minutes=20)).isoformat().replace("+00:00", "Z"),
            })
        # 2024: MainstayCh (6 plays) + UnsubCh (5 plays) + 4 origami organic niche videos
        b24 = datetime(2024, 6, 1, 15, 0, tzinfo=timezone.utc)
        for i in range(6):
            watch.append({
                "header": "YouTube",
                "title": f"Watched Woodworking Joinery Guide #{i}",
                "titleUrl": f"https://www.youtube.com/watch?v=main24_{i}",
                "subtitles": [{"name": "MainstayCh", "url": "https://www.youtube.com/channel/UC_MAIN"}],
                "time": (b24 + timedelta(days=i, minutes=0)).isoformat().replace("+00:00", "Z"),
            })
        for i in range(4):
            watch.append({
                "header": "YouTube",
                "title": f"Watched Origami Tessellation Folding #{i}",
                "titleUrl": f"https://www.youtube.com/watch?v=ori24_{i}",
                "subtitles": [{"name": "PaperFoldLab", "url": "https://www.youtube.com/channel/UC_ORI"}],
                "time": (b24 + timedelta(days=10 + i, minutes=0)).isoformat().replace("+00:00", "Z"),
            })
            watch.append({
                "header": "YouTube",
                "title": f"Watched Origami Crane Variation #{i}",
                "titleUrl": f"https://www.youtube.com/watch?v=ori24b_{i}",
                "subtitles": [{"name": "PaperFoldLab", "url": "https://www.youtube.com/channel/UC_ORI"}],
                "time": (b24 + timedelta(days=10 + i, minutes=12)).isoformat().replace("+00:00", "Z"),
            })
        # 2025: MainstayCh (4 plays) + 3 Shorts so shorts_by_year has non-zero 2025
        b25 = datetime(2025, 7, 1, 18, 0, tzinfo=timezone.utc)
        for i in range(4):
            watch.append({
                "header": "YouTube",
                "title": f"Watched Woodworking Cabinet Project #{i}",
                "titleUrl": f"https://www.youtube.com/watch?v=main25_{i}",
                "subtitles": [{"name": "MainstayCh", "url": "https://www.youtube.com/channel/UC_MAIN"}],
                "time": (b25 + timedelta(days=i, minutes=0)).isoformat().replace("+00:00", "Z"),
            })
            watch.append({
                "header": "YouTube",
                "title": f"Watched Physics Quantum Field Lecture #{i}",
                "titleUrl": f"https://www.youtube.com/watch?v=phys25_{i}",
                "subtitles": [{"name": "PhysLab", "url": "https://www.youtube.com/channel/UC_PHYS"}],
                "time": (b25 + timedelta(days=i, minutes=10)).isoformat().replace("+00:00", "Z"),
            })
        for i in range(3):
            watch.append({
                "header": "YouTube",
                "title": f"Watched Clip #{i} #shorts",
                "titleUrl": f"https://www.youtube.com/shorts/sh25_{i}",
                "subtitles": [{"name": "Clipper", "url": "https://www.youtube.com/channel/UC_CLIP"}],
                "time": (b25 + timedelta(days=10, seconds=i * 30)).isoformat().replace("+00:00", "Z"),
            })

        # Add a Physics video in 2024 too so Science & Math spans >= 2 years
        watch.append({
            "header": "YouTube",
            "title": "Watched Physics Relativity Overview",
            "titleUrl": "https://www.youtube.com/watch?v=phys24_0",
            "subtitles": [{"name": "PhysLab", "url": "https://www.youtube.com/channel/UC_PHYS"}],
            "time": (b24 + timedelta(days=20)).isoformat().replace("+00:00", "Z"),
        })
        watch.append({
            "header": "YouTube",
            "title": "Watched Physics Entropy Explained",
            "titleUrl": "https://www.youtube.com/watch?v=phys24_1",
            "subtitles": [{"name": "PhysLab", "url": "https://www.youtube.com/channel/UC_PHYS"}],
            "time": (b24 + timedelta(days=21)).isoformat().replace("+00:00", "Z"),
        })
        watch.append({
            "header": "YouTube",
            "title": "Watched Physics Optics Basics",
            "titleUrl": "https://www.youtube.com/watch?v=phys24_2",
            "subtitles": [{"name": "PhysLab", "url": "https://www.youtube.com/channel/UC_PHYS"}],
            "time": (b24 + timedelta(days=22)).isoformat().replace("+00:00", "Z"),
        })

        subs_csv = "Channel ID,Channel URL,Channel title\nUC_MAIN,https://www.youtube.com/channel/UC_MAIN,MainstayCh\nUC_GHOST,https://www.youtube.com/channel/UC_GHOST,GhostCh\n"
        zpath = self.tmp_dir / "run1_metrics.zip"
        with zipfile.ZipFile(zpath, "w") as zf:
            zf.writestr("Takeout/YouTube and YouTube Music/history/watch-history.json", json.dumps(watch))
            zf.writestr("Takeout/YouTube and YouTube Music/subscriptions/subscriptions.csv", subs_csv)

        rep_all = analyze_takeout(zpath, exclude_shorts=False, granularity="month")
        rep_ns = analyze_takeout(zpath, exclude_shorts=True, granularity="month")

        # Duration telemetry
        yt = rep_ns["youtube"]
        self.assertGreater(yt["avg_duration_min"], 0)
        self.assertIn("2023", yt["avg_duration_by_year"])
        self.assertIn("2024", yt["avg_duration_by_year"])
        self.assertIn("2025", yt["avg_duration_by_year"])
        self.assertTrue(yt["avg_duration_by_month"])
        self.assertEqual(list(yt["duration_buckets"].keys()), ["<1m", "1-5m", "5-15m", "15-30m", "30m+"])
        self.assertEqual(sum(yt["duration_buckets"].values()), yt["total_plays"])

        # Per-year detail telemetry
        self.assertIn("duration_buckets", rep_ns["by_year_detail"]["2024"]["youtube"])
        self.assertIn("weekday_plays", rep_ns["by_year_detail"]["2024"]["youtube"])
        self.assertIn("weekday_plays", rep_ns["by_year_detail"]["2024"]["youtube_music"])
        self.assertIn("loyalty", rep_ns["by_year_detail"]["2024"])
        self.assertIn("subscriptions_paradox", rep_ns["by_year_detail"]["2023"])
        self.assertIn("subscriptions_paradox", rep_ns["by_year_detail"]["2024"])
        self.assertIn("subscriptions_paradox", rep_ns["by_year_detail"]["2025"])
        self.assertEqual(rep_ns["by_year_detail"]["2023"]["subscriptions_paradox"]["subscribed_plays"], 6)
        self.assertEqual(rep_ns["by_year_detail"]["2023"]["subscriptions_paradox"]["unsubscribed_plays"], 6)
        self.assertEqual(rep_ns["by_year_detail"]["2023"]["subscriptions_paradox"]["subscribed_plays_pct"], 50.0)
        self.assertEqual(rep_ns["by_year_detail"]["2025"]["subscriptions_paradox"]["subscribed_plays"], 4)

        # shorts_by_year
        sby = rep_all["shorts_impact"]["shorts_by_year"]
        self.assertEqual(sby["2023"]["shorts"], 0)
        self.assertEqual(sby["2025"]["shorts"], 3)
        self.assertGreater(sby["2025"]["shorts_pct"], 0)

        # Loyalty metrics
        loy = rep_ns["loyalty"]
        self.assertEqual(loy["unique_channels"], 4)
        self.assertEqual(loy["repeat_creator_share_pct"], 100.0)
        self.assertEqual(loy["loyalty_label"], "Focused")
        self.assertGreater(loy["top10_channel_plays_pct"], 0)
        self.assertGreater(loy["top10_channel_hours_pct"], 0)
        mainstay_names = {m["creator"] for m in loy["mainstays"]}
        self.assertIn("MainstayCh", mainstay_names)
        faded_names = {f["creator"] for f in loy["faded_favorites"]}
        self.assertIn("FadedCh", faded_names)
        self.assertEqual(loy["by_year"]["2023"]["returning_channels"], 0)
        self.assertGreater(loy["by_year"]["2024"]["returning_channels"], 0)

        # Subscriptions paradox share
        sp = rep_ns["subscriptions_paradox"]
        self.assertTrue(sp["has_subscriptions"])
        self.assertEqual(sp["subscribed_plays"], 16)
        self.assertGreater(sp["unsubscribed_plays"], 0)
        self.assertGreater(sp["subscribed_plays_pct"], 0)
        self.assertGreater(sp["subscribed_hours_pct"], 0)
        self.assertIn("GhostCh", sp["subscribed_zero_watches"])

        # Long-running topics & organic discovered niches
        lrt = rep_ns["long_running_topics"]
        self.assertTrue(any(x["active_years"] >= 2 and x["first_year"] < x["last_year"] for x in lrt))
        discovered = [n for n in rep_ns["niche_interests"] if n.get("source") == "discovered"]
        self.assertTrue(len(discovered) >= 1)
        disc_names = {n["name"].lower() for n in discovered}
        self.assertTrue("origami" in disc_names or "woodworking" in disc_names)

        # Markdown blocks
        md = render_markdown(rep_ns)
        self.assertIn("Long-Running Interests", md)
        self.assertIn("Creator Loyalty & Subscriptions", md)
        self.assertIn("Average Video Length", md)

    def test_html_audit_toggle_graphs_loyalty_and_shareable_redaction(self):
        rep_all = analyze_takeout(self.demo_zip, granularity="month")
        rep_ns = analyze_takeout(self.demo_zip, exclude_shorts=True, granularity="month")

        local_html = render_standalone_html(rep_all, rep_ns, shareable=False)
        share_html = render_standalone_html(rep_all, rep_ns, shareable=True)

        # Local HTML includes privacy_audit payload and opt-in toggle code
        self.assertIn('"privacy_audit"', local_html)
        self.assertIn("Privacy Audit: OFF", local_html)
        self.assertIn("Privacy Audit: ON", local_html)
        self.assertIn("Privacy &amp; schedule audit (local only)", local_html)

        # Shareable HTML strips privacy_audit, searches, circadian and sets shareable_redacted
        self.assertNotIn('"privacy_audit": {', share_html)
        self.assertNotIn('"searches": {', share_html)
        self.assertNotIn('"circadian": {', share_html)
        self.assertIn('"shareable_redacted": true', share_html)

        # New panels and controls exist cleanly in generated HTML
        for token in (
            "Video length &amp; duration distribution",
            "Watch time &amp; Shorts trend by year",
            "Day-of-week rhythm",
            "Loyalty &amp; subscriptions",
            "Long-running interests",
            "More details",
            "limTopics",
            "limNiches",
            "expandedTopics",
            "showAudit",
            "yd.subscriptions_paradox",
            "loyalty: visLoyalty, subp: visSubp, binges: visBinges, rankMovement, profile, blurb, spanLabel",
            "yd.binge_sessions",
        ):
            self.assertIn(token, local_html)

        # Forbidden tokens never leak
        for forbidden in ("#e8a849", "Sound Town", "SOUND TOWN", "Most rewatched videos", "opacity:0;"):
            self.assertNotIn(forbidden, local_html)
            self.assertNotIn(forbidden, share_html)

    def test_v070_multi_export_merge_and_dedupe(self):
        from datetime import datetime, timedelta, timezone
        from yt_takeout_rewind.engine import __version__

        self.assertEqual(__version__, "0.7.0")
        b = datetime(2025, 3, 1, 12, 0, tzinfo=timezone.utc)
        shared_ev = {
            "header": "YouTube",
            "title": "Watched Shared Video",
            "titleUrl": "https://www.youtube.com/watch?v=shared_1",
            "subtitles": [{"name": "ChanA", "url": "https://www.youtube.com/channel/UC_A"}],
            "time": b.isoformat().replace("+00:00", "Z"),
        }
        ev_1 = {
            "header": "YouTube",
            "title": "Watched Only Export 1",
            "titleUrl": "https://www.youtube.com/watch?v=only_1",
            "subtitles": [{"name": "ChanA", "url": "https://www.youtube.com/channel/UC_A"}],
            "time": (b + timedelta(minutes=15)).isoformat().replace("+00:00", "Z"),
        }
        ev_2 = {
            "header": "YouTube",
            "title": "Watched Only Export 2",
            "titleUrl": "https://www.youtube.com/watch?v=only_2",
            "subtitles": [{"name": "ChanB", "url": "https://www.youtube.com/channel/UC_B"}],
            "time": (b + timedelta(minutes=30)).isoformat().replace("+00:00", "Z"),
        }
        z1 = self.tmp_dir / "merge_1.zip"
        z2 = self.tmp_dir / "merge_2.zip"
        with zipfile.ZipFile(z1, "w") as zf:
            zf.writestr("Takeout/YouTube and YouTube Music/history/watch-history.json", json.dumps([shared_ev, ev_1]))
            zf.writestr("Takeout/YouTube and YouTube Music/subscriptions/subscriptions.csv", "Channel ID,Channel URL,Channel title\nUC_A,url,ChanA\n")
        with zipfile.ZipFile(z2, "w") as zf:
            zf.writestr("Takeout/YouTube and YouTube Music/history/watch-history.json", json.dumps([shared_ev, ev_2]))
            zf.writestr("Takeout/YouTube and YouTube Music/subscriptions/subscriptions.csv", "Channel ID,Channel URL,Channel title\nUC_A,url,ChanA\nUC_B,url,ChanB\n")

        rep = analyze_takeout([z1, z2])
        self.assertEqual(rep["meta"]["sources_merged"], 2)
        self.assertEqual(rep["youtube"]["total_plays"], 3)
        self.assertEqual(rep["subscriptions_paradox"]["subscribed_count"], 2)

    def test_v070_i18n_languages_markdown_and_html(self):
        from yt_takeout_rewind.engine import SUPPORTED_LANGS

        self.assertEqual(SUPPORTED_LANGS, ("en", "pl", "de", "es", "fr"))
        expected_md_titles = {
            "pl": "Podsumowanie YouTube i YouTube Music",
            "de": "YouTube Rewind & YouTube Music Rückblick",
            "es": "Resumen de YouTube y YouTube Music",
            "fr": "Rétrospective YouTube et YouTube Music",
        }
        for lg, title in expected_md_titles.items():
            rep = analyze_takeout(self.demo_zip, lang=lg)
            self.assertEqual(rep["meta"]["language"], lg)
            self.assertIn(title, render_markdown(rep))
            html = render_standalone_html(rep, rep, shareable=True, lang=lg)
            self.assertIn(f'<html lang="{lg}">', html)
            self.assertIn(f'const uiLang = "{lg}";', html)
            self.assertNotIn('id="lang-sel"', html)
            self.assertNotIn('<select id="lang-sel"', html)

    def test_v070_binges_rank_movement_search_funnel_and_profile(self):
        from datetime import datetime, timedelta, timezone

        watch = []
        searches = []
        b24 = datetime(2024, 4, 1, 9, 0, tzinfo=timezone.utc)
        # 2024 session spanning 3 distinct topics -> rabbit hole
        titles_24 = [
            ("Python coding tutorial", "CodeCh", "UC_CODE"),
            ("Quantum physics black hole", "SciCh", "UC_SCI"),
            ("World war history empire", "HistCh", "UC_HIST"),
            ("Stock market inflation economy", "FinCh", "UC_FIN"),
        ]
        for i, (tit, ch, cid) in enumerate(titles_24):
            dt = b24 + timedelta(minutes=i * 12)
            watch.append({
                "header": "YouTube",
                "title": f"Watched {tit}",
                "titleUrl": f"https://www.youtube.com/watch?v=rh_{i}",
                "subtitles": [{"name": ch, "url": f"https://www.youtube.com/channel/{cid}"}],
                "time": dt.isoformat().replace("+00:00", "Z"),
            })
        searches.append({
            "header": "YouTube",
            "title": "Searched for python tutorial",
            "titleUrl": "https://www.youtube.com/results?search_query=python",
            "time": (b24 - timedelta(minutes=3)).isoformat().replace("+00:00", "Z"),
        })
        b25 = datetime(2025, 4, 1, 20, 0, tzinfo=timezone.utc)
        for i in range(4):
            watch.append({
                "header": "YouTube",
                "title": f"Watched Stock market investing #{i}",
                "titleUrl": f"https://www.youtube.com/watch?v=f25_{i}",
                "subtitles": [{"name": "FinCh", "url": "https://www.youtube.com/channel/UC_FIN"}],
                "time": (b25 + timedelta(minutes=i * 15)).isoformat().replace("+00:00", "Z"),
            })
        watch.append({
            "header": "YouTube",
            "title": "Watched Python coding tips",
            "titleUrl": "https://www.youtube.com/watch?v=c25_0",
            "subtitles": [{"name": "CodeCh", "url": "https://www.youtube.com/channel/UC_CODE"}],
            "time": (b25 + timedelta(hours=2)).isoformat().replace("+00:00", "Z"),
        })

        zpath = self.tmp_dir / "v070_analytics.zip"
        with zipfile.ZipFile(zpath, "w") as zf:
            zf.writestr("Takeout/YouTube and YouTube Music/history/watch-history.json", json.dumps(watch))
            zf.writestr("Takeout/YouTube and YouTube Music/history/search-history.json", json.dumps(searches))

        rep = analyze_takeout(zpath)
        bs = rep["binge_sessions"]
        self.assertGreaterEqual(len(bs["longest_sessions"]), 1)
        self.assertGreaterEqual(len(bs["biggest_marathon_days"]), 1)
        self.assertGreaterEqual(len(bs["rabbit_holes"]), 1)
        self.assertGreaterEqual(len(bs["rabbit_holes"][0]["topic_chain"]), 3)
        self.assertIn("binge_sessions", rep["by_year_detail"]["2024"])
        self.assertIn("binge_sessions", rep["by_year_detail"]["2025"])
        self.assertTrue(all(s["date"].startswith("2024-") for s in rep["by_year_detail"]["2024"]["binge_sessions"]["longest_sessions"]))
        self.assertTrue(all(s["date"].startswith("2025-") for s in rep["by_year_detail"]["2025"]["binge_sessions"]["longest_sessions"]))

        rm = rep["rank_movement"]
        self.assertEqual(rm["years"], ["2024", "2025"])
        self.assertTrue(rm["channels"])
        self.assertIn("ranks", rm["channels"][0])
        self.assertIn("delta", rm["channels"][0])

        self.assertEqual(rep["searches"]["by_year"]["2024"], 1)
        leads = rep["searches"]["search_to_channel_leads"]
        self.assertEqual(leads[0]["channel"], "CodeCh")
        self.assertEqual(leads[0]["leads"], 1)

        cp = rep["content_profile"]
        self.assertTrue(cp["language_mix"])
        self.assertEqual(len(cp["time_of_day"]), 4)
        self.assertIn("top1_pct", cp["channel_concentration"])
        self.assertIn("content_profile", rep["by_year_detail"]["2024"])

        # Redacted in --shareable HTML
        share_html = render_standalone_html(rep, rep, shareable=True)
        self.assertNotIn("search_to_channel_leads\": [", share_html)

    def test_v070_compare_and_cli_compact_and_html_ui(self):
        from yt_takeout_rewind.engine import compare_reports, render_compare_markdown
        import yt_takeout_rewind.cli as cli_mod

        rep_a = analyze_takeout(self.demo_zip, exclude_shorts=True)
        rep_b = json.loads(json.dumps(rep_a))
        # Mutate B slightly so there are unique entries too
        rep_b["youtube"]["top_creators"].append({"creator": "UniqueFriendCh", "plays": 25})
        blend = compare_reports(rep_a, rep_b, "Alice", "Bob")
        self.assertGreater(blend["overlap_score_pct"], 50.0)
        self.assertIn("UniqueFriendCh", blend["unique_to_b"]["channels"])
        md = render_compare_markdown(blend, lang="es")
        self.assertIn("Comparación", md)

        ja = self.tmp_dir / "rep_a.json"
        jb = self.tmp_dir / "rep_b.json"
        cout_md = self.tmp_dir / "blend.md"
        cout_js = self.tmp_dir / "blend.json"
        ja.write_text(json.dumps(rep_a), encoding="utf-8")
        jb.write_text(json.dumps(rep_b), encoding="utf-8")
        self.assertEqual(cli_main(["compare", str(ja), str(jb), "--label-a", "Alice", "--label-b", "Bob", "--lang", "de", "-o", str(cout_md)]), 0)
        self.assertEqual(cli_main(["compare", str(ja), str(jb), "-o", str(cout_js)]), 0)
        self.assertIn("Vergleich", cout_md.read_text(encoding="utf-8"))
        self.assertEqual(json.loads(cout_js.read_text(encoding="utf-8"))["label_a"], "Person A")

        # Verify --compact-images forwards compact=True to covers helper
        seen = {}
        orig_enrich = cli_mod.enrich_reports_with_covers_and_bios
        def fake_enrich(ra, rn, **kw):
            seen.update(kw)
            return 0
        cli_mod.enrich_reports_with_covers_and_bios = fake_enrich
        try:
            html_out = self.tmp_dir / "compact.html"
            self.assertEqual(cli_main(["html", str(self.demo_zip), "--compact-images", "-o", str(html_out)]), 0)
        finally:
            cli_mod.enrich_reports_with_covers_and_bios = orig_enrich
        self.assertTrue(seen.get("compact"))

        # Check high-visibility trivia, bump chart, print/export controls, zero clashing red
        html = render_standalone_html(rep_a, rep_a, shareable=False)
        for token in (
            "quiz-badge-ok",
            "quiz-badge-no",
            "2px dashed #94a3b8",
            "text-decoration:line-through",
            "wrong_feedback",
            "renderBumpChart",
            "Export CSV",
            "Export JSON",
            "Print / Save PDF",
            "1080×1920",
            "1920×1080",
            "@media print",
        ):
            self.assertIn(token, html)
        self.assertNotIn("rgba(210,95,95", html)

    def test_duration_30m_plus_and_shorts_filter_consistency(self):
        from datetime import datetime, timedelta, timezone

        watch = []
        b = datetime(2025, 8, 1, 10, 0, tzinfo=timezone.utc)
        # 45-minute (2700s) gap video -> must land in duration_buckets["30m+"]
        watch.append({
            "header": "YouTube",
            "title": "Watched Full Linear Algebra Lecture",
            "titleUrl": "https://www.youtube.com/watch?v=long45_0",
            "subtitles": [{"name": "MathLab", "url": "https://www.youtube.com/channel/UC_MATH"}],
            "time": b.isoformat().replace("+00:00", "Z"),
        })
        watch.append({
            "header": "YouTube",
            "title": "Watched Second Physics Lecture",
            "titleUrl": "https://www.youtube.com/watch?v=long45_1",
            "subtitles": [{"name": "MathLab", "url": "https://www.youtube.com/channel/UC_MATH"}],
            "time": (b + timedelta(minutes=45)).isoformat().replace("+00:00", "Z"),
        })
        # Shorts-only Gaming videos so exclude_shorts=False vs True shifts topics/buckets/loyalty/profile
        for i in range(4):
            watch.append({
                "header": "YouTube",
                "title": f"Watched Minecraft Gameplay Clip #{i} #shorts",
                "titleUrl": f"https://www.youtube.com/shorts/mc_{i}",
                "subtitles": [{"name": "ShortsGamer", "url": "https://www.youtube.com/channel/UC_SG"}],
                "time": (b + timedelta(hours=3, seconds=i * 30)).isoformat().replace("+00:00", "Z"),
            })
        # Second year entry for rank movement comparison
        b24 = datetime(2024, 8, 1, 10, 0, tzinfo=timezone.utc)
        watch.append({
            "header": "YouTube",
            "title": "Watched Linear Algebra Intro",
            "titleUrl": "https://www.youtube.com/watch?v=long24_0",
            "subtitles": [{"name": "MathLab", "url": "https://www.youtube.com/channel/UC_MATH"}],
            "time": b24.isoformat().replace("+00:00", "Z"),
        })

        zpath = self.tmp_dir / "dur_and_shorts.zip"
        with zipfile.ZipFile(zpath, "w") as zf:
            zf.writestr("Takeout/YouTube and YouTube Music/history/watch-history.json", json.dumps(watch))

        rep_all = analyze_takeout(zpath, exclude_shorts=False)
        rep_ns = analyze_takeout(zpath, exclude_shorts=True)

        # 45m gap lands in 30m+ bucket while wall_hours remains bounded by max_gap_s/tail_s (not 0.75h)
        self.assertGreaterEqual(rep_ns["youtube"]["duration_buckets"]["30m+"], 1)
        self.assertGreaterEqual(rep_ns["youtube"]["duration_bucket_hours"]["30m+"], 0.7)
        self.assertGreaterEqual(rep_all["youtube"]["duration_buckets"]["<1m"], 3)
        self.assertEqual(rep_ns["youtube"]["duration_buckets"]["<1m"], 0)
        self.assertEqual(rep_ns["youtube"]["duration_bucket_hours"]["<1m"], 0.0)

        # Shorts-included includes Gaming topic and ShortsGamer channel; Shorts-excluded removes both
        self.assertIn("Gaming", {t["name"] for t in rep_all["major_interests"]})
        self.assertNotIn("Gaming", {t["name"] for t in rep_ns["major_interests"]})
        self.assertIn("ShortsGamer", {c["name"] for c in rep_all["rank_movement"]["channels"]})
        self.assertNotIn("ShortsGamer", {c["name"] for c in rep_ns["rank_movement"]["channels"]})
        self.assertGreater(rep_all["loyalty"]["unique_channels"], rep_ns["loyalty"]["unique_channels"])
        self.assertGreater(
            rep_all["content_profile"]["time_of_day"][1]["plays"],
            rep_ns["content_profile"]["time_of_day"][1]["plays"],
        )
        self.assertNotEqual(rep_all["binge_sessions"]["longest_sessions"], rep_ns["binge_sessions"]["longest_sessions"])


if __name__ == "__main__":
    unittest.main()
