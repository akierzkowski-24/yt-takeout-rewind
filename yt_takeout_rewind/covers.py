"""
Online cover-art, channel avatar & short-bio resolver using Python stdlib only (zero pip dependencies).
- Resolves official 1:1 album/track artwork + genre via iTunes Search API & Deezer API with strict artist+track scoring.
- Verifies active YouTube video thumbnails via i.ytimg.com (tries hqdefault first, skipping 404/grey placeholders).
- Best-effort fetches real YouTube channel avatars (og:image) for channel cards.
- Fetches verified Wikipedia blurbs (rejecting unrelated/disambiguation pages).
- Embeds compact base64 data URIs so exported HTML files render cleanly offline, in CSP sandboxes, and when shared.
"""
from __future__ import annotations

import base64
import concurrent.futures
import json
import re
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

USER_AGENT = "yt-takeout-rewind/0.7"
YT_CONSENT_COOKIE = "SOCS=CAESHAgBEhJnd3NfMjAyMzA4MTAtMF9SQzIaAmVuIAEaBgiA_LyaBg"

_NOISE_BRACKET_RE = re.compile(
    r"[\(\[][^\)\]]*(?:official|video|audio|lyric|lyrics|visualizer|remaster|remastered|hd|4k|hq|live|version|explicit|clean|music video|full album|mv|clip)[^\)\]]*[\)\]]",
    re.I,
)
_FEAT_RE = re.compile(r"\s+(?:feat\.?|ft\.?|featuring)\s+.*$", re.I)
_PUNCT_RE = re.compile(r"[^\w\s]", re.UNICODE)
_SPACE_RE = re.compile(r"\s+")

_VERSION_PENALTY_TOKENS = (
    "cover", "tribute", "karaoke", "8-bit", "8 bit", "lullaby",
    "instrumental", "piano", "acoustic", "remix", "sped up", "slowed",
    "reverb", "nightcore", "lo-fi", "lofi", "backing track", "in the style of",
)

_MUSIC_BIO_KEYWORDS = (
    "band", "musician", "singer", "songwriter", "rapper", "producer", "composer",
    "metal", "deathcore", "rock", "pop", "hip hop", "hip-hop", "electronic", "jazz",
    "music", "album", "vocalist", "guitarist", "drummer", "duo", "group", "artist",
    "record", "discography", "genre",
)
_YT_BIO_KEYWORDS = (
    "youtube", "youtuber", "channel", "content creator", "video", "podcast",
    "podcaster", "streamer", "journalist", "educator", "comedy", "comedian",
    "filmmaker", "commentator", "series", "host", "media", "online", "web series",
    "broadcast", "network", "news", "science",
)

_OG_IMAGE_RE = re.compile(
    r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
    re.I,
)
_OG_IMAGE_ALT_RE = re.compile(
    r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']',
    re.I,
)
_AVATAR_SIZE_RE = re.compile(r"=s\d+")


def _http_get(url: str, timeout: float = 3.5, headers: dict[str, str] | None = None) -> bytes | None:
    hdrs = {"User-Agent": USER_AGENT}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                return None
            return resp.read()
    except Exception:
        return None


def _to_data_uri(img_bytes: bytes, mime: str = "image/jpeg") -> str:
    return f"data:{mime};base64," + base64.b64encode(img_bytes).decode("ascii")


def _shrink_jpeg_bytes(img_bytes: bytes, max_px: int = 320, quality: int = 72) -> bytes:
    """Optionally downscale large images using macOS sips (stdlib only). Falls back silently."""
    if len(img_bytes) <= 28000:
        return img_bytes
    sips = shutil.which("sips")
    if not sips:
        return img_bytes
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            src = Path(tmpdir) / "in.img"
            dst = Path(tmpdir) / "out.jpg"
            src.write_bytes(img_bytes)
            proc = subprocess.run(
                [
                    sips,
                    "-Z",
                    str(int(max_px)),
                    "-s",
                    "format",
                    "jpeg",
                    "-s",
                    "formatOptions",
                    str(int(quality)),
                    str(src),
                    "--out",
                    str(dst),
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=5,
                check=False,
            )
            if proc.returncode == 0 and dst.exists():
                out = dst.read_bytes()
                if 0 < len(out) < len(img_bytes):
                    return out
    except Exception:
        pass
    return img_bytes


def _clean_track_query(text: str) -> str:
    s = _NOISE_BRACKET_RE.sub(" ", text or "")
    s = _FEAT_RE.sub("", s)
    s = s.replace(" - Topic", "").replace(" Official", "")
    return _SPACE_RE.sub(" ", s).strip()


def _norm(text: str) -> str:
    s = _clean_track_query(text).lower()
    s = _PUNCT_RE.sub(" ", s)
    return _SPACE_RE.sub(" ", s).strip()


def _score_music_candidate(
    cand_artist: str,
    cand_track: str,
    artist_hint: str,
    track_hint: str,
) -> tuple[int, int, int]:
    """Return (total_score, artist_score, track_score) for a music search candidate."""
    na = _norm(cand_artist)
    nt = _norm(cand_track)
    ah = _norm(artist_hint)
    th = _norm(track_hint)

    artist_score = 0
    if ah:
        if na == ah:
            artist_score = 60
        elif ah in na or na in ah:
            artist_score = 35
        else:
            # Check strong token overlap for multi-word artist names
            a_toks = {w for w in ah.split() if len(w) > 1}
            c_toks = {w for w in na.split() if len(w) > 1}
            if a_toks and len(a_toks & c_toks) / len(a_toks) >= 0.8:
                artist_score = 30

    track_score = 0
    if th:
        if nt == th:
            track_score = 80
        elif nt.startswith(th) or th.startswith(nt):
            track_score = 55
        elif th in nt or nt in th:
            track_score = 45
        else:
            t_toks = {w for w in th.split() if len(w) > 1}
            c_toks = {w for w in nt.split() if len(w) > 1}
            if t_toks:
                overlap = len(t_toks & c_toks) / len(t_toks)
                if overlap >= 0.7:
                    track_score = 35
                elif overlap >= 0.5 and len(t_toks) >= 2:
                    track_score = 20

    penalty = 0
    if na == "various artists" and ah != "various artists":
        penalty -= 30
    cand_low = (cand_track or "").lower()
    hint_low = (track_hint or "").lower()
    artist_low = (cand_artist or "").lower()
    for tok in _VERSION_PENALTY_TOKENS:
        if (tok in cand_low or tok in artist_low) and tok not in hint_low and tok not in (artist_hint or "").lower():
            penalty -= 50
            break

    return (artist_score + track_score + penalty, artist_score, track_score)


def _pick_best_itunes(results: list[dict], artist_hint: str, track_hint: str) -> tuple[dict | None, int, int]:
    best_item = None
    best_key = (-9999, -1, -1)
    for item in results:
        total, ascore, tscore = _score_music_candidate(
            item.get("artistName") or "",
            item.get("trackName") or "",
            artist_hint,
            track_hint,
        )
        if artist_hint and ascore <= 0:
            continue
        if total > best_key[0]:
            best_key = (total, ascore, tscore)
            best_item = item
    return best_item, best_key[1], best_key[2]


def _pick_best_deezer(data: list[dict], artist_hint: str, track_hint: str) -> tuple[dict | None, int, int]:
    best_item = None
    best_key = (-9999, -1, -1)
    for item in data:
        total, ascore, tscore = _score_music_candidate(
            (item.get("artist") or {}).get("name") or "",
            item.get("title") or "",
            artist_hint,
            track_hint,
        )
        if artist_hint and ascore <= 0:
            continue
        if total > best_key[0]:
            best_key = (total, ascore, tscore)
            best_item = item
    return best_item, best_key[1], best_key[2]


def fetch_music_cover_and_genre(
    query: str,
    artist_hint: str = "",
    track_hint: str = "",
    compact: bool = False,
) -> tuple[str, str]:
    """Return (data_uri_or_empty, genre_or_empty) from iTunes Search API (with Deezer fallback).

    Scores every candidate on BOTH artistName and trackName (when track_hint is supplied),
    penalizes covers/tributes/karaoke, and refuses to return an unrelated artist's artwork.
    """
    clean_q = _clean_track_query(query) or query
    q = urllib.parse.quote(clean_q)
    artist_only_fallback: tuple[str, str] | None = None
    itunes_size = "240x240bb" if compact else "400x400bb"

    raw = _http_get(f"https://itunes.apple.com/search?term={q}&media=music&entity=song&limit=10")
    if raw:
        try:
            res = json.loads(raw.decode("utf-8", errors="replace")).get("results", [])
            if res:
                chosen, ascore, tscore = _pick_best_itunes(res, artist_hint, track_hint)
                if chosen:
                    art_url = (chosen.get("artworkUrl100") or "").replace("100x100bb", itunes_size)
                    genre = chosen.get("primaryGenreName") or ""
                    if art_url:
                        if not track_hint or tscore > 0:
                            img = _http_get(art_url)
                            if img and len(img) > 1500:
                                if compact:
                                    img = _shrink_jpeg_bytes(img, max_px=240, quality=72)
                                return _to_data_uri(img), genre
                        elif ascore > 0 and artist_only_fallback is None:
                            artist_only_fallback = (art_url, genre)
        except Exception:
            pass

    # Fallback: Deezer public search API
    raw_dz = _http_get(f"https://api.deezer.com/search?q={q}&limit=10")
    if raw_dz:
        try:
            data = json.loads(raw_dz.decode("utf-8", errors="replace")).get("data", [])
            if data:
                chosen, ascore, tscore = _pick_best_deezer(data, artist_hint, track_hint)
                if chosen:
                    alb = chosen.get("album") or {}
                    art = chosen.get("artist") or {}
                    if compact:
                        cover = (
                            alb.get("cover_medium")
                            or art.get("picture_medium")
                            or alb.get("cover_big")
                            or art.get("picture_big")
                        )
                    else:
                        cover = (
                            alb.get("cover_big")
                            or alb.get("cover_medium")
                            or art.get("picture_big")
                            or art.get("picture_medium")
                        )
                    if cover:
                        if not track_hint or tscore > 0:
                            img = _http_get(cover)
                            if img and len(img) > 1500:
                                if compact:
                                    img = _shrink_jpeg_bytes(img, max_px=240, quality=72)
                                return _to_data_uri(img), ""
                        elif ascore > 0 and artist_only_fallback is None:
                            artist_only_fallback = (cover, "")
        except Exception:
            pass

    if artist_only_fallback:
        art_url, genre = artist_only_fallback
        img = _http_get(art_url)
        if img and len(img) > 1500:
            if compact:
                img = _shrink_jpeg_bytes(img, max_px=240, quality=72)
            return _to_data_uri(img), genre
    return "", ""


def fetch_youtube_thumbnail(candidate_vids: list[str], compact: bool = False) -> str:
    """Try candidate video IDs in priority order, skipping HTTP 404 and tiny grey placeholders."""
    tiers = (
        (("mqdefault.jpg", 2200), ("hqdefault.jpg", 3500))
        if compact
        else (("hqdefault.jpg", 3500), ("mqdefault.jpg", 2200))
    )
    for vid in candidate_vids:
        if not vid:
            continue
        for fname, min_bytes in tiers:
            img = _http_get(f"https://i.ytimg.com/vi/{vid}/{fname}")
            if img and len(img) > min_bytes:
                if compact:
                    img = _shrink_jpeg_bytes(img, max_px=320, quality=70)
                return _to_data_uri(img)
    return ""


def fetch_youtube_channel_avatar(ch_id: str, compact: bool = False) -> str:
    """Best-effort fetch of a YouTube channel's profile avatar (og:image). Returns '' if unavailable."""
    cid = (ch_id or "").strip()
    if not cid or not re.match(r"^[A-Za-z0-9_-]{8,}$", cid):
        return ""
    page = _http_get(
        f"https://www.youtube.com/channel/{cid}",
        timeout=3.5,
        headers={
            "Cookie": YT_CONSENT_COOKIE,
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    if not page:
        return ""
    html = page.decode("utf-8", errors="replace")
    m = _OG_IMAGE_RE.search(html) or _OG_IMAGE_ALT_RE.search(html)
    if not m:
        return ""
    img_url = m.group(1).replace("&amp;", "&")
    if "yt3.googleusercontent.com" not in img_url and "yt3.ggpht.com" not in img_url:
        return ""
    target_size = "=s176" if compact else "=s240"
    img_url = _AVATAR_SIZE_RE.sub(target_size, img_url, count=1)
    img = _http_get(img_url, timeout=3.5)
    if img and len(img) > 1500:
        if compact:
            img = _shrink_jpeg_bytes(img, max_px=176, quality=72)
        return _to_data_uri(img)
    return ""


def _bio_is_relevant(extract: str, hints: tuple[str, ...]) -> bool:
    if not hints:
        return True
    low = extract.lower()
    if any(h in ("band", "musician") for h in hints):
        return any(kw in low for kw in _MUSIC_BIO_KEYWORDS)
    if any(h in ("YouTuber", "YouTube channel") for h in hints):
        return any(kw in low for kw in _YT_BIO_KEYWORDS)
    return True


def fetch_wikipedia_blurb(name: str, hints: tuple[str, ...] | str = ()) -> str:
    """Fetch a verified 1–2 sentence Wikipedia summary for an artist or YouTube channel."""
    hint_list = (hints,) if isinstance(hints, str) and hints else tuple(hints)
    candidates = [f"{name} ({h})" for h in hint_list] + [name]
    for candidate in candidates:
        slug = urllib.parse.quote(candidate.replace(" ", "_"))
        raw = _http_get(f"https://en.wikipedia.org/api/rest_v1/page/summary/{slug}", timeout=2.5)
        if not raw:
            continue
        try:
            obj = json.loads(raw.decode("utf-8", errors="replace"))
            if obj.get("type") == "disambiguation":
                continue
            extract = (obj.get("extract") or "").strip()
            if not extract:
                continue
            if not _bio_is_relevant(extract, hint_list):
                continue
            sents = extract.split(". ")
            blurb = ". ".join(sents[:2]).strip()
            if not blurb.endswith("."):
                blurb += "."
            return blurb[:260]
        except Exception:
            continue
    return ""


def enrich_reports_with_covers_and_bios(
    rep_all: dict,
    rep_ns: dict,
    max_items: int = 20,
    compact: bool = False,
) -> int:
    """Concurrently resolve & embed base64 covers, channel avatars + verified bios into report dicts in-place.
    Returns count of resolved images. Safe offline (simply returns 0 if network is unavailable).
    """
    music_cover_cache: dict[str, tuple[str, str]] = {}
    yt_thumb_cache: dict[str, str] = {}
    yt_avatar_cache: dict[str, str] = {}
    bio_cache: dict[str, str] = {}

    artists = rep_all.get("youtube_music", {}).get("top_creators", [])[:max_items]
    songs = rep_all.get("youtube_music", {}).get("top_items", [])[:12]
    m_champs = rep_all.get("youtube_music", {}).get("monthly_champions", [])[-30:]

    chs_ns = rep_ns.get("youtube", {}).get("top_creators", [])[:max_items]
    chs_all = rep_all.get("youtube", {}).get("top_creators", [])[:max_items]
    vids_top = rep_ns.get("youtube", {}).get("top_items", [])[:8]

    music_queries: dict[str, tuple[str, str, str]] = {}
    for a in artists:
        music_queries[f"art::{a['creator']}"] = (a["creator"], a["creator"], "")
    for s in songs:
        cr = s.get("creator") or ""
        t = s.get("title") or ""
        music_queries[f"sng::{cr}::{t}"] = (f"{cr} {_clean_track_query(t)}", cr, t)
    for mc in m_champs:
        cr = mc.get("top_creator")
        if cr and cr != "—" and f"art::{cr}" not in music_queries:
            music_queries[f"art::{cr}"] = (cr, cr, "")

    yt_targets: dict[str, list[str]] = {}
    avatar_targets: dict[str, str] = {}
    for c in chs_ns + chs_all:
        k = f"ch::{c['creator']}"
        if k not in yt_targets:
            yt_targets[k] = c.get("vids") or ([c["vid"]] if c.get("vid") else [])
        if c.get("ch_id") and k not in avatar_targets:
            avatar_targets[k] = c["ch_id"]
    for v in vids_top:
        yt_targets[f"vid::{v['title']}"] = [v["vid"]] if v.get("vid") else []
    for a in artists:
        yt_targets[f"art_fb::{a['creator']}"] = a.get("vids") or ([a["vid"]] if a.get("vid") else [])
    for s in songs:
        yt_targets[f"sng_fb::{s.get('creator') or ''}::{s['title']}"] = [s["vid"]] if s.get("vid") else []

    bio_targets: list[tuple[str, str, tuple[str, ...]]] = []
    for a in artists:
        bio_targets.append((f"art::{a['creator']}", a["creator"], ("band", "musician")))
    for c in chs_ns:
        bio_targets.append((f"ch::{c['creator']}", c["creator"], ("YouTuber", "YouTube channel")))

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        f_mus = {
            pool.submit(fetch_music_cover_and_genre, q, ah, th, compact): k
            for k, (q, ah, th) in music_queries.items()
        }
        f_yt = {
            pool.submit(fetch_youtube_thumbnail, vids, compact): k
            for k, vids in yt_targets.items()
            if not k.startswith(("art_fb::", "sng_fb::"))
        }
        f_av = {
            pool.submit(fetch_youtube_channel_avatar, cid, compact): k
            for k, cid in avatar_targets.items()
        }
        f_bio = {
            pool.submit(fetch_wikipedia_blurb, nm, h): k
            for k, nm, h in bio_targets
        }

        for fut, k in f_mus.items():
            music_cover_cache[k] = fut.result()
        for fut, k in f_yt.items():
            yt_thumb_cache[k] = fut.result()
        for fut, k in f_av.items():
            yt_avatar_cache[k] = fut.result()
        for fut, k in f_bio.items():
            bio_cache[k] = fut.result()

        # Fallback to verified YouTube thumbnails for music items where iTunes/Deezer returned nothing
        f_fb: dict[concurrent.futures.Future[str], str] = {}
        for a in artists:
            if not music_cover_cache.get(f"art::{a['creator']}", ("", ""))[0]:
                vids = yt_targets.get(f"art_fb::{a['creator']}", [])
                if vids:
                    f_fb[pool.submit(fetch_youtube_thumbnail, vids, compact)] = f"art_fb::{a['creator']}"
        for s in songs:
            sk = f"sng::{s.get('creator') or ''}::{s['title']}"
            fbk = f"sng_fb::{s.get('creator') or ''}::{s['title']}"
            if not music_cover_cache.get(sk, ("", ""))[0]:
                vids = yt_targets.get(fbk, [])
                if vids:
                    f_fb[pool.submit(fetch_youtube_thumbnail, vids, compact)] = fbk
        for fut, k in f_fb.items():
            yt_thumb_cache[k] = fut.result()

    resolved = 0
    for rep in (rep_all, rep_ns):
        for a in rep.get("youtube_music", {}).get("top_creators", []):
            img, genre = music_cover_cache.get(f"art::{a['creator']}", ("", ""))
            if not img:
                img = yt_thumb_cache.get(f"art_fb::{a['creator']}", "")
            if img:
                a["cover"] = img
                resolved += 1
            if genre and not a.get("genre"):
                a["genre"] = genre
            bio = bio_cache.get(f"art::{a['creator']}", "")
            if bio:
                a["wiki_bio"] = bio
                if not a.get("bio"):
                    a["bio"] = bio
        for s in rep.get("youtube_music", {}).get("top_items", []):
            cr = s.get("creator") or ""
            img, _ = music_cover_cache.get(f"sng::{cr}::{s['title']}", ("", ""))
            if not img:
                img = yt_thumb_cache.get(f"sng_fb::{cr}::{s['title']}", "")
            if not img:
                img, _ = music_cover_cache.get(f"art::{cr}", ("", ""))
            if not img:
                img = yt_thumb_cache.get(f"art_fb::{cr}", "")
            if img:
                s["cover"] = img
        for mc in rep.get("youtube_music", {}).get("monthly_champions", []):
            img, _ = music_cover_cache.get(f"art::{mc.get('top_creator')}", ("", ""))
            if img:
                mc["cover"] = img
        for c in rep.get("youtube", {}).get("top_creators", []):
            img = yt_thumb_cache.get(f"ch::{c['creator']}", "")
            if img:
                c["cover"] = img
                resolved += 1
            av = yt_avatar_cache.get(f"ch::{c['creator']}", "")
            if av:
                c["avatar"] = av
            bio = bio_cache.get(f"ch::{c['creator']}", "")
            if bio:
                c["wiki_bio"] = bio
                if not c.get("bio"):
                    c["bio"] = bio
        for v in rep.get("youtube", {}).get("top_items", []):
            img = yt_thumb_cache.get(f"vid::{v['title']}", "")
            if img:
                v["cover"] = img

    return resolved
