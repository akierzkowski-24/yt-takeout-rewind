#!/usr/bin/env python3
"""
Generate a realistic 100% synthetic multi-year Google Takeout .zip archive
for testing, CI, and demo screenshots (contains zero real user data).
"""
from __future__ import annotations

import json
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path


def build_demo_zip(out_path: str | Path) -> Path:
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    watch = []
    search = []
    base_2023 = datetime(2023, 3, 1, 23, 30, tzinfo=timezone.utc)

    # 2023: Late-night Shorts era (120 rapid-fire plays)
    for i in range(120):
        dt = base_2023 + timedelta(days=i // 4, seconds=(i % 4) * 45)
        watch.append({
            "header": "YouTube",
            "title": f"Watched Quick Trivia Fact #{i} #shorts",
            "titleUrl": f"https://www.youtube.com/watch?v=short_{i}",
            "subtitles": [{"name": "RapidShortsCreator", "url": "https://www.youtube.com/channel/UC_SHORTS"}],
            "time": dt.isoformat().replace("+00:00", "Z"),
        })

    # 2024: Paused watch history year (only 5 videos, but 220 searches!)
    for i in range(5):
        dt = datetime(2024, 6, 10 + i, 14, 0, tzinfo=timezone.utc)
        watch.append({
            "header": "YouTube",
            "title": f"Watched Deep Physics Documentary #{i}",
            "titleUrl": f"https://www.youtube.com/watch?v=phys_{i}",
            "subtitles": [{"name": "ScienceExplained", "url": "https://www.youtube.com/channel/UC_SCI"}],
            "time": dt.isoformat().replace("+00:00", "Z"),
        })
    for i in range(220):
        dt = datetime(2024, 1, 2, 18, 0, tzinfo=timezone.utc) + timedelta(days=i)
        search.append({
            "header": "YouTube",
            "title": f"Searched for rust systems programming lecture {i % 15}",
            "titleUrl": "https://www.youtube.com/results?search_query=rust",
            "time": dt.isoformat().replace("+00:00", "Z"),
        })

    # 2025: Long-form EN/PL/DE podcasting + YouTube Music + 1 Flash Micro-Era + 1 Offline Sync Burst
    base_2025 = datetime(2025, 1, 5, 8, 30, tzinfo=timezone.utc)
    for d in range(180):
        day_dt = base_2025 + timedelta(days=d)
        # Morning EN lecture (rewatched high-replay item)
        watch.append({
            "header": "YouTube",
            "title": "Watched Lecture 15: Projections onto Subspaces",
            "titleUrl": f"https://www.youtube.com/watch?v=mit_lin_{(d % 6)}",
            "subtitles": [{"name": "OpenUniversityMath", "url": "https://www.youtube.com/channel/UC_MATH"}],
            "time": day_dt.isoformat().replace("+00:00", "Z"),
        })
        # Polish commentary at +25 min
        watch.append({
            "header": "YouTube",
            "title": f"Watched Dlaczego historia gospodarcza Polski zaskakuje #{d}",
            "titleUrl": f"https://www.youtube.com/watch?v=pl_pod_{d}",
            "subtitles": [{"name": "Kanał Analiz", "url": "https://www.youtube.com/channel/UC_PL_UNSUB"}],
            "time": (day_dt + timedelta(minutes=25)).isoformat().replace("+00:00", "Z"),
        })
        # German doc every 3rd day
        if d % 3 == 0:
            watch.append({
                "header": "YouTube",
                "title": f"Watched Der große Infrastruktur Report #{d}",
                "titleUrl": f"https://www.youtube.com/watch?v=de_doc_{d}",
                "subtitles": [{"name": "DokuWerk", "url": "https://www.youtube.com/channel/UC_DE"}],
                "time": (day_dt + timedelta(minutes=50)).isoformat().replace("+00:00", "Z"),
            })
        # Community post scroll (must be separated!)
        watch.append({
            "header": "YouTube",
            "title": f"Viewed Daily meme post #{d}",
            "titleUrl": f"https://www.youtube.com/post/Ugkx_demo_{d}",
            "subtitles": [{"name": "MemeBoard", "url": "https://www.youtube.com/channel/UC_MEME"}],
            "time": (day_dt + timedelta(hours=3)).isoformat().replace("+00:00", "Z"),
        })
        # Afternoon YT Music tracks
        for s in range(4):
            is_autumn_doom = d > 130
            artist = "Draconian - Topic" if is_autumn_doom else "Orbit Culture Official - Topic"
            song = f"Sorrow of Silence {(s % 3) + 1}" if is_autumn_doom else f"North Star {(s % 4) + 1}"
            watch.append({
                "header": "YouTube Music",
                "title": f"Watched {song}",
                "titleUrl": f"https://music.youtube.com/watch?v=ytm_{s}_{is_autumn_doom}",
                "subtitles": [{"name": artist, "url": "https://www.youtube.com/channel/UC_ART"}],
                "time": (day_dt + timedelta(hours=6, minutes=s * 4)).isoformat().replace("+00:00", "Z"),
            })

    # Concentrated 14-day Flash Micro-Era (22 plays in March 2025)
    for k in range(22):
        dt = datetime(2025, 3, 10, 19, 0, tzinfo=timezone.utc) + timedelta(hours=k * 12)
        watch.append({
            "header": "YouTube",
            "title": f"Watched Econometrics Crash Course Part {k + 1}",
            "titleUrl": f"https://www.youtube.com/watch?v=econ_{k}",
            "subtitles": [{"name": "MetricsLab", "url": "https://www.youtube.com/channel/UC_ECON"}],
            "time": dt.isoformat().replace("+00:00", "Z"),
        })

    # Offline reconnect sync dump (12 tracks within 1.2 seconds)
    burst_t = datetime(2025, 5, 20, 17, 15, 0, tzinfo=timezone.utc)
    for b in range(12):
        watch.append({
            "header": "YouTube Music",
            "title": f"Watched Offline Tunnel Track {b + 1}",
            "titleUrl": f"https://music.youtube.com/watch?v=tunnel_{b}",
            "subtitles": [{"name": "Insomnium - Topic", "url": "https://www.youtube.com/channel/UC_INS"}],
            "time": (burst_t + timedelta(milliseconds=b * 95)).isoformat().replace("+00:00", "Z"),
        })

    # 3 Removed / Deleted videos + 1 Google Ad (to be filtered)
    for r in range(3):
        watch.append({
            "header": "YouTube",
            "title": "Watched a video that has been removed",
            "time": (base_2025 + timedelta(days=r + 1, hours=2)).isoformat().replace("+00:00", "Z"),
        })
    watch.append({
        "header": "YouTube",
        "title": "Watched Sponsored Product Spot",
        "titleUrl": "https://www.youtube.com/watch?v=ad_1",
        "details": [{"name": "From Google Ads"}],
        "time": base_2025.isoformat().replace("+00:00", "Z"),
    })

    with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("Takeout/YouTube and YouTube Music/history/watch-history.json", json.dumps(watch, indent=2))
        zf.writestr("Takeout/YouTube and YouTube Music/history/search-history.json", json.dumps(search, indent=2))
        zf.writestr(
            "Takeout/YouTube and YouTube Music/subscriptions/subscriptions.csv",
            "Channel ID,Channel URL,Channel title\nUC_MATH,https://youtube.com/channel/UC_MATH,OpenUniversityMath\nUC_GHOST,https://youtube.com/channel/UC_GHOST,NeverWatchedChannel\n",
        )
        zf.writestr(
            "Takeout/YouTube and YouTube Music/channels/channel.csv",
            "Channel ID,Channel title (Original),Channel visibility\nUC_DEMO_USER,Demo Handle,Public\n",
        )
        zf.writestr(
            "Takeout/YouTube and YouTube Music/live chats/live chats.csv",
            'Live chat ID,Channel ID,Live chat create timestamp,Price,Video ID,Live chat text\nlc1,UC_X,2021-05-01T15:00:00Z,0,v1,"{""text"":""hello from 8th grade""}"\n',
        )
        zf.writestr(
            "Takeout/YouTube and YouTube Music/playlists/playlists.csv",
            "Playlist ID,Playlist title (original),Playlist visibility\nPL1,Secret Diary Mix,Private\nPL2,Public Workout Mix,Public\n",
        )
        zf.writestr(
            "Takeout/YouTube and YouTube Music/playlists/Secret Diary Mix videos.csv",
            "Video ID,Playlist video creation timestamp\nsec_1,2025-02-01T00:00:00Z\n",
        )
        zf.writestr(
            "Takeout/YouTube and YouTube Music/playlists/Public Workout Mix videos.csv",
            "Video ID,Playlist video creation timestamp\npub_1,2025-02-01T00:00:00Z\n",
        )
    return out


if __name__ == "__main__":
    target = Path(__file__).resolve().parent / "demo_takeout.zip"
    build_demo_zip(target)
    print(f"Generated synthetic demo Takeout archive at {target}")
