"""
Core zero-dependency analysis, OSINT auditing, sanitization, and HTML reporting engine
for Google Takeout YouTube & YouTube Music exports (.zip, folder, JSON, or default HTML).
"""
from __future__ import annotations

import csv
import io
import json
import re
import zipfile
from collections import Counter, defaultdict
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from zoneinfo import ZoneInfo

__version__ = "0.6.1"

# Channels that are overwhelmingly Shorts-first where the final clip of a swipe session
# or occasional cross-post can otherwise leak through gap-based heuristics.
KNOWN_SHORTS_FIRST_CHANNELS = {
    "sambucha",
    "zack d. films",
    "dylan page",
    "vsauce shorts",
    "piratesoftware shorts",
    "daily dose of internet shorts",
}

WATCHED_PREFIXES = (
    "Watched ", "Obejrzano: ", "Angesehen: ", "Has visto ", "Viste ",
    "Vous avez regardé ", "Hai guardato ", "Assistiu ", "Você assistiu ",
)
VIEWED_POST_PREFIXES = (
    "Viewed ", "Wyświetlono: ", "Aufgerufen: ", "Has mirado ",
    "Vous avez consulté ", "Hai visualizzato ", "Visualizou ",
)
SEARCHED_PREFIXES = (
    "Searched for ", "Szukano: ", "Gesucht nach: ", "Has buscado ",
    "Vous avez recherché ", "Hai cercato ", "Pesquisou por ",
)
PROMPTED_PREFIXES = ("Prompted ", "Zapytano: ", "Gefragt: ")

REMOVED_PHRASES = (
    "video that has been removed",
    "post that has been removed",
    "film, który został usunięty",
    "das entfernt wurde",
    "que se ha eliminado",
    "qui a été supprimée",
)

PL_CHARS = set("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ")
DE_CHARS = set("äöüßÄÖÜ")
PL_WORDS = re.compile(
    r"\b(jak|czy|dlaczego|co|nie|się|jest|na|do|za|od|po|przez|który|która|kiedy|gdzie|polska|polski|świat|historia|wywiad|sejm|matura)\b",
    re.I,
)
DE_WORDS = re.compile(
    r"\b(wie|warum|nicht|der|die|das|und|ist|mit|für|auf|ein|eine|deutschland|deutsch|aller|zeiten)\b",
    re.I,
)

STOPWORDS = {
    "the", "and", "for", "that", "this", "with", "you", "your", "from", "are", "was", "were", "have", "has", "had",
    "not", "but", "what", "when", "where", "who", "why", "how", "all", "can", "will", "just", "more", "out", "about",
    "into", "over", "after", "before", "new", "one", "two", "best", "top", "most", "very", "ever", "never", "make",
    "making", "made", "really", "actually", "video", "videos", "full", "part", "ep", "episode", "official", "audio",
    "lyrics", "live", "watch", "shorts", "short", "youtube", "vs", "ft", "feat", "explained", "complete", "ultimate",
    "everything", "need", "know", "here", "there", "their", "they", "them", "its", "it", "our", "his", "her", "she",
    "him", "been", "being", "than", "then", "only", "also", "like", "get", "got", "getting", "way", "things", "thing",
    "time", "year", "years", "day", "days", "world", "life", "people", "man", "first", "last", "big", "real", "could",
    "would", "should", "does", "did", "done", "don", "doesn", "can", "isn", "won", "much", "many", "some", "every",
    "still", "even", "now", "back", "down", "off", "own", "through", "between", "while", "because", "without", "let",
    # Polish
    "nie", "się", "jest", "jak", "czy", "dlaczego", "dla", "oraz", "lub", "ale", "tylko", "może", "bardzo", "wszystko",
    "będzie", "był", "była", "było", "są", "też", "już", "kiedy", "gdzie", "przez", "przed", "przy", "nad", "pod",
    "bez", "od", "do", "na", "po", "za", "ze", "to", "ten", "ta", "te", "tym", "tego", "tej", "co", "kto", "ktorzy",
    "który", "która", "które", "mnie", "moje", "nas", "was", "ich", "czemu", "więc", "jednak", "czyli", "jako",
    # German
    "der", "die", "das", "und", "ist", "ein", "eine", "einen", "einem", "einer", "mit", "für", "auf", "von", "zu",
    "zum", "zur", "bei", "nach", "über", "unter", "aus", "wie", "warum", "nicht", "auch", "noch", "nur", "schon",
    "oder", "aber", "wenn", "weil", "dass", "sind", "war", "wird", "werden", "kann", "haben", "hat", "was", "wer",
    "hier", "dort", "alles", "mehr", "sehr", "wir", "ihr", "sie", "ich", "du", "man", "alle", "aller", "zeiten",
    "deutsch", "deutschen", "deutschland", "doku", "folge", "teil",
}

TOPIC_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Software, AI & Tech", re.compile(
        r"\b(python|rust|javascript|typescript|react|coding|code|programming|software|developer|linux|git|api|llm|ai|gpt|claude|gemini|openai|machine learning|neural|algorithm|database|sql|docker|cloud|tech|app|saas|startup|cybersecurity|hacking|computer|cpu|gpu|fireship|veritasium)\b",
        re.I,
    )),
    ("Science & Math", re.compile(
        r"\b(math|maths|mathematics|physics|quantum|relativity|calculus|algebra|linear algebra|subspace|projection|eigenvalue|econometrics|statistics|probability|geometry|biology|chemistry|astronomy|space|universe|black hole|rocket|nasa|science|experiment|proof|theorem|matematyka|fizyka|nauka|kosmos|wissenschaft|mathe|physik)\b",
        re.I,
    )),
    ("Finance, Economics & Crypto", re.compile(
        r"\b(economy|economics|finance|investing|investment|stock|stocks|etf|market|markets|inflation|fed|gdp|tax|money|wealth|bank|banking|crypto|bitcoin|ethereum|blockchain|web3|defi|token|trading|hedge fund|startup|business|company|gospodarka|ekonomia|finanse|pieniądze|biznes|krypto|wirtschaft|geld|aktien|börse|finanzen)\b",
        re.I,
    )),
    ("History & Geopolitics", re.compile(
        r"\b(history|historical|war|ww2|ww1|empire|ancient|medieval|cold war|politics|political|geopolitics|government|election|president|country|countries|nato|eu|china|russia|usa|ukraine|europe|poland|germany|historia|polska|polski|świat|wojna|polityka|sejm|geschichte|politik|krieg|staat|welt)\b",
        re.I,
    )),
    ("Gaming", re.compile(
        r"\b(gaming|gameplay|walkthrough|playthrough|speedrun|minecraft|elden ring|dark souls|steam|rpg|fps|esports|valorant|csgo|cs2|league of legends|fortnite|pokemon|nintendo|playstation|xbox|witcher|cyberpunk|baldur|gta|indie game|boss fight|video game|zocken|gra komputerowa|gry)\b",
        re.I,
    )),
    ("Music & Audio", re.compile(
        r"\b(music|song|album|guitar|drum|drums|bass|vocal|vocals|vocalist|metal|deathcore|metalcore|rock|rap|hip hop|jazz|synth|concert|festival|reaction|breakdown|riff|mix|mixing|mastering|audio|headphones|vinyl|muzyka|piosenka|koncert|musik|gitarre|band)\b",
        re.I,
    )),
    ("Fitness, Health & Sports", re.compile(
        r"\b(gym|workout|fitness|lifting|strength|muscle|training|running|run|marathon|hypertrophy|calisthenics|nutrition|diet|protein|sleep|health|football|soccer|basketball|nba|f1|formula 1|boxing|ufc|mma|climbing|cycling|sport|trening|siłownia|zdrowie|bieganie|krafttraining|sport|gesundheit)\b",
        re.I,
    )),
    ("Podcasts, Interviews & Commentary", re.compile(
        r"\b(podcast|interview|conversation|debate|talk|talks|show|discussion|commentary|essay|react|reacts|lex fridman|joe rogan|huberman|wywiad|rozmowa|komentarz|debata|gespräch|meinung)\b",
        re.I,
    )),
    ("Film, Stories & Culture", re.compile(
        r"\b(movie|movies|film|cinema|series|tv|netflix|anime|manga|book|books|novel|story|stories|documentary|mystery|crime|true crime|art|design|architecture|philosophy|psychology|culture|meme|comedy|standup|film|książka|dokument|filozofia|psychologia|kultur|geschichte)\b",
        re.I,
    )),
    ("University & Study", re.compile(
        r"\b(lecture|course|tutorial|crash course|exam|study|studying|university|college|mit|stanford|harvard|tum|degree|notes|guide|how to learn|wykład|matura|egzamin|studia|uczelnia|vorlesung|klausur|studium|lernen|uni)\b",
        re.I,
    )),
    ("Engineering & Hardware", re.compile(
        r"\b(engineering|engineer|hardware|electronics|pcb|arduino|raspberry pi|3d print|robotics|robot|engine|car|cars|aviation|plane|infrastructure|bridge|factory|manufacturing|chip|semiconductor|infrastruktur|ingenieur|technik|auto|inżynieria|budowa)\b",
        re.I,
    )),
    ("Travel, Food & Languages", re.compile(
        r"\b(travel|trip|city|vlog|cooking|recipe|food|kitchen|coffee|restaurant|language|languages|learn german|learn polish|learn english|tokyo|japan|london|berlin|munich|warsaw|podróż|jedzenie|gotowanie|kuchnia|język|reise|essen|kochen|sprache)\b",
        re.I,
    )),
]

_KW_TOKEN_RE = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿĄĆĘŁŃÓŚŹŻąćęłńóśźż]{3,}")


def extract_title_keywords(titles: list[str], max_kw: int = 5) -> list[str]:
    """Extract the most informative recurring keywords from a creator's watched video titles."""
    counts: Counter = Counter()
    display: dict[str, str] = {}
    for title in titles:
        seen_in_title: set[str] = set()
        for raw_tok in _KW_TOKEN_RE.findall(title or ""):
            low = raw_tok.lower()
            if low in STOPWORDS or len(low) < 3 or low.isdigit():
                continue
            if low in seen_in_title:
                continue
            seen_in_title.add(low)
            counts[low] += 1
            if low not in display:
                display[low] = raw_tok if raw_tok.isupper() and len(raw_tok) <= 5 else low
    if not counts:
        return []
    # Prefer keywords appearing in >=2 videos; fall back to top 1-hit keywords if channel has few unique titles
    multi = [(k, c) for k, c in counts.most_common() if c >= 2]
    chosen = multi[:max_kw] if len(multi) >= 2 else counts.most_common(max_kw)
    return [display[k] for k, _ in chosen]


def _build_derived_bio(
    creator: str,
    plays: int,
    unique: int,
    wall_hours: float,
    primary_lang: str | None,
    keywords: list[str],
    top_videos: list[dict],
    is_music: bool,
) -> str:
    if is_music:
        song_names = [v["title"] for v in top_videos[:2] if v.get("title")]
        base = f"{plays:,} plays across {unique} tracks (about {wall_hours}h)."
        if song_names:
            base += f" Most played: {', '.join(song_names)}."
        return base

    lang_lbl = {"en": "English", "pl": "Polish", "de": "German"}.get(primary_lang or "", "")
    meta = f"About {wall_hours}h across {unique} video{'s' if unique != 1 else ''}"
    if lang_lbl:
        meta += f", mostly {lang_lbl}"
    parts = [meta + "."]
    if keywords:
        parts.append(f"Mostly about {', '.join(keywords[:4])}.")
    if top_videos and top_videos[0].get("title"):
        t0 = top_videos[0]["title"]
        if len(t0) > 66:
            t0 = t0[:63].rstrip() + "..."
        parts.append(f"Example: {t0}.")
    return " ".join(parts)


NICHE_TOPIC_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Hypertrophy & Lifting Science", re.compile(
        r"\b(hypertrophy|renaissance periodization|israetel|nippard|doucette|natty|lifting|squat|bench press|deadlift|muscle growth|sets per week|bulk|cut|protein|bicep|quad|hamstring)\b",
        re.I,
    )),
    ("NBA & Basketball", re.compile(
        r"\b(nba|luka|doncic|jokic|lebron|curry|wembanyama|celtics|lakers|nuggets|knicks|bucks|game winner|triple double|playoffs|dunk|basketball|chaz nba)\b",
        re.I,
    )),
    ("Archaeology & Pseudo-History Debunks", re.compile(
        r"\b(miniminuteman|archaeology|archeology|pseudo.?history|atlantis|pyramids|conspiracy|debunked|ancient apocalypse|graham hancock|carbon dating|excavation|neolithic)\b",
        re.I,
    )),
    ("Metal Commentary & Gear", re.compile(
        r"\b(nik nocturnal|opal in sky|deathcore|metalcore|breakdown|blegh|riff|drop tuning|guitar tone|screaming|harsh vocals|vocalist|symphonic metal|band reaction)\b",
        re.I,
    )),
    ("AI & Developer Tools", re.compile(
        r"\b(fireship|openai|anthropic|claude|gemini|chatgpt|llm|coding agent|cursor|rust|typescript|python|open source|gpu|nvidia|cuda|benchmark|compiler)\b",
        re.I,
    )),
    ("Hardware & Durability Tests", re.compile(
        r"\b(jerryrigeverything|teardown|durability test|scratch test|bend test|iphone|pixel|samsung|laptop|macbook|chip|semiconductor|tsmc|right to repair)\b",
        re.I,
    )),
    ("Investigative Business & Tech", re.compile(
        r"\b(good work|palantir|wall street|private equity|hedge fund|earnings|valuation|fraud|scam|silicon valley|monopoly|antitrust|ipo|venture capital)\b",
        re.I,
    )),
    ("Deep-Dive Pop Science", re.compile(
        r"\b(veritasium|vsauce|the rest is science|uwaga! naukowy bełkot|3blue1brown|antimatter|entropy|quantum|relativity|topology|eigenvalue|black hole|evolution)\b",
        re.I,
    )),
    ("Polish & European Politics/Media", re.compile(
        r"\b(kanał zero|stanowski|mazurek|mentzen|konfederacja|tusk|pis|sejm|wybory|polityka|polski|polska|simplicissimus|bundestag|europa|geopolityka)\b",
        re.I,
    )),
    ("Street Interviews & Internet Culture", re.compile(
        r"\b(subwaytakes|kareem rahma|lessons in meme culture|penguinz0|ludwig|internet drama|meme|nyc|hot take)\b",
        re.I,
    )),
]

ANTI_INTEREST_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Soccer / Football", re.compile(r"\b(soccer|premier league|champions league|la liga|bundesliga|messi|ronaldo|fifa|world cup|piłka nożna|fußball|ekstraklasa)\b", re.I)),
    ("Cars & Formula 1", re.compile(r"\b(formula 1|\bf1\b|verstappen|ferrari|porsche|bmw|audi|mercedes|supercar|drift|drag race|car review|samochód|auto test)\b", re.I)),
    ("Anime & Manga", re.compile(r"\b(anime|manga|crunchyroll|naruto|one piece|attack on titan|jjk|jujutsu kaisen|demon slayer|bleach|genshin|waifu|otaku)\b", re.I)),
    ("Cooking & Recipes", re.compile(r"\b(recipe|baking|cake|pasta|sourdough|cooking show|chef|meal prep|kitchen|gotowanie|przepis|kochen|rezept)\b", re.I)),
    ("True Crime", re.compile(r"\b(true crime|serial killer|murder case|cold case|missing person|unsolved mystery|interrogation|bodycam)\b", re.I)),
    ("Fashion & Beauty", re.compile(r"\b(makeup|skincare|grwm|haul|outfit|streetwear|fashion week|hair tutorial|nail art|cosmetics|sephora)\b", re.I)),
    ("Reality TV & Gossip", re.compile(r"\b(kardashian|love island|bachelor|real housewives|celebrity gossip|red carpet|tmz|big brother)\b", re.I)),
    ("K-Pop & Mainstream Pop", re.compile(r"\b(k-pop|kpop|bts|blackpink|stray kids|twice|taylor swift|sabrina carpenter|ariana grande|justin bieber)\b", re.I)),
    ("DIY & Home Renovation", re.compile(r"\b(woodworking|renovation|remodel|plumbing|drywall|tile install|home depot|ikea hack|furniture build)\b", re.I)),
    ("Gardening & Crafts", re.compile(r"\b(gardening|houseplant|orchid|crochet|knitting|embroidery|pottery|origami|watercolor)\b", re.I)),
]


def extract_niche_interests(long_vids: list[dict], speeds: dict[str, float], max_items: int = 8) -> list[dict]:
    """Surface smaller, distinctive interest pockets (not just broad umbrellas)."""
    if not long_vids:
        return []
    buckets: dict[str, dict] = {
        name: {"plays": 0, "wall_s": 0.0, "channels": Counter(), "titles": Counter()}
        for name, _ in NICHE_TOPIC_PATTERNS
    }
    for i, r in enumerate(long_vids):
        text = f"{r.get('title', '')} {r.get('channel') or ''}"
        gap = r["gap_s"] if ("gap_s" in r) else (
            (long_vids[i + 1]["dt"] - r["dt"]).total_seconds() if i + 1 < len(long_vids) else 480.0
        )
        dur = gap if 0 <= gap <= 1800 else 480.0
        for name, rx in NICHE_TOPIC_PATTERNS:
            if rx.search(text):
                b = buckets[name]
                b["plays"] += 1
                b["wall_s"] += dur
                if r.get("channel"):
                    b["channels"][r["channel"]] += 1
                t = (r.get("title") or "").strip()
                if t and not t.startswith("http"):
                    b["titles"][t] += 1

    min_plays = 4 if len(long_vids) >= 80 else 2
    out = []
    for name, b in buckets.items():
        if b["plays"] < min_plays:
            continue
        top_ch = [ch for ch, _ in b["channels"].most_common(3)]
        sample = b["titles"].most_common(1)[0][0] if b["titles"] else ""
        wall_h = round(b["wall_s"] / 3600, 1)
        out.append({
            "name": name,
            "plays": b["plays"],
            "wall_hours": wall_h,
            "top_channels": top_ch,
            "sample_title": sample,
        })
    out.sort(key=lambda x: (-x["wall_hours"], -x["plays"]))
    return out[:max_items]


def extract_not_into(long_vids: list[dict], threshold_pct: float = 0.5) -> list[dict]:
    """Identify mainstream YouTube categories that barely show up in Shorts-excluded history."""
    if not long_vids:
        return []
    total = len(long_vids)
    out = []
    for name, rx in ANTI_INTEREST_PATTERNS:
        hits = sum(1 for r in long_vids if rx.search(f"{r.get('title', '')} {r.get('channel') or ''}"))
        share = round(hits / max(1, total) * 100, 2)
        if share < threshold_pct:
            out.append({"name": name, "plays": hits, "share_pct": share})
    out.sort(key=lambda x: (x["share_pct"], x["plays"], x["name"]))
    return out


def extract_major_interests(long_vids: list[dict], speeds: dict[str, float], max_topics: int = 8) -> list[dict]:
    """Classify Shorts-excluded YouTube watch history into specific multilingual interest groups."""
    if not long_vids:
        return []
    total_plays = len(long_vids)
    buckets: dict[str, dict] = {}
    for name, _ in TOPIC_PATTERNS:
        buckets[name] = {
            "plays": 0,
            "wall_s": 0.0,
            "content_s": 0.0,
            "channels": Counter(),
            "titles": Counter(),
            "raw_titles": [],
            "title_vids": {},
            "years": set(),
        }

    for i, r in enumerate(long_vids):
        text = f"{r.get('title', '')} {r.get('channel') or ''}"
        gap = r["gap_s"] if ("gap_s" in r) else (
            (long_vids[i + 1]["dt"] - r["dt"]).total_seconds() if i + 1 < len(long_vids) else 480.0
        )
        dur = gap if 0 <= gap <= 1800 else 480.0
        mult = speeds.get(r.get("lang", "en"), 1.0)
        vid = extract_video_id(r.get("url"))
        for name, rx in TOPIC_PATTERNS:
            if rx.search(text):
                b = buckets[name]
                b["plays"] += 1
                b["wall_s"] += dur
                b["content_s"] += dur * mult
                if r.get("channel"):
                    b["channels"][r["channel"]] += 1
                t = (r.get("title") or "").strip()
                if t and not t.startswith("http"):
                    b["titles"][t] += 1
                    b["raw_titles"].append(t)
                    if vid and t not in b["title_vids"]:
                        b["title_vids"][t] = vid
                b["years"].add(r["dt"].year)

    out = []
    min_plays = 3 if total_plays >= 30 else 1
    for name, b in buckets.items():
        if b["plays"] < min_plays:
            continue
        share = round(b["plays"] / max(1, total_plays) * 100, 1)
        if share < 1.0 and total_plays >= 100:
            continue
        top_ch = [ch for ch, _ in b["channels"].most_common(3)]
        sample_titles = [
            {"title": t, "plays": c, "vid": b["title_vids"].get(t, "")}
            for t, c in b["titles"].most_common(3)
        ]
        # Extract concrete recurring keywords excluding generic words from the topic title
        name_words = {w.lower() for w in re.findall(r"[A-Za-z]+", name)}
        raw_kws = extract_title_keywords(b["raw_titles"], max_kw=10)
        subtopics = [kw for kw in raw_kws if kw.lower() not in name_words][:6]
        wall_h = round(b["wall_s"] / 3600, 1)
        c1x_h = round(b["content_s"] / 3600, 1)
        if top_ch and subtopics:
            summary = f"Mostly {', '.join(top_ch[:2])} on {', '.join(subtopics[:3])} ({wall_h}h)."
        elif top_ch:
            summary = f"Mostly {', '.join(top_ch[:2])} across {b['plays']:,} videos ({wall_h}h)."
        elif subtopics:
            summary = f"{b['plays']:,} videos covering {', '.join(subtopics[:3])} ({wall_h}h)."
        else:
            summary = f"{b['plays']:,} videos ({wall_h}h watched)."
        out.append({
            "name": name,
            "plays": b["plays"],
            "share_pct": share,
            "wall_hours": wall_h,
            "content_1x_hours": c1x_h,
            "top_channels": top_ch,
            "subtopics": subtopics,
            "sample_titles": sample_titles,
            "years": sorted(b["years"]),
            "summary": summary,
        })
    out.sort(key=lambda x: (-x["wall_hours"], -x["plays"]))
    return out[:max_topics]


def build_summary_blurb(
    yt_stats: dict,
    ytm_stats: dict,
    daily_averages: dict,
    major_interests: list[dict],
    span_start: str | None,
    span_end: str | None,
) -> str:
    """Create a plain, direct 2-sentence overview with no filler or hype."""
    parts = []
    yr_range = ""
    if span_start and span_end:
        y1, y2 = span_start[:4], span_end[:4]
        yr_range = y1 if y1 == y2 else f"{y1}-{y2}"
    comb_day = daily_averages.get("combined_hours_per_active_day", 0)
    peak_lbl = daily_averages.get("peak_hour_label") or ""
    period = f"In {yr_range}" if (yr_range and "-" not in yr_range) else f"From {yr_range or 'start to finish'}"
    if major_interests:
        top_t = [t["name"] for t in major_interests[:3]]
        topic_str = ", ".join(top_t[:-1]) + f", and {top_t[-1]}" if len(top_t) >= 3 else (
            f"{top_t[0]} and {top_t[1]}" if len(top_t) == 2 else top_t[0]
        )
        head = f"{period}, you averaged about {comb_day}h per active day"
        if peak_lbl:
            head += f", busiest around {peak_lbl}"
        head += f". Most of your watch time went to {topic_str}."
        parts.append(head)
    else:
        parts.append(
            f"{period}, you averaged about {comb_day}h per active day"
            + (f", busiest around {peak_lbl}." if peak_lbl else ".")
        )

    top_ch = yt_stats["top_creators"][0]["creator"] if yt_stats.get("top_creators") else None
    top_ar = ytm_stats["top_creators"][0]["creator"] if ytm_stats.get("top_creators") else None
    if top_ch and top_ar:
        parts.append(f"Top picks: {top_ch} on YouTube and {top_ar} on YouTube Music.")
    elif top_ch:
        parts.append(f"Most watched channel: {top_ch}.")
    elif top_ar:
        parts.append(f"Most played artist: {top_ar}.")
    return " ".join(parts)

# Sonic Palette / Energy Buckets (strictly aesthetic/energy descriptors — NEVER wellbeing diagnoses!)
ATMOSPHERIC_DOOM_ARTISTS = {
    "draconian", "insomnium", "sentenced", "leipa", "windhand", "alcest", "saor",
    "unreqvited", "the plot in you", "sleep token", "swallow the sun", "katatonia",
    "trees of eternity", "woods of ypres", "harakiri for the sky", "maphra", "molchat doma",
}
HIGH_TEMPO_ANTHEM_ARTISTS = {
    "powerwolf", "gloryhammer", "sabaton", "amaranthe", "wind rose", "alestorm",
    "brothers of metal", "electric callboy", "the butcher sisters", "the browning",
    "dragonforce", "beast in black", "battle beast", "orden ogan", "bloodbound", "hammerfall",
}

OSINT_CATEGORIES = {
    "health_body_sleep": re.compile(
        r"\b(pain|injur|tendon|sleep|insomnia|adhd|depress|anxiet|therapy|doctor|symptom|fever|boli|ból|lekarz|bezsenność|schlaf|arzt|schmerz)\b",
        re.I,
    ),
    "relationships_social": re.compile(
        r"\b(dating|girlfriend|boyfriend|tinder|hinge|crush|breakup|relationship|flirt|kiss|dziewczyn|randk|związek|beziehung)\b",
        re.I,
    ),
    "locations_travel_uni": re.compile(
        r"\b(munich|münchen|tum|warszawa|warsaw|łódź|lodz|kraków|krakow|wrocław|gdańsk|poznań|berlin|london|paris|flight|airport|dorm|wohnung|akademik)\b",
        re.I,
    ),
    "career_finance_crypto": re.compile(
        r"\b(internship|praktikum|werkstudent|resume|interview|salary|bitcoin|crypto|blockchain|dune|etf|stocks|tax|podatek|praca|staż)\b",
        re.I,
    ),
    "exams_academics": re.compile(
        r"\b(exam|klausur|matura|linear algebra|econometrics|calculus|algorithm|statistik|gpa|stypendium)\b",
        re.I,
    ),
}


def parse_dt(ts: str, tz: ZoneInfo) -> datetime:
    s = ts.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        cleaned = re.sub(r"\u202f|\xa0", " ", s)
        cleaned = re.sub(r"\s+(UTC|GMT|CET|CEST|EST|PST)$", "", cleaned)
        for fmt in ("%b %d, %Y, %I:%M:%S %p", "%d %b %Y, %H:%M:%S", "%Y-%m-%d %H:%M:%S"):
            try:
                dt = datetime.strptime(cleaned, fmt).replace(tzinfo=ZoneInfo("UTC"))
                break
            except ValueError:
                continue
        else:
            raise ValueError(f"Unsupported timestamp format: {ts!r}")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=ZoneInfo("UTC"))
    return dt.astimezone(tz)


def clean_artist(name: str | None) -> str | None:
    if not name:
        return None
    n = re.sub(r"\s+Official\s*-\s*Topic$", "", name, flags=re.I)
    n = re.sub(r"\s*-\s*Topic$", "", n, flags=re.I)
    n = re.sub(r"\s+VEVO$", "", n, flags=re.I)
    return n.strip() or None


def extract_video_id(url: str | None) -> str:
    if not url:
        return ""
    if "v=" in url:
        return url.split("v=", 1)[1].split("&", 1)[0]
    if "/shorts/" in url:
        return url.split("/shorts/", 1)[1].split("?", 1)[0].split("/", 1)[0]
    return ""


def classify_and_strip(raw_title: str, url: str = "") -> tuple[str, str]:
    t = (raw_title or "").strip()
    for p in VIEWED_POST_PREFIXES:
        if t.startswith(p):
            return "post", t[len(p):].strip()
    if "/post/" in (url or ""):
        for p in WATCHED_PREFIXES:
            if t.startswith(p):
                return "post", t[len(p):].strip()
        return "post", t
    for p in SEARCHED_PREFIXES:
        if t.startswith(p):
            return "search", t[len(p):].strip()
    for p in PROMPTED_PREFIXES:
        if t.startswith(p):
            return "prompt", t[len(p):].strip()
    for p in WATCHED_PREFIXES:
        if t.startswith(p):
            return "watch", t[len(p):].strip()
    if t.endswith(" angesehen") and len(t) > 10:
        return "watch", t[:-10].strip()
    return "watch", t


def detect_lang(title: str, channel: str | None) -> str:
    t = title or ""
    c = channel or ""
    if any(ch in PL_CHARS for ch in t) or any(ch in PL_CHARS for ch in c) or PL_WORDS.search(t):
        return "pl"
    if any(ch in DE_CHARS for ch in t) or any(ch in DE_CHARS for ch in c) or DE_WORDS.search(t):
        return "de"
    return "en"


def parse_speeds(spec: str) -> dict[str, float]:
    out = {"en": 1.0, "pl": 1.0, "de": 1.0}
    if not spec:
        return out
    for part in spec.split(","):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.strip().lower()] = float(v.strip())
    return out


class _TakeoutHTMLHistoryParser(HTMLParser):
    """Fallback parser for default Google Takeout watch-history.html / search-history.html files."""

    def __init__(self, default_header: str = "YouTube"):
        super().__init__()
        self.items: list[dict] = []
        self._default_header = default_header
        self._in_outer = False
        self._in_header = False
        self._in_content = False
        self._cur_header = default_header
        self._links: list[tuple[str, str]] = []
        self._texts: list[str] = []
        self._cur_href: str | None = None
        self._cur_link_text: list[str] = []
        self._div_depth = 0
        self._content_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]):
        ad = dict(attrs)
        cls = ad.get("class") or ""
        if tag == "div":
            if "outer-cell" in cls:
                self._in_outer = True
                self._div_depth = 1
                self._cur_header = self._default_header
                self._links = []
                self._texts = []
                return
            if self._in_outer:
                self._div_depth += 1
                if "header-cell" in cls:
                    self._in_header = True
                elif "content-cell" in cls and "mdl-typography--body-1" in cls and not self._in_content:
                    self._in_content = True
                    self._content_depth = self._div_depth
        elif tag == "a" and self._in_content:
            self._cur_href = ad.get("href") or ""
            self._cur_link_text = []
        elif tag == "br" and self._in_content:
            self._texts.append("\n")

    def handle_data(self, data: str):
        if self._in_header:
            s = data.strip()
            if s:
                self._cur_header = s
        elif self._in_content:
            if self._cur_href is not None:
                self._cur_link_text.append(data)
            self._texts.append(data)

    def handle_endtag(self, tag: str):
        if tag == "a" and self._in_content and self._cur_href is not None:
            self._links.append((self._cur_href, "".join(self._cur_link_text).strip()))
            self._cur_href = None
        elif tag == "div" and self._in_outer:
            if self._in_header:
                self._in_header = False
            if self._in_content and self._div_depth == self._content_depth:
                self._in_content = False
                self._flush_cell()
            self._div_depth -= 1
            if self._div_depth <= 0:
                self._in_outer = False

    def _flush_cell(self):
        lines = [ln.strip() for ln in "".join(self._texts).splitlines() if ln.strip()]
        if len(lines) < 2:
            return
        ts_line = lines[-1]
        first_line = lines[0]
        url = self._links[0][0] if self._links else ""
        hdr = "YouTube Music" if ("music.youtube.com" in url or "YouTube Music" in self._cur_header) else self._cur_header
        entry: dict = {"header": hdr, "title": first_line, "time": ts_line}
        if url:
            entry["titleUrl"] = url
        if len(self._links) >= 2 and "/channel/" in self._links[1][0]:
            entry["subtitles"] = [{"name": self._links[1][1], "url": self._links[1][0]}]
        self.items.append(entry)


def parse_takeout_html(raw_html: str, default_header: str = "YouTube") -> list[dict]:
    parser = _TakeoutHTMLHistoryParser(default_header=default_header)
    parser.feed(raw_html)
    return parser.items


class TakeoutSource:
    """Unified reader for a Google Takeout .zip, an extracted folder, or a standalone JSON/HTML history file."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.is_single_file = self.path.is_file() and not zipfile.is_zipfile(self.path)
        self.is_zip = self.path.is_file() and zipfile.is_zipfile(self.path)
        self._zf = zipfile.ZipFile(self.path, "r") if self.is_zip else None

    def close(self):
        if self._zf:
            self._zf.close()

    def namelist(self) -> list[str]:
        if self.is_single_file:
            return [self.path.name]
        if self.is_zip:
            return self._zf.namelist()
        return [str(p.relative_to(self.path)).replace("\\", "/") for p in self.path.rglob("*") if p.is_file()]

    def read_bytes(self, name: str) -> bytes:
        if self.is_single_file:
            return self.path.read_bytes()
        if self.is_zip:
            return self._zf.read(name)
        return (self.path / name).read_bytes()

    def read_text_matching(self, *suffixes: str) -> tuple[str | None, str | None]:
        names = self.namelist()
        for sfx in suffixes:
            sfx_low = sfx.lower()
            for name in names:
                if name.lower().endswith(sfx_low):
                    return name, self.read_bytes(name).decode("utf-8", errors="replace")
        return None, None


def load_history_records(src: TakeoutSource, kind: str) -> tuple[list[dict], str | None]:
    if src.is_single_file:
        if kind == "search" and "search" not in src.path.name.lower():
            return [], None
        raw = src.path.read_text(encoding="utf-8", errors="replace")
        if src.path.suffix.lower() == ".html":
            return parse_takeout_html(raw), src.path.name
        return json.loads(raw), src.path.name

    json_sfx = f"history/{kind}-history.json"
    html_sfx = f"history/{kind}-history.html"
    alt_watch = ("wiedergabeverlauf.json", "historia oglądania.json", "wiedergabeverlauf.html", "historia oglądania.html")
    alt_search = ("suchverlauf.json", "historia wyszukiwania.json", "suchverlauf.html", "historia wyszukiwania.html")
    candidates = (json_sfx, html_sfx) + (alt_watch if kind == "watch" else alt_search)
    matched_name, raw = src.read_text_matching(*candidates)
    if not raw or not matched_name:
        return [], None
    if matched_name.lower().endswith(".html"):
        return parse_takeout_html(raw), matched_name
    return json.loads(raw), matched_name


def flag_youtube_shorts(yt_vids: list[dict]) -> None:
    """Annotate sorted YouTube video records in-place with `is_short`, `gap_s`, and `prev_gap_s`.

    Uses:
    1. Explicit `#short` / `/shorts/` markers or rapid-swipe forward gaps (`<= 75s`).
    2. End-of-session Shorts: if the previous 2 plays were Shorts and `prev_gap_s <= 75s`,
       the current play is part of that swipe session unless its forward gap clearly shows a long-form watch (`240..1800s`).
    3. Known Shorts-first channels (`KNOWN_SHORTS_FIRST_CHANNELS`, e.g. Sambucha) where end-of-session clips leak easily.
    4. Channel-level Shorts-creator profile (`>= 8` plays and `>= 60%` rapid/short OR `>= 45%` with median gap `<= 100s`).
    """
    ch_tot: Counter = Counter()
    ch_rapid: Counter = Counter()
    ch_gaps: dict[str, list[float]] = defaultdict(list)

    for i, r in enumerate(yt_vids):
        gap = (yt_vids[i + 1]["dt"] - r["dt"]).total_seconds() if i + 1 < len(yt_vids) else 480.0
        prev_gap = (r["dt"] - yt_vids[i - 1]["dt"]).total_seconds() if i > 0 else 480.0
        r["gap_s"] = gap
        r["prev_gap_s"] = prev_gap
        title_low = r["title"].lower()
        url_low = r["url"].lower()
        raw_short = (
            ("#short" in title_low)
            or ("youtubeshort" in title_low)
            or ("#ytshort" in title_low)
            or ("/shorts/" in url_low)
            or (0 <= gap <= 75)
        )
        r["_raw_short"] = raw_short
        r["_session_short"] = False
        if i >= 2 and yt_vids[i - 1]["_raw_short"] and yt_vids[i - 2]["_raw_short"] and 0 <= prev_gap <= 75:
            if not (240 <= gap <= 1800):
                r["_session_short"] = True
        ch = r.get("channel")
        if ch:
            ch_tot[ch] += 1
            if raw_short or r["_session_short"]:
                ch_rapid[ch] += 1
            if 0 <= gap <= 3600:
                ch_gaps[ch].append(gap)

    shorts_creators: set[str] = set()
    for ch, tot in ch_tot.items():
        if ch.strip().lower() in KNOWN_SHORTS_FIRST_CHANNELS:
            shorts_creators.add(ch)
            continue
        if tot < 8:
            continue
        ratio = ch_rapid[ch] / tot
        if ratio >= 0.60:
            shorts_creators.add(ch)
        elif ratio >= 0.45 and ch_gaps[ch]:
            sg = sorted(ch_gaps[ch])
            med_gap = sg[len(sg) // 2]
            if med_gap <= 100:
                shorts_creators.add(ch)

    for r in yt_vids:
        ch = r.get("channel")
        r["is_short"] = bool(r["_raw_short"] or r["_session_short"] or (ch in shorts_creators))
        r.pop("_raw_short", None)
        r.pop("_session_short", None)


def _period_key(dt: datetime, granularity: str) -> str:
    if granularity == "month":
        return dt.strftime("%Y-%m")
    if granularity == "quarter":
        return f"{dt.year}-Q{(dt.month - 1) // 3 + 1}"
    return str(dt.year)


def analyze_takeout(
    source_path: str | Path,
    tz_name: str = "Europe/Warsaw",
    speeds_spec: str = "en=1.0,pl=1.0,de=1.0",
    exclude_shorts: bool = False,
    granularity: str = "year",
    exclude_channels: set[str] | None = None,
) -> dict:
    tz = ZoneInfo(tz_name)
    speeds = parse_speeds(speeds_spec)
    src = TakeoutSource(source_path)
    try:
        wh, wh_file = load_history_records(src, "watch")
        if not wh and not wh_file:
            raise FileNotFoundError("Could not find watch-history.json or watch-history.html in Takeout source.")
        sh, _ = load_history_records(src, "search")

        _, subs_raw = src.read_text_matching("subscriptions/subscriptions.csv", "abonnements.csv", "subskrypcje.csv")
        subs = list(csv.DictReader(io.StringIO(subs_raw))) if subs_raw else []

        _, lc_raw = src.read_text_matching("live chats/live chats.csv")
        live_chats = list(csv.DictReader(io.StringIO(lc_raw))) if lc_raw else []

        _, ch_raw = src.read_text_matching("channels/channel.csv")
        channels_meta = list(csv.DictReader(io.StringIO(ch_raw))) if ch_raw else []

        _, ch_url_raw = src.read_text_matching("channels/channel url configs.csv")
        ch_urls_meta = list(csv.DictReader(io.StringIO(ch_url_raw))) if ch_url_raw else []

        _, pl_raw = src.read_text_matching("playlists/playlists.csv")
        playlists_meta = list(csv.DictReader(io.StringIO(pl_raw))) if pl_raw else []

        _, lib_raw = src.read_text_matching("music library songs.csv")
        lib_songs = list(csv.DictReader(io.StringIO(lib_raw))) if lib_raw else []

        file_count = len(src.namelist())
    finally:
        src.close()

    yt_vids_all: list[dict] = []
    yt_posts: list[dict] = []
    ytm_tracks: list[dict] = []
    all_ts: list[datetime] = []
    ads_filtered = 0

    for x in wh:
        details = x.get("details", [])
        if any("Google Ads" in (d.get("name") or "") for d in details if isinstance(d, dict)):
            ads_filtered += 1
            continue
        try:
            dt = parse_dt(x["time"], tz)
        except (KeyError, ValueError):
            continue
        all_ts.append(dt)
        hdr = x.get("header", "")
        url = x.get("titleUrl", "")
        is_ytm = hdr == "YouTube Music" or "music.youtube.com" in url
        kind, ct = classify_and_strip(x.get("title", ""), url)
        subs_list = x.get("subtitles", [])
        ch_name = subs_list[0].get("name") if subs_list else None
        ch_url = subs_list[0].get("url") if subs_list else None
        ch_id = ch_url.split("/channel/")[-1] if ch_url and "/channel/" in ch_url else None
        removed = (not subs_list) and (
            any(ph in ct.lower() for ph in REMOVED_PHRASES) or ct.startswith("https://") or not url
        )

        if is_ytm:
            ytm_tracks.append({
                "dt": dt, "title": ct, "artist": clean_artist(ch_name),
                "url": url, "removed": removed, "ch_id": ch_id,
            })
        else:
            if kind == "post":
                yt_posts.append({"dt": dt, "title": ct, "channel": ch_name, "url": url})
            else:
                yt_vids_all.append({
                    "dt": dt, "title": ct, "channel": ch_name,
                    "url": url, "removed": removed, "ch_id": ch_id,
                    "lang": detect_lang(ct, ch_name),
                })

    yt_searches: list[tuple[datetime, str]] = []
    ytm_searches: list[tuple[datetime, str]] = []
    ask_music: list[dict] = []
    for x in sh:
        try:
            dt = parse_dt(x["time"], tz)
        except (KeyError, ValueError):
            continue
        all_ts.append(dt)
        hdr = x.get("header", "")
        _, q = classify_and_strip(x.get("title", ""), x.get("titleUrl", ""))
        if hdr == "Ask Music":
            blobs = [h.get("html", "") for h in x.get("safeHtmlItem", []) if isinstance(h, dict)]
            ask_music.append({"time": dt.isoformat(), "prompt": q, "responses": blobs})
        elif hdr == "YouTube Music" or "music.youtube.com" in x.get("titleUrl", ""):
            if q and not q.startswith("https://"):
                ytm_searches.append((dt, q))
        else:
            if q and not q.startswith("https://"):
                yt_searches.append((dt, q))

    yt_vids_all.sort(key=lambda r: r["dt"])
    ytm_tracks.sort(key=lambda r: r["dt"])
    all_ts.sort()

    # Classify Shorts BEFORE optionally excluding them so true inter-video gaps are preserved!
    flag_youtube_shorts(yt_vids_all)
    excl_low = {c.strip().lower() for c in (exclude_channels or set()) if c and c.strip()}
    if excl_low:
        yt_vids_filtered = [r for r in yt_vids_all if (r.get("channel") or "").strip().lower() not in excl_low]
    else:
        yt_vids_filtered = yt_vids_all
    shorts_only = [r for r in yt_vids_filtered if r["is_short"]]
    long_only = [r for r in yt_vids_filtered if not r["is_short"]]

    all_ch_cts = Counter(r["channel"] for r in yt_vids_filtered if r.get("channel"))
    long_ch_cts = Counter(r["channel"] for r in long_only if r.get("channel"))
    wiped_shorts_channels = [
        {
            "channel": ch,
            "total_plays": tot,
            "long_form_plays": long_ch_cts[ch],
            "shorts_pct": round((1 - long_ch_cts[ch] / tot) * 100, 1),
        }
        for ch, tot in all_ch_cts.most_common(50)
        if tot >= 8 and (long_ch_cts[ch] / tot) <= 0.25
    ][:15]

    shorts_impact = {
        "total_videos_all": len(yt_vids_filtered),
        "shorts_count": len(shorts_only),
        "shorts_pct": round(len(shorts_only) / max(1, len(yt_vids_filtered)) * 100, 1),
        "long_form_count": len(long_only),
        "long_form_pct": round(len(long_only) / max(1, len(yt_vids_filtered)) * 100, 1),
        "top_long_form_channels": [
            {"channel": ch, "long_plays": c, "all_plays": all_ch_cts[ch]}
            for ch, c in long_ch_cts.most_common(20)
        ],
        "shorts_heavy_channels_filtered": wiped_shorts_channels,
        "manually_excluded_channels": sorted(excl_low),
    }

    active_yt_vids = long_only if exclude_shorts else yt_vids_filtered

    def build_stream_stats(recs: list[dict], key: str, max_gap_s: int, tail_s: int, is_music: bool = False) -> dict:
        if not recs:
            return {
                "total_plays": 0, "removed_count": 0, "wall_hours": 0.0,
                "content_1x_hours": 0.0, "hours_saved": 0.0, "active_days": 0,
                "span_days": 0, "avg_wall_hours_per_active_day": 0.0,
                "avg_content_1x_hours_per_active_day": 0.0, "avg_wall_hours_per_calendar_day": 0.0,
                "longest_streak_days": 0, "longest_streak_range": [None, None],
                "by_year": {}, "by_period": {}, "monthly_champions": [], "monthly_plays": {}, "hourly_plays": {},
                "peak_days": [],
                "top_creators": [], "top_items": [], "micro_eras": [],
                "top_replay_ratios": [], "lowest_replay_ratios": [],
                "offline_sync_bursts": {"burst_count": 0, "songs_in_bursts": 0, "top_bursts": []},
            }

        yr_wall = Counter()
        yr_content = Counter()
        yr_plays = Counter()
        yr_days = defaultdict(set)
        yr_uniq = defaultdict(set)
        yr_creators = defaultdict(set)
        yr_short = Counter()
        yr_long = Counter()
        yr_night = Counter()
        yr_lang = defaultdict(Counter)

        per_plays = Counter()
        per_wall = Counter()
        per_content = Counter()
        per_creators = defaultdict(Counter)
        ym_creators = defaultdict(Counter)

        creator_plays = Counter()
        creator_yr = defaultdict(Counter)
        creator_uniq = defaultdict(set)
        creator_wall = Counter()
        creator_content = Counter()
        creator_dates = defaultdict(list)
        creator_lang: dict[str, Counter] = defaultdict(Counter)
        creator_ch_id: dict[str, str] = {}
        creator_vids: dict[str, Counter] = defaultdict(Counter)
        creator_vid_dur: dict[str, Counter] = defaultdict(Counter)
        creator_long_vids: dict[str, Counter] = defaultdict(Counter)
        creator_long_vid_dur: dict[str, Counter] = defaultdict(Counter)
        creator_item_plays: dict[str, Counter] = defaultdict(Counter)
        creator_item_meta: dict[str, dict[str, tuple[str, str]]] = defaultdict(dict)
        creator_titles: dict[str, list[str]] = defaultdict(list)
        item_plays = Counter()
        item_yr = defaultdict(Counter)
        item_disp = {}
        item_vids: dict = defaultdict(Counter)
        hr_cts = Counter()
        wd_cts = Counter()
        ym_cts = Counter()
        day_cts = Counter()
        bursts = []
        cur_burst = [recs[0]]

        for i, r in enumerate(recs):
            dt = r["dt"]
            y = dt.year
            ym = dt.strftime("%Y-%m")
            pk = _period_key(dt, granularity)
            # Use precomputed original gap if available (so excluding Shorts doesn't create artificial 25-min bridges!)
            gap = r["gap_s"] if ("gap_s" in r) else (
                (recs[i + 1]["dt"] - dt).total_seconds() if i + 1 < len(recs) else tail_s
            )
            dur = gap if 0 <= gap <= max_gap_s else tail_s
            lang = "en" if is_music else r.get("lang", "en")
            mult = 1.0 if is_music else speeds.get(lang, 1.0)

            if i > 0:
                prev_gap = (dt - recs[i - 1]["dt"]).total_seconds()
                if prev_gap <= 2.0:
                    cur_burst.append(r)
                else:
                    if len(cur_burst) >= 4:
                        bursts.append((
                            cur_burst[0]["dt"].isoformat(),
                            len(cur_burst),
                            round((cur_burst[-1]["dt"] - cur_burst[0]["dt"]).total_seconds(), 2),
                        ))
                    cur_burst = [r]

            yr_wall[y] += dur
            yr_content[y] += dur * mult
            per_plays[pk] += 1
            per_wall[pk] += dur
            per_content[pk] += dur * mult
            if not is_music:
                yr_lang[y][lang] += 1
            yr_plays[y] += 1
            yr_days[y].add(dt.date())
            day_cts[dt.date()] += 1
            hr_cts[dt.hour] += 1
            wd_cts[dt.weekday()] += 1
            ym_cts[ym] += 1
            if dt.hour in (23, 0, 1, 2, 3, 4):
                yr_night[y] += 1
            if not is_music:
                if r.get("is_short"):
                    yr_short[y] += 1
                elif gap >= 300:
                    yr_long[y] += 1

            cr = r.get(key)
            vid = extract_video_id(r.get("url"))
            if cr:
                creator_plays[cr] += 1
                creator_yr[cr][y] += 1
                per_creators[pk][cr] += 1
                ym_creators[ym][cr] += 1
                creator_wall[cr] += dur
                creator_content[cr] += dur * mult
                creator_dates[cr].append(dt)
                yr_creators[y].add(cr)
                if not is_music:
                    creator_lang[cr][lang] += 1
                if r.get("ch_id") and cr not in creator_ch_id:
                    creator_ch_id[cr] = r["ch_id"]
                if r.get("title") and not r.get("removed") and not r["title"].startswith("http"):
                    creator_titles[cr].append(r["title"])
                    tik = r["title"].lower().strip()
                    creator_item_plays[cr][tik] += 1
                    if tik not in creator_item_meta[cr] or (not creator_item_meta[cr][tik][1] and vid):
                        creator_item_meta[cr][tik] = (r["title"], vid)
                if vid and not r.get("removed") and (is_music or not r.get("is_short")):
                    creator_vids[cr][vid] += 1
                    creator_vid_dur[cr][vid] += dur
                    # Require active 4-30 min gap so end-of-session Shorts never become channel thumbnails
                    if not is_music and (240 <= gap <= 1800):
                        creator_long_vids[cr][vid] += 1
                        creator_long_vid_dur[cr][vid] += dur
                if r["url"]:
                    creator_uniq[cr].add(r["title"].lower().strip() if is_music else r["url"])

            if r["url"] and not r["removed"]:
                yr_uniq[y].add(r["url"])
                ik = (r["title"].lower().strip(), (cr or "").lower()) if is_music else r["url"]
                item_plays[ik] += 1
                item_yr[ik][y] += 1
                item_disp[ik] = (r["title"], cr or "Unknown")
                if vid:
                    item_vids[ik][vid] += 1

        if len(cur_burst) >= 4:
            bursts.append((
                cur_burst[0]["dt"].isoformat(),
                len(cur_burst),
                round((cur_burst[-1]["dt"] - cur_burst[0]["dt"]).total_seconds(), 2),
            ))

        dates = sorted(day_cts.keys())
        span_days = max(1, (dates[-1] - dates[0]).days + 1)
        best_s, cur_s, s_start = 1, 1, dates[0]
        best_rng = [dates[0].isoformat(), dates[0].isoformat()]
        for i in range(1, len(dates)):
            if (dates[i] - dates[i - 1]).days == 1:
                cur_s += 1
                if cur_s > best_s:
                    best_s = cur_s
                    best_rng = [s_start.isoformat(), dates[i].isoformat()]
            else:
                cur_s = 1
                s_start = dates[i]

        min_burst = 35 if is_music else 15
        micro_eras = []
        for cr, dts in creator_dates.items():
            n = len(dts)
            if n < min_burst:
                continue
            best_w, j, span = 0, 0, ("", "")
            for i in range(n):
                while j < n and (dts[j] - dts[i]).days <= 45:
                    j += 1
                if j - i > best_w:
                    best_w = j - i
                    span = (dts[i].date().isoformat(), dts[j - 1].date().isoformat())
            if best_w / n >= 0.78 and (dts[-1].date() - dts[0].date()).days <= 160:
                micro_eras.append({
                    "creator": cr, "start": span[0], "end": span[1],
                    "burst_plays": best_w, "total_plays": n, "concentration": round(best_w / n * 100, 1),
                })
        micro_eras.sort(key=lambda e: e["start"])

        min_r = 60 if is_music else 15
        replay_ratios = [
            {
                "creator": cr, "plays": p, "unique": len(creator_uniq[cr]),
                "ratio": round(p / max(1, len(creator_uniq[cr])), 2),
                "avg_wall_min": round((creator_wall[cr] / 60.0) / p, 1),
            }
            for cr, p in creator_plays.items() if p >= min_r and len(creator_uniq[cr]) >= 4
        ]
        replay_ratios.sort(key=lambda x: -x["ratio"])

        years = sorted(yr_plays.keys())
        by_year = {}
        for y in years:
            n = yr_plays[y]
            ad = len(yr_days[y])
            wh = round(yr_wall[y] / 3600, 1)
            ch_1x = round(yr_content[y] / 3600, 1)
            top_cr = Counter({cr: creator_yr[cr][y] for cr in creator_yr if creator_yr[cr][y]}).most_common(10)
            by_year[str(y)] = {
                "plays": n,
                "wall_hours": wh,
                "content_1x_hours": ch_1x,
                "hours_saved": round((yr_content[y] - yr_wall[y]) / 3600, 1),
                "wall_hours_per_active_day": round((yr_wall[y] / 3600) / max(1, ad), 2),
                "content_1x_hours_per_active_day": round((yr_content[y] / 3600) / max(1, ad), 2),
                "active_days": ad,
                "plays_per_active_day": round(n / max(1, ad), 1),
                "unique_items": len(yr_uniq[y]),
                "unique_creators": len(yr_creators[y]),
                "late_night_pct": round(yr_night[y] / n * 100, 1),
                "short_form_pct": round(yr_short[y] / n * 100, 1) if not is_music else None,
                "long_form_pct": round(yr_long[y] / n * 100, 1) if not is_music else None,
                "lang_shares": {k: round(v / n * 100, 1) for k, v in yr_lang[y].items()} if not is_music else None,
                "top_creators": top_cr,
            }

        by_period = {}
        for pk in sorted(per_plays.keys()):
            by_period[pk] = {
                "plays": per_plays[pk],
                "wall_hours": round(per_wall[pk] / 3600, 1),
                "content_1x_hours": round(per_content[pk] / 3600, 1),
                "top_creators": per_creators[pk].most_common(5),
            }

        def _best_vids_for(cr_name: str, limit: int = 6) -> list[str]:
            lvc = creator_long_vids.get(cr_name)
            if lvc:
                lvd = creator_long_vid_dur.get(cr_name, {})
                ranked_long = sorted(lvc.keys(), key=lambda v: (lvd.get(v, 0.0), lvc[v]), reverse=True)
                if len(ranked_long) >= limit or is_music:
                    return ranked_long[:limit]
                rest_pool = creator_vids.get(cr_name, {})
                rest_d = creator_vid_dur.get(cr_name, {})
                extras = [
                    v for v in sorted(rest_pool.keys(), key=lambda v: (rest_d.get(v, 0.0), rest_pool[v]), reverse=True)
                    if v not in lvc
                ]
                return (ranked_long + extras)[:limit]
            vc = creator_vids.get(cr_name)
            if not vc:
                return []
            vd = creator_vid_dur.get(cr_name, {})
            ranked = sorted(vc.keys(), key=lambda v: (vc[v], vd.get(v, 0.0)), reverse=True)
            return ranked[:limit]

        monthly_champions = []
        for ym in sorted(ym_cts.keys()):
            top1 = ym_creators[ym].most_common(1)
            win_name = top1[0][0] if top1 else "—"
            best_v = _best_vids_for(win_name, 4) if top1 else []
            win_vid = best_v[0] if best_v else ""
            monthly_champions.append({
                "month": ym,
                "plays": ym_cts[ym],
                "top_creator": win_name,
                "top_creator_plays": top1[0][1] if top1 else 0,
                "vid": win_vid,
                "vids": best_v,
            })

        top_creators_out = []
        for cr, c in creator_plays.most_common(50):
            uniq_n = len(creator_uniq[cr])
            cr_wall_h = round(creator_wall[cr] / 3600, 1)
            cr_c1x_h = round(creator_content[cr] / 3600, 1)
            prim_lang = creator_lang[cr].most_common(1)[0][0] if (not is_music and creator_lang[cr]) else None
            top_vids_list = [
                {
                    "title": creator_item_meta[cr][tik][0],
                    "plays": cnt,
                    "vid": creator_item_meta[cr][tik][1],
                }
                for tik, cnt in creator_item_plays[cr].most_common(5)
            ]
            kws = [] if is_music else extract_title_keywords(creator_titles[cr], max_kw=5)
            derived = _build_derived_bio(cr, c, uniq_n, cr_wall_h, prim_lang, kws, top_vids_list, is_music)
            best_v = _best_vids_for(cr, 6)
            entry = {
                "creator": cr,
                "ch_id": creator_ch_id.get(cr, ""),
                "plays": c,
                "unique": uniq_n,
                "wall_hours": cr_wall_h,
                "content_1x_hours": cr_c1x_h,
                "primary_lang": prim_lang,
                "top_keywords": kws,
                "top_videos": top_vids_list,
                "derived_bio": derived,
                "vid": best_v[0] if best_v else "",
                "vids": best_v,
                "by_year": {str(y): creator_yr[cr][y] for y in years if creator_yr[cr][y]},
            }
            top_creators_out.append(entry)

        tot_wall_h = sum(yr_wall.values()) / 3600
        tot_content_h = sum(yr_content.values()) / 3600
        active_d = len(dates)
        wd_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        return {
            "total_plays": len(recs),
            "removed_count": sum(1 for r in recs if r["removed"]),
            "wall_hours": round(tot_wall_h, 1),
            "content_1x_hours": round(tot_content_h, 1),
            "hours_saved": round(tot_content_h - tot_wall_h, 1),
            "active_days": active_d,
            "span_days": span_days,
            "avg_wall_hours_per_active_day": round(tot_wall_h / max(1, active_d), 2),
            "avg_content_1x_hours_per_active_day": round(tot_content_h / max(1, active_d), 2),
            "avg_wall_hours_per_calendar_day": round(tot_wall_h / max(1, span_days), 2),
            "longest_streak_days": best_s,
            "longest_streak_range": best_rng,
            "first_play": {"time": recs[0]["dt"].isoformat(), "title": recs[0]["title"], "creator": recs[0].get(key)},
            "last_play": {"time": recs[-1]["dt"].isoformat(), "title": recs[-1]["title"], "creator": recs[-1].get(key)},
            "by_year": by_year,
            "by_period": by_period,
            "monthly_champions": monthly_champions,
            "monthly_plays": dict(sorted(ym_cts.items())),
            "hourly_plays": {str(h): hr_cts[h] for h in range(24)},
            "weekday_plays": {wd_names[i]: wd_cts[i] for i in range(7)},
            "peak_days": [
                {"date": d.isoformat(), "weekday": d.strftime("%a"), "plays": c}
                for d, c in day_cts.most_common(6)
            ],
            "top_creators": top_creators_out,
            "top_items": [
                {
                    "title": item_disp[ik][0], "creator": item_disp[ik][1], "plays": c,
                    "vid": item_vids[ik].most_common(1)[0][0] if item_vids[ik] else "",
                    "by_year": {str(y): item_yr[ik][y] for y in years if item_yr[ik][y]},
                }
                for ik, c in item_plays.most_common(50)
            ],
            "micro_eras": micro_eras[:20],
            "top_replay_ratios": replay_ratios[:12],
            "lowest_replay_ratios": list(reversed(replay_ratios[-10:])) if is_music else [],
            "offline_sync_bursts": {
                "burst_count": len(bursts),
                "songs_in_bursts": sum(b[1] for b in bursts),
                "top_bursts": sorted(bursts, key=lambda b: -b[1])[:8],
            },
        }

    yt_stats = build_stream_stats(active_yt_vids, "channel", max_gap_s=1800, tail_s=480, is_music=False)
    ytm_stats = build_stream_stats(ytm_tracks, "artist", max_gap_s=720, tail_s=210, is_music=True)

    # Combined hours/day & peak hour across active days
    comb_dates = {r["dt"].date() for r in active_yt_vids} | {r["dt"].date() for r in ytm_tracks}
    comb_active_days = len(comb_dates)
    comb_span_days = max(1, (max(comb_dates) - min(comb_dates)).days + 1) if comb_dates else 1
    comb_wall_h = yt_stats["wall_hours"] + ytm_stats["wall_hours"]
    comb_c1x_h = yt_stats["content_1x_hours"] + ytm_stats["wall_hours"]
    comb_hr = {
        h: yt_stats["hourly_plays"].get(str(h), 0) + ytm_stats["hourly_plays"].get(str(h), 0)
        for h in range(24)
    }
    peak_hr = max(range(24), key=lambda h: comb_hr[h]) if any(comb_hr.values()) else 0
    daily_averages = {
        "combined_active_days": comb_active_days,
        "combined_span_days": comb_span_days,
        "combined_hours_per_active_day": round(comb_wall_h / max(1, comb_active_days), 2),
        "combined_content_1x_hours_per_active_day": round(comb_c1x_h / max(1, comb_active_days), 2),
        "combined_hours_per_calendar_day": round(comb_wall_h / max(1, comb_span_days), 2),
        "youtube_wall_hours_per_active_day": yt_stats["avg_wall_hours_per_active_day"],
        "youtube_content_1x_hours_per_active_day": yt_stats["avg_content_1x_hours_per_active_day"],
        "youtube_music_hours_per_active_day": ytm_stats["avg_wall_hours_per_active_day"],
        "peak_hour": peak_hr,
        "peak_hour_label": f"{peak_hr:02d}:00",
    }

    major_interests = extract_major_interests(long_only, speeds, max_topics=8)
    niche_interests = extract_niche_interests(long_only, speeds, max_items=10)
    not_into = extract_not_into(long_only)
    span_start_iso = all_ts[0].isoformat() if all_ts else None
    span_end_iso = all_ts[-1].isoformat() if all_ts else None
    summary_blurb = build_summary_blurb(yt_stats, ytm_stats, daily_averages, major_interests, span_start_iso, span_end_iso)

    # Compact per-year snapshots so the UI year selector updates topics, hours/day, rankings & trivia.
    # Covers/avatars are NOT duplicated here; the UI inherits them by name from the top-level arrays.
    all_years = sorted({r["dt"].year for r in active_yt_vids} | {r["dt"].year for r in ytm_tracks})
    by_year_detail: dict[str, dict] = {}
    for yr in all_years:
        yt_yr_recs = [r for r in active_yt_vids if r["dt"].year == yr]
        yt_yr_long = [r for r in long_only if r["dt"].year == yr]
        ytm_yr_recs = [r for r in ytm_tracks if r["dt"].year == yr]
        y_yt = build_stream_stats(yt_yr_recs, "channel", max_gap_s=1800, tail_s=480, is_music=False)
        y_ytm = build_stream_stats(ytm_yr_recs, "artist", max_gap_s=720, tail_s=210, is_music=True)
        y_dates = {r["dt"].date() for r in yt_yr_recs} | {r["dt"].date() for r in ytm_yr_recs}
        y_ad = len(y_dates)
        y_span = max(1, (max(y_dates) - min(y_dates)).days + 1) if y_dates else 1
        y_comb_wall = y_yt["wall_hours"] + y_ytm["wall_hours"]
        y_comb_1x = y_yt["content_1x_hours"] + y_ytm["wall_hours"]
        y_hr = {
            h: y_yt["hourly_plays"].get(str(h), 0) + y_ytm["hourly_plays"].get(str(h), 0)
            for h in range(24)
        }
        y_peak = max(range(24), key=lambda h: y_hr[h]) if any(y_hr.values()) else 0
        y_da = {
            "combined_active_days": y_ad,
            "combined_span_days": y_span,
            "combined_hours_per_active_day": round(y_comb_wall / max(1, y_ad), 2),
            "combined_content_1x_hours_per_active_day": round(y_comb_1x / max(1, y_ad), 2),
            "combined_hours_per_calendar_day": round(y_comb_wall / max(1, y_span), 2),
            "youtube_wall_hours_per_active_day": y_yt["avg_wall_hours_per_active_day"],
            "youtube_content_1x_hours_per_active_day": y_yt["avg_content_1x_hours_per_active_day"],
            "youtube_music_hours_per_active_day": y_ytm["avg_wall_hours_per_active_day"],
            "peak_hour": y_peak,
            "peak_hour_label": f"{y_peak:02d}:00",
        }
        y_topics = extract_major_interests(yt_yr_long, speeds, max_topics=8)
        y_niches = extract_niche_interests(yt_yr_long, speeds, max_items=8)
        y_not_into = extract_not_into(yt_yr_long)
        y_blurb = build_summary_blurb(y_yt, y_ytm, y_da, y_topics, f"{yr}-01-01", f"{yr}-12-31")
        def _slim_cr(lst: list[dict]) -> list[dict]:
            return [
                {
                    "creator": c["creator"], "ch_id": c.get("ch_id", ""),
                    "plays": c["plays"], "unique": c["unique"],
                    "wall_hours": c["wall_hours"], "content_1x_hours": c["content_1x_hours"],
                    "primary_lang": c.get("primary_lang"), "top_keywords": c.get("top_keywords", []),
                    "top_videos": c.get("top_videos", [])[:3],
                    "derived_bio": c.get("derived_bio", ""),
                    "vid": c.get("vid", ""), "vids": c.get("vids", [])[:4],
                    "by_year": c.get("by_year", {}),
                }
                for c in lst[:30]
            ]
        by_year_detail[str(yr)] = {
            "summary_blurb": y_blurb,
            "daily_averages": y_da,
            "major_interests": y_topics,
            "niche_interests": y_niches,
            "not_into": y_not_into,
            "youtube": {
                "total_plays": y_yt["total_plays"],
                "wall_hours": y_yt["wall_hours"],
                "content_1x_hours": y_yt["content_1x_hours"],
                "hours_saved": y_yt["hours_saved"],
                "active_days": y_yt["active_days"],
                "avg_wall_hours_per_active_day": y_yt["avg_wall_hours_per_active_day"],
                "avg_content_1x_hours_per_active_day": y_yt["avg_content_1x_hours_per_active_day"],
                "longest_streak_days": y_yt["longest_streak_days"],
                "hourly_plays": y_yt["hourly_plays"],
                "monthly_champions": y_yt["monthly_champions"],
                "peak_days": y_yt.get("peak_days", [])[:3],
                "top_creators": _slim_cr(y_yt["top_creators"]),
                "top_items": y_yt["top_items"][:30],
                "micro_eras": y_yt["micro_eras"][:10],
            },
            "youtube_music": {
                "total_plays": y_ytm["total_plays"],
                "wall_hours": y_ytm["wall_hours"],
                "active_days": y_ytm["active_days"],
                "avg_wall_hours_per_active_day": y_ytm["avg_wall_hours_per_active_day"],
                "longest_streak_days": y_ytm["longest_streak_days"],
                "hourly_plays": y_ytm["hourly_plays"],
                "monthly_champions": y_ytm["monthly_champions"],
                "peak_days": y_ytm.get("peak_days", [])[:3],
                "top_creators": _slim_cr(y_ytm["top_creators"]),
                "top_items": y_ytm["top_items"][:30],
                "micro_eras": y_ytm["micro_eras"][:10],
            },
        }

    search_by_yr = Counter(dt.year for dt, _ in yt_searches) + Counter(dt.year for dt, _ in ytm_searches)
    watch_by_yr = Counter(r["dt"].year for r in yt_vids_all) + Counter(r["dt"].year for r in ytm_tracks)
    paused_years = [
        y for y in sorted(search_by_yr)
        if search_by_yr[y] >= 200 and watch_by_yr[y] < search_by_yr[y] * 0.5
    ]

    # Monthly Sonic Energy & Subgenre Palette + Schedule Telemetry (note: music energy != wellbeing!)
    sonic_palette_monthly = []
    ym_groups = defaultdict(list)
    for i, r in enumerate(ytm_tracks):
        gap = (ytm_tracks[i + 1]["dt"] - r["dt"]).total_seconds() if i + 1 < len(ytm_tracks) else 200
        ym_groups[r["dt"].strftime("%Y-%m")].append((r, gap))
    for ym in sorted(ym_groups):
        grp = ym_groups[ym]
        n = len(grp)
        atmos = sum(1 for r, _ in grp if (r["artist"] or "").lower() in ATMOSPHERIC_DOOM_ARTISTS)
        anthem = sum(1 for r, _ in grp if (r["artist"] or "").lower() in HIGH_TEMPO_ANTHEM_ARTISTS)
        skips = sum(1 for _, g in grp if 3.0 <= g <= 25.0)
        late_owl = sum(1 for r, _ in grp if r["dt"].hour in (2, 3, 4) or (r["dt"].hour == 1 and r["dt"].minute >= 30))
        sonic_palette_monthly.append({
            "month": ym, "plays": n,
            "atmospheric_doom_pct": round(atmos / n * 100, 1),
            "high_tempo_anthem_pct": round(anthem / n * 100, 1),
            "rapid_skip_pct": round(skips / n * 100, 1),
            "late_2am_5am_pct": round(late_owl / n * 100, 1),
        })

    circadian = {}
    sleep_by_y = defaultdict(list)
    bed_by_y = defaultdict(list)
    wake_by_y = defaultdict(list)
    for i in range(len(all_ts) - 1):
        t1, t2 = all_ts[i], all_ts[i + 1]
        gh = (t2 - t1).total_seconds() / 3600.0
        if 4.5 <= gh <= 14.0 and 5 <= t2.hour <= 13 and (t1.hour >= 20 or t1.hour <= 4):
            y = t2.year
            sleep_by_y[y].append(gh)
            bh = t1.hour + t1.minute / 60.0
            if bh < 12:
                bh += 24.0
            bed_by_y[y].append(bh)
            wake_by_y[y].append(t2.hour + t2.minute / 60.0)
    for y in sorted(sleep_by_y):
        sg = sorted(sleep_by_y[y])
        bt = sorted(bed_by_y[y])
        wt = sorted(wake_by_y[y])
        if len(sg) >= 10:
            mb = bt[len(bt) // 2] % 24
            mw = wt[len(wt) // 2]
            circadian[str(y)] = {
                "nights_measured": len(sg),
                "median_quiet_hours": round(sg[len(sg) // 2], 2),
                "median_last_play": f"{int(mb):02d}:{int((mb % 1) * 60):02d}",
                "median_first_play": f"{int(mw):02d}:{int((mw % 1) * 60):02d}",
                "past_1am_pct": round(sum(1 for b in bt if b >= 25.0) / len(bt) * 100, 1),
            }

    sub_ids = {r.get("Channel ID") or r.get("Kanal-ID") or "": r.get("Channel title") or r.get("Kanaltitel") or "" for r in subs}
    sub_ids.pop("", None)
    ch_id_counts = Counter(r["ch_id"] for r in active_yt_vids if r.get("ch_id"))
    ch_id_names = {r["ch_id"]: r["channel"] for r in active_yt_vids if r.get("ch_id") and r.get("channel")}
    unsub_top = [
        {"channel": ch_id_names[cid], "plays": c}
        for cid, c in ch_id_counts.most_common(40) if cid not in sub_ids
    ][:12]
    sub_ghosted = [name for cid, name in sub_ids.items() if ch_id_counts[cid] == 0]

    private_pls = [
        p.get("Playlist title (original)") or "Untitled"
        for p in playlists_meta if p.get("Playlist visibility") == "Private"
    ]
    ch_identities = [
        {
            "id": c.get("Channel ID"),
            "title": c.get("Channel title (Original)"),
            "vanity_handles": [u.get("channel vanity URL 1 name") for u in ch_urls_meta if u.get("channel vanity URL 1 name")],
        }
        for c in channels_meta if any(c.values())
    ]
    osint_hits = {
        cat: len([1 for _, q in yt_searches if rx.search(q)])
        for cat, rx in OSINT_CATEGORIES.items()
    }

    return {
        "meta": {
            "generator_version": __version__,
            "watch_format": "html" if (wh_file and wh_file.lower().endswith(".html")) else "json",
            "timezone": tz_name,
            "speeds": speeds,
            "exclude_shorts": exclude_shorts,
            "granularity": granularity,
            "file_count": file_count,
            "total_watch_events": len(wh),
            "ads_filtered": ads_filtered,
            "total_search_events": len(sh),
            "library_songs_saved": len(lib_songs),
            "paused_history_years_detected": paused_years,
            "span_start": span_start_iso,
            "span_end": span_end_iso,
        },
        "summary_blurb": summary_blurb,
        "daily_averages": daily_averages,
        "major_interests": major_interests,
        "niche_interests": niche_interests,
        "not_into": not_into,
        "by_year_detail": by_year_detail,
        "youtube": yt_stats,
        "shorts_impact": shorts_impact,
        "community_posts": {
            "total": len(yt_posts),
            "top_channels": Counter(r["channel"] for r in yt_posts if r["channel"]).most_common(10),
        },
        "youtube_music": ytm_stats,
        "searches": {
            "youtube_total": len(yt_searches),
            "youtube_top": Counter(q.lower() for _, q in yt_searches).most_common(15),
            "ytm_total": len(ytm_searches),
            "ytm_top": Counter(q.lower() for _, q in ytm_searches).most_common(15),
            "ask_music_prompts": len(ask_music),
        },
        "subscriptions_paradox": {
            "subscribed_count": len(sub_ids),
            "top_unsubscribed_binges": unsub_top,
            "subscribed_zero_watches": sub_ghosted,
        },
        "sonic_palette_monthly": sonic_palette_monthly,
        "circadian": circadian,
        "privacy_audit": {
            "risk_level": "HIGH_PRIVACY_LOW_SECURITY" if (sh or live_chats or ch_identities) else "MODERATE_PRIVACY",
            "channel_identities": ch_identities,
            "private_playlists": private_pls,
            "live_chat_messages": len(live_chats),
            "search_queries_exposed": len(sh),
            "late_night_3am_5am_searches": len([1 for dt, _ in yt_searches if dt.hour in (2, 3, 4)]),
            "sensitive_search_category_counts": osint_hits,
        },
    }


def sanitize_takeout(
    source_path: str | Path,
    output_zip: str | Path,
    only_music: bool = False,
    exclude_shorts: bool = False,
    since_year: int | None = None,
    keep_searches: bool = False,
    blur_timestamps_to_hour: bool = False,
) -> dict:
    """Create a privacy-sanitized Takeout .zip safe to share with friends or third-party projects."""
    src = TakeoutSource(source_path)
    kept_files: list[str] = []
    dropped_files: list[str] = []
    kept_watch = 0
    try:
        private_pl_names: set[str] = set()
        _, pl_raw = src.read_text_matching("playlists/playlists.csv")
        if pl_raw:
            for row in csv.DictReader(io.StringIO(pl_raw)):
                if row.get("Playlist visibility") == "Private":
                    title = (row.get("Playlist title (original)") or "").strip().lower()
                    if title:
                        private_pl_names.add(title)

        Path(output_zip).parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(output_zip, "w", compression=zipfile.ZIP_DEFLATED) as out_z:
            for name in src.namelist():
                low = name.lower()
                if any(seg in low for seg in ("/channels/", "/live chats/", "/playables/", "/comments/", "/my live chat")):
                    dropped_files.append(name)
                    continue
                if ("search-history." in low or "suchverlauf." in low or "historia wyszukiwania." in low) and not keep_searches:
                    dropped_files.append(name)
                    continue
                if "/playlists/" in low:
                    base = low.rsplit("/", 1)[-1].replace(" videos.csv", "")
                    if "playlists.csv" in low or "watch later" in low or base in private_pl_names:
                        dropped_files.append(name)
                        continue
                if only_music and "/subscriptions/" in low:
                    dropped_files.append(name)
                    continue

                is_wh_json = any(k in low for k in ("watch-history.json", "wiedergabeverlauf.json", "historia oglądania.json"))
                is_wh_html = any(k in low for k in ("watch-history.html", "wiedergabeverlauf.html", "historia oglądania.html"))
                if is_wh_json or is_wh_html:
                    raw = src.read_bytes(name).decode("utf-8", errors="replace")
                    items = parse_takeout_html(raw) if is_wh_html else json.loads(raw)
                    filtered = []
                    for x in items:
                        url = x.get("titleUrl", "")
                        is_ytm = x.get("header") == "YouTube Music" or "music.youtube.com" in url
                        if only_music and not is_ytm:
                            continue
                        kind, ct = classify_and_strip(x.get("title", ""), url)
                        if kind == "post":
                            continue
                        if exclude_shorts and not is_ytm and ("#short" in ct.lower() or "/shorts/" in url.lower()):
                            continue
                        ts = x.get("time", "")
                        if since_year and ts[:4].isdigit() and int(ts[:4]) < since_year:
                            continue
                        clean_x = dict(x)
                        clean_x.pop("details", None)
                        clean_x.pop("locationInfos", None)
                        if blur_timestamps_to_hour and "T" in ts and len(ts) >= 13:
                            clean_x["time"] = ts[:13] + ":00:00.000Z"
                        filtered.append(clean_x)
                    kept_watch = len(filtered)
                    target_name = re.sub(r"\.html$", ".json", name, flags=re.I) if is_wh_html else name
                    out_z.writestr(target_name, json.dumps(filtered, ensure_ascii=False, indent=2))
                    kept_files.append(target_name)
                else:
                    out_z.writestr(name, src.read_bytes(name))
                    kept_files.append(name)
    finally:
        src.close()

    return {
        "output_zip": str(output_zip),
        "kept_files": len(kept_files),
        "dropped_files": len(dropped_files),
        "kept_watch_entries": kept_watch,
    }


def render_markdown(report: dict) -> str:
    yt = report["youtube"]
    ytm = report["youtube_music"]
    si = report["shorts_impact"]
    meta = report["meta"]
    start = (meta["span_start"] or "")[:10]
    end = (meta["span_end"] or "")[:10]
    mode_lbl = "Long-Form Only (Shorts Excluded)" if meta.get("exclude_shorts") else "All Videos (Shorts Included)"
    lines = [
        "# YouTube Rewind & YouTube Music Recap",
        "",
        f"- **Span:** `{start}` to `{end}` (`{meta['timezone']}`, source: `{meta['watch_format'].upper()}`, granularity: `{meta['granularity']}`)",
        f"- **YouTube Filter Mode:** `{mode_lbl}` (Dataset is `{si['shorts_pct']}%` Shorts / `{si['long_form_pct']}%` Long-Form)",
        f"- **Playback Speeds Modeled:** `{meta['speeds']}`",
        f"- **Total Events:** `{meta['total_watch_events']:,}` watch/view + `{meta['total_search_events']:,}` searches",
    ]
    if meta.get("paused_history_years_detected"):
        lines.append(f"- **Watch-History Paused/Gap Years Detected:** `{meta['paused_history_years_detected']}` (search history remained active)")

    if report.get("summary_blurb"):
        lines += ["", report["summary_blurb"]]

    da = report.get("daily_averages")
    if da:
        lines += [
            "",
            "## Daily Averages (Hours / Day)",
            f"- **Combined (YT + YT Music):** `{da['combined_hours_per_active_day']} h` / active day (`{da['combined_content_1x_hours_per_active_day']} h` at 1x speed; `{da['combined_hours_per_calendar_day']} h` / calendar day)",
            f"- **YouTube:** `{da['youtube_wall_hours_per_active_day']} h` wall / active day (`{da['youtube_content_1x_hours_per_active_day']} h` at 1x speed)",
            f"- **YouTube Music:** `{da['youtube_music_hours_per_active_day']} h` / active day",
            f"- **Peak Hour:** `{da['peak_hour_label']}`",
        ]

    mi = report.get("major_interests") or []
    if mi:
        lines += [
            "",
            "## Major Interests & Topics You Follow (Shorts Excluded)",
            "| Topic | Share | Plays | Wall Hours | `1x` Hours | Top Channels |",
            "| :--- | ---: | ---: | ---: | ---: | :--- |",
        ]
        for t in mi:
            lines.append(
                f"| **{t['name']}** | {t['share_pct']}% | {t['plays']:,} | {t['wall_hours']} h | {t['content_1x_hours']} h | {', '.join(t['top_channels'][:3]) or '—'} |"
            )

    if yt.get("total_plays"):
        lines += [
            "",
            f"## Part I: Regular YouTube ({mode_lbl})",
            f"- **Videos Counted:** `{yt['total_plays']:,}` (`{yt['removed_count']:,}` since deleted/removed)",
            f"- **Wall-Clock Hours:** `{yt['wall_hours']:,} h` -> **Speed-Adjusted `1x` Content:** `{yt['content_1x_hours']:,} h` (`+{yt['hours_saved']:,} h` compressed)",
            f"- **Longest Daily Streak:** `{yt['longest_streak_days']}` days (`{yt['longest_streak_range'][0]}` .. `{yt['longest_streak_range'][1]}`)",
            "",
            "| Year | Plays | Wall Hours | `1x` Content Hours | Short-Form % | Long-Form % | Late-Night % | #1 Channel |",
            "| :--- | ---: | ---: | ---: | ---: | ---: | ---: | :--- |",
        ]
        for y, st in yt["by_year"].items():
            top1 = f"{st['top_creators'][0][0]} ({st['top_creators'][0][1]})" if st["top_creators"] else "—"
            lines.append(
                f"| **{y}** | {st['plays']:,} | {st['wall_hours']} h | **{st['content_1x_hours']} h** | "
                f"{st['short_form_pct']}% | {st['long_form_pct']}% | {st['late_night_pct']}% | {top1} |"
            )

        if meta.get("granularity") in ("month", "quarter"):
            lines += [
                "",
                f"### YouTube Breakdown by {meta['granularity'].title()}",
                f"| {meta['granularity'].title()} | Plays | Wall Hours | `1x` Content Hours | #1 Channel |",
                "| :--- | ---: | ---: | ---: | :--- |",
            ]
            for pk, pst in yt["by_period"].items():
                t1 = f"{pst['top_creators'][0][0]} ({pst['top_creators'][0][1]})" if pst["top_creators"] else "—"
                lines.append(f"| `{pk}` | {pst['plays']:,} | {pst['wall_hours']} h | {pst['content_1x_hours']} h | {t1} |")

    if ytm.get("total_plays"):
        lines += [
            "",
            "## Part II: YouTube Music",
            f"- **Tracks Played:** `{ytm['total_plays']:,}` (`~{ytm['wall_hours']:,} h`)",
            f"- **Active Days:** `{ytm['active_days']}` (Longest streak: `{ytm['longest_streak_days']}` days)",
            f"- **Offline Reconnect Sync Bursts:** `{ytm['offline_sync_bursts']['burst_count']}` bursts (`{ytm['offline_sync_bursts']['songs_in_bursts']}` songs flushed in <2s dumps)",
            "",
            "| Rank | Artist | Total Plays | Unique Songs |",
            "| ---: | :--- | ---: | ---: |",
        ]
        for idx, a in enumerate(ytm["top_creators"][:15], 1):
            lines.append(f"| {idx} | **{a['creator']}** | {a['plays']:,} | {a['unique']} |")

        if meta.get("granularity") in ("month", "quarter"):
            lines += [
                "",
                f"### YouTube Music Breakdown by {meta['granularity'].title()}",
                f"| {meta['granularity'].title()} | Plays | Est. Hours | #1 Artist |",
                "| :--- | ---: | ---: | :--- |",
            ]
            for pk, pst in ytm["by_period"].items():
                t1 = f"{pst['top_creators'][0][0]} ({pst['top_creators'][0][1]})" if pst["top_creators"] else "—"
                lines.append(f"| `{pk}` | {pst['plays']:,} | {pst['wall_hours']} h | {t1} |")

    return "\n".join(lines) + "\n"


def strip_private_report_fields(report: dict) -> dict:
    """Return a deep copy of an analysis report safe to embed in a shareable HTML file sent to friends."""
    clean = json.loads(json.dumps(report))
    clean.pop("privacy_audit", None)
    clean.pop("searches", None)
    clean.pop("circadian", None)
    if "meta" in clean:
        clean["meta"]["shareable_redacted"] = True
    return clean


def render_standalone_html(report_all: dict, report_no_shorts: dict | None = None, shareable: bool = False) -> str:
    """Generate a blue-vinyl Wrapped HTML page with year filtering, smooth decoupled search, Show more, channel logos, specific topics, and replayable content trivia."""
    r_all = strip_private_report_fields(report_all) if shareable else report_all
    r_ns = strip_private_report_fields(report_no_shorts or report_all) if shareable else (report_no_shorts or report_all)
    payload = json.dumps({"all": r_all, "no_shorts": r_ns}, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>YouTube &amp; YT Music Wrapped</title>
<style>
  :root {{
    --bg: #090c12;
    --card: #111622;
    --card-2: #171f30;
    --border: rgba(148,192,240,0.12);
    --border-strong: rgba(148,192,240,0.28);
    --ink: #edf2f8;
    --muted: #8b9cb5;
    --blue: #3b9ae1;
    --blue-deep: #154c79;
    --blue-light: #7cc4fa;
    --ice: #64d2e8;
    --radius: 18px;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    background: var(--bg);
    color: var(--ink);
    font-family: 'Inter', ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    line-height: 1.5;
    -webkit-font-smoothing: antialiased;
    font-variant-numeric: tabular-nums;
  }}
  .wrap {{ max-width: 1120px; margin: 0 auto; padding: 22px 16px 72px; }}
  .display {{ font-weight: 800; letter-spacing: -0.03em; line-height: 1.08; }}
  .story-bars {{ display: grid; grid-template-columns: repeat(6, 1fr); gap: 6px; margin-bottom: 14px; }}
  .sbar {{ height: 4px; border-radius: 999px; border: none; background: rgba(148,192,240,0.14); cursor: pointer; padding: 0; }}
  .sbar.done {{ background: rgba(124,196,250,0.45); }}
  .sbar.active {{ background: var(--blue); }}
  .nav-row {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 14px; }}
  .filter-row {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 18px; padding-bottom: 14px; border-bottom: 1px solid var(--border); }}
  .pills {{ display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }}
  .pill {{
    background: var(--card); color: var(--muted); border: 1px solid var(--border);
    border-radius: 999px; padding: 6px 13px; font-size: 0.81rem; font-weight: 600;
    cursor: pointer; text-decoration: none; display: inline-flex; align-items: center; gap: 5px;
    transition: border-color .15s, color .15s, background .15s;
  }}
  .pill:hover {{ color: var(--ink); border-color: var(--border-strong); }}
  .pill.active {{ background: var(--blue); color: #06101b; border-color: var(--blue); font-weight: 700; }}
  .pill.yr-active {{ background: var(--blue-light); color: #06101b; border-color: var(--blue-light); font-weight: 700; }}
  .pill.shorts-on {{ background: var(--ice); color: #06101b; border-color: var(--ice); font-weight: 700; }}
  .pill:focus-visible, .card-btn:focus-visible {{ outline: 2px solid var(--blue-light); outline-offset: 2px; }}
  .panel {{
    background: var(--card); border: 1px solid var(--border);
    border-radius: var(--radius); padding: 24px; margin-bottom: 18px;
  }}
  .hero-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(290px, 1fr)); gap: 28px; align-items: center; }}
  .stat-strip {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 12px; margin-top: 22px; padding-top: 18px; border-top: 1px solid var(--border);
  }}
  .stat-box {{ background: var(--card-2); border: 1px solid var(--border); border-radius: 14px; padding: 14px 16px; min-width: 0; }}
  .stat-label {{ font-size: 0.78rem; color: var(--muted); margin-bottom: 4px; }}
  .stat-val {{ font-size: 1.5rem; font-weight: 800; letter-spacing: -0.02em; line-height: 1.1; }}
  .stat-sub {{ font-size: 0.75rem; color: var(--muted); margin-top: 3px; }}
  /* Vinyl stage wraps ONLY the album cover + disc so nothing overlaps text or neighboring cards */
  .vinyl-stage {{ position: relative; width: 100%; padding-right: 22%; margin-bottom: 10px; }}
  .vinyl-stage .sleeve {{ position: relative; z-index: 2; }}
  .vinyl-disc {{
    position: absolute; top: 5%; right: 2%; height: 90%; aspect-ratio: 1 / 1; border-radius: 50%; z-index: 1;
    background:
      radial-gradient(circle at center, #090c12 0 7%, #0f1624 7.5% 24%, transparent 25%),
      repeating-radial-gradient(circle at center, rgba(255,255,255,0.06) 0 1px, transparent 1px 4px),
      conic-gradient(from 20deg, #103559, #297ec4, #63b8f5, #185185, #3a9be3, #113a63, #58b0ef, #103559);
    border: 1px solid rgba(124,196,250,0.35);
    box-shadow: 0 10px 26px rgba(0,0,0,0.55);
    transition: transform .25s ease;
  }}
  .card-btn:hover .vinyl-disc, .vinyl-link:hover .vinyl-disc {{ transform: translateX(8%) rotate(16deg); }}
  .sleeve {{
    position: relative; width: 100%; border-radius: 12px; overflow: hidden;
    border: 1px solid var(--border); background: #141c2b;
  }}
  .sleeve.sq {{ aspect-ratio: 1 / 1; }}
  .sleeve.wide {{ aspect-ratio: 16 / 9; }}
  .sleeve img {{ position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover; }}
  .sleeve img.yt-crop {{ transform: scale(1.34); }}
  .sleeve img.logo-center {{ width: 58%; height: 58%; inset: 21%; border-radius: 50%; object-fit: cover; box-shadow: 0 6px 20px rgba(0,0,0,0.45); }}
  .sleeve-grad {{ position: absolute; inset: 0; background: linear-gradient(180deg, rgba(0,0,0,0.0) 0%, transparent 55%, rgba(9,12,18,0.72) 100%); pointer-events: none; }}
  .ov-text {{ position: absolute; left: 10px; right: 10px; bottom: 8px; z-index: 2; }}
  .ch-head {{ display: flex; align-items: center; gap: 8px; margin-top: 10px; min-width: 0; }}
  .ch-logo {{ width: 28px; height: 28px; border-radius: 50%; object-fit: cover; border: 1px solid var(--border-strong); flex-shrink: 0; background: var(--card-2); }}
  .rank-num {{ color: var(--blue-light); font-weight: 800; font-size: 0.86rem; flex-shrink: 0; }}
  .grid-3 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 16px; }}
  .grid-2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 16px; }}
  .grid-4 {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(175px, 1fr)); gap: 14px; }}
  .card-btn {{
    display: block; width: 100%; text-align: left; background: var(--card-2);
    border: 1px solid var(--border); border-radius: 15px; padding: 12px; color: inherit;
    font: inherit; cursor: pointer; min-width: 0; overflow: hidden;
    transition: border-color .15s, background .15s;
  }}
  .card-btn:hover {{ border-color: var(--border-strong); background: #1d273c; }}
  .mini-row {{
    display: flex; align-items: center; gap: 12px; background: var(--card-2);
    border: 1px solid var(--border); border-radius: 14px; padding: 10px; min-width: 0;
    cursor: pointer; color: inherit; font: inherit; width: 100%; text-align: left;
    transition: border-color .15s, background .15s;
  }}
  .mini-row:hover {{ border-color: var(--border-strong); background: #1d273c; }}
  .clamp-2 {{ display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }}
  .clamp-3 {{ display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }}
  .topic-chip {{
    display: inline-flex; align-items: center; gap: 6px; padding: 4px 11px;
    border-radius: 999px; font-size: 0.78rem; font-weight: 600;
    background: rgba(59,154,225,0.14); color: var(--blue-light); border: 1px solid rgba(59,154,225,0.32);
  }}
  .sub-chip {{
    display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 0.72rem;
    background: rgba(148,192,240,0.08); color: var(--muted); border: 1px solid var(--border);
  }}
  .share-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 20px; }}
  .share-card {{
    border-radius: 20px; padding: 24px; display: flex; flex-direction: column;
    justify-content: space-between; gap: 18px; min-width: 0; overflow: hidden;
    border: 1px solid var(--border-strong);
  }}
  .share-cols {{ display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 14px; min-width: 0; }}
  .share-cols > div {{ min-width: 0; overflow: hidden; }}
  .truncate {{ white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .ext-links {{ display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }}
  .ext-a {{
    font-size: 0.74rem; font-weight: 600; padding: 4px 10px; border-radius: 999px;
    background: rgba(148,192,240,0.08); color: var(--ink); text-decoration: none;
    border: 1px solid var(--border);
  }}
  .ext-a:hover {{ border-color: var(--blue-light); color: var(--blue-light); }}
  .vid-link {{
    display: flex; justify-content: space-between; align-items: center; gap: 10px;
    padding: 8px 10px; border-radius: 10px; background: rgba(148,192,240,0.06);
    border: 1px solid var(--border); color: var(--ink); text-decoration: none;
    font-size: 0.8rem; min-width: 0;
  }}
  .vid-link:hover {{ border-color: var(--blue); }}
  .search-inp {{
    background: var(--card-2); border: 1px solid var(--border); color: var(--ink);
    padding: 7px 14px; border-radius: 999px; font-size: 0.82rem; min-width: 210px;
  }}
  .search-inp:focus {{ outline: none; border-color: var(--blue-light); }}
  .muted {{ color: var(--muted); }}
  .more-row {{ display: flex; justify-content: center; gap: 8px; margin-top: 16px; }}
  @media (max-width: 560px) {{
    .panel {{ padding: 18px; }}
    .share-cols {{ grid-template-columns: minmax(0, 1fr); }}
  }}
</style>
</head>
<body>
<div class="wrap">
  <div class="story-bars" id="sbars"></div>
  <div class="nav-row">
    <div class="pills" id="cpills"></div>
    <div style="display:flex;gap:6px;align-items:center">
      <button class="pill" id="shorts-btn" onclick="noShorts=!noShorts;resetQuiz();render()"></button>
      <button class="pill" onclick="idx=(idx+5)%6;render()" aria-label="Previous section">&lsaquo;</button>
      <button class="pill" onclick="idx=(idx+1)%6;render()" aria-label="Next section">&rsaquo;</button>
    </div>
  </div>
  <div class="filter-row">
    <div class="pills" id="yr-pills"></div>
    <div id="hidden-note" class="muted" style="font-size:0.78rem"></div>
  </div>
  <div id="stage"></div>
</div>
<div id="modal" onclick="this.style.display='none'" style="display:none;position:fixed;inset:0;z-index:50;background:rgba(4,7,12,0.82);align-items:center;justify-content:center;padding:16px"></div>
<script>
const BUNDLE = {payload};
const CHAPS = ["Overview", "Bands & Songs", "YouTube Channels", "What I'm Into", "By Month", "Trivia & Share"];
const PALS = [["#132238","#3b9ae1"],["#102636","#64d2e8"],["#161f33","#7cc4fa"],["#112030","#2c7bb6"],["#142536","#4fa3d9"]];
const LIVE_COVERS = {{}};
const LIVE_BIOS = {{}};
const HIDDEN_CHANNELS = new Set();
let idx = 0, noShorts = true, selYear = "all", selHr = 12;
let qArt = "", qSong = "", qCh = "";
let limArt = 12, limSong = 12, limCh = 12, limMos = 18;
let quizPool = [], quizRound = 0, quizItems = [], quizAns = {{}}, quizSig = "";

// Build lookup maps from the all-time reports so per-year views inherit embedded covers/avatars without duplication
const ART_META = {{}}, CH_META = {{}}, SONG_META = {{}};
for (const rep of [BUNDLE.all, BUNDLE.no_shorts]) {{
  (rep.youtube_music?.top_creators || []).forEach(a => {{
    if (!ART_META[a.creator]) ART_META[a.creator] = {{}};
    if (a.cover) ART_META[a.creator].cover = a.cover;
    if (a.genre) ART_META[a.creator].genre = a.genre;
    if (a.wiki_bio) ART_META[a.creator].wiki_bio = a.wiki_bio;
  }});
  (rep.youtube?.top_creators || []).forEach(c => {{
    if (!CH_META[c.creator]) CH_META[c.creator] = {{}};
    if (c.cover) CH_META[c.creator].cover = c.cover;
    if (c.avatar) CH_META[c.creator].avatar = c.avatar;
    if (c.wiki_bio) CH_META[c.creator].wiki_bio = c.wiki_bio;
  }});
  (rep.youtube_music?.top_items || []).forEach(s => {{
    const k = (s.creator || "") + "::" + s.title;
    if (s.cover) SONG_META[k] = s.cover;
  }});
}}

const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}}[c]));

function cleanSongTitle(s) {{
  return String(s || "")
    .replace(/[\\(\\[][^\\)\\]]*(official|video|audio|lyric|lyrics|visualizer|remaster|remastered|hd|4k|hq|live|version|explicit|clean|music video|full album|mv|clip)[^\\)\\]]*[\\)\\]]/gi, " ")
    .replace(/\\s+(feat\\.?|ft\\.?|featuring)\\s+.*$/i, "")
    .replace(/\\s+/g, " ")
    .trim();
}}
function normTxt(s) {{
  return cleanSongTitle(s).toLowerCase().replace(/[^\\p{{L}}\\p{{N}}\\s]/gu, " ").replace(/\\s+/g, " ").trim();
}}

function activeData() {{
  const base = noShorts ? BUNDLE.no_shorts : BUNDLE.all;
  let yt, ytm, da, topics, niches, notInto, blurb, spanLabel;
  if (selYear !== "all" && base.by_year_detail?.[selYear]) {{
    const yd = base.by_year_detail[selYear];
    yt = yd.youtube;
    ytm = yd.youtube_music;
    da = yd.daily_averages || {{}};
    topics = yd.major_interests || [];
    niches = yd.niche_interests || [];
    notInto = yd.not_into || [];
    blurb = yd.summary_blurb || "";
    spanLabel = selYear;
  }} else {{
    yt = base.youtube;
    ytm = base.youtube_music;
    da = base.daily_averages || {{}};
    topics = base.major_interests || [];
    niches = base.niche_interests || [];
    notInto = base.not_into || [];
    blurb = base.summary_blurb || "";
    const y1 = base.meta.span_start?.slice(0,4) || "";
    const y2 = base.meta.span_end?.slice(0,4) || "";
    spanLabel = (y1 && y2 && y1 !== y2) ? `${{y1}}–${{y2}}` : (y1 || y2);
  }}
  const visCh = (yt.top_creators || []).filter(c => !HIDDEN_CHANNELS.has(c.creator));
  return {{ base, yt: {{ ...yt, top_creators: visCh }}, ytm, da, topics, niches, notInto, blurb, spanLabel }};
}}

function availableYears() {{
  const yrs = new Set([
    ...Object.keys(BUNDLE.all.by_year_detail || {{}}),
    ...Object.keys(BUNDLE.no_shorts.by_year_detail || {{}}),
  ]);
  return Array.from(yrs).sort().reverse();
}}

function musicLinks(artist, song="") {{
  const q = encodeURIComponent(song ? `${{artist}} ${{cleanSongTitle(song)}}` : artist);
  const aq = encodeURIComponent(artist);
  return `<div class="ext-links" onclick="event.stopPropagation()">
    <a class="ext-a" href="https://open.spotify.com/search/${{q}}" target="_blank" rel="noopener">Spotify</a>
    <a class="ext-a" href="https://music.youtube.com/search?q=${{q}}" target="_blank" rel="noopener">YT Music</a>
    <a class="ext-a" href="https://music.apple.com/search?term=${{q}}" target="_blank" rel="noopener">Apple Music</a>
    <a class="ext-a" href="https://www.last.fm/music/${{aq}}" target="_blank" rel="noopener">Last.fm</a>
    <a class="ext-a" href="https://rateyourmusic.com/search?searchterm=${{aq}}&searchtype=a" target="_blank" rel="noopener">RYM</a>
  </div>`;
}}

function channelLinks(channel, vid="") {{
  const cq = encodeURIComponent(channel);
  return `<div class="ext-links" onclick="event.stopPropagation()">
    <a class="ext-a" href="https://www.youtube.com/results?search_query=${{cq}}" target="_blank" rel="noopener">YouTube</a>
    ${{vid ? `<a class="ext-a" href="https://www.youtube.com/watch?v=${{esc(vid)}}" target="_blank" rel="noopener">Sample video</a>` : ""}}
    <a class="ext-a" href="https://www.google.com/search?q=${{cq}}+youtube+channel" target="_blank" rel="noopener">Search web</a>
  </div>`;
}}

window.ytThumbCheck = function(img) {{
  if (img.naturalWidth > 0 && img.naturalWidth <= 120) window.ytThumbNext(img);
}};
window.ytThumbNext = function(img) {{
  const list = (img.dataset.vids || "").split(",").filter(Boolean);
  const nextIdx = (+img.dataset.idx || 0) + 1;
  if (nextIdx < list.length) {{
    img.dataset.idx = nextIdx;
    img.src = `https://i.ytimg.com/vi/${{list[nextIdx]}}/hqdefault.jpg`;
  }} else {{
    img.remove();
  }}
}};

const PENALTY_WORDS = ["cover","tribute","karaoke","8-bit","8 bit","lullaby","instrumental","piano","acoustic","remix","sped up","slowed","reverb","nightcore","lo-fi","lofi","backing track"];

async function hydrateMusicCovers() {{
  const {{ ytm }} = activeData();
  const targets = [];
  (ytm.top_creators || []).slice(0, Math.min(30, limArt)).forEach(a => {{
    const key = "a:" + a.creator;
    const pre = a.cover || ART_META[a.creator]?.cover;
    if (!pre && !LIVE_COVERS[key]) targets.push([key, a.creator, a.creator, ""]);
  }});
  (ytm.top_items || []).slice(0, Math.min(30, limSong)).forEach(s => {{
    const sk = (s.creator || "") + "::" + s.title;
    const key = "s:" + sk;
    const pre = s.cover || SONG_META[sk];
    if (!pre && !LIVE_COVERS[key]) targets.push([key, `${{s.creator}} ${{cleanSongTitle(s.title)}}`, s.creator || "", s.title || ""]);
  }});
  if (!targets.length) return;
  await Promise.all(targets.map(async ([key, term, artistHint, trackHint]) => {{
    try {{
      const r = await fetch(`https://itunes.apple.com/search?media=music&entity=song&limit=10&term=${{encodeURIComponent(term)}}`);
      const j = await r.json();
      const ah = normTxt(artistHint), th = normTxt(trackHint);
      let best = null, bestScore = -999;
      for (const it of (j.results || [])) {{
        const na = normTxt(it.artistName || ""), nt = normTxt(it.trackName || "");
        let as = 0;
        if (ah) {{
          if (na === ah) as = 60;
          else if (na.includes(ah) || ah.includes(na)) as = 35;
          else continue;
        }}
        let ts = 0;
        if (th) {{
          if (nt === th) ts = 80;
          else if (nt.startsWith(th) || th.startsWith(nt)) ts = 55;
          else if (nt.includes(th) || th.includes(nt)) ts = 45;
        }}
        let pen = 0;
        const lowT = (it.trackName || "").toLowerCase(), lowH = (trackHint || "").toLowerCase();
        if (PENALTY_WORDS.some(w => lowT.includes(w) && !lowH.includes(w))) pen = -50;
        const score = as + ts + pen;
        if (score > bestScore && (!th || ts > 0 || as >= 60)) {{ bestScore = score; best = it; }}
      }}
      const u = best?.artworkUrl100?.replace("100x100bb", "400x400bb");
      if (u) {{
        LIVE_COVERS[key] = u;
        document.querySelectorAll(`img[data-mkey="${{CSS.escape(key)}}"]`).forEach(el => {{
          el.src = u; el.style.display = "block"; el.classList.remove("yt-crop");
        }});
      }}
    }} catch (_) {{}}
  }}));
}}

function lookupCover(kind, obj) {{
  if (kind === "artist") return obj.cover || ART_META[obj.creator]?.cover || LIVE_COVERS["a:" + obj.creator] || "";
  if (kind === "song") {{
    const k = (obj.creator || "") + "::" + obj.title;
    return obj.cover || SONG_META[k] || LIVE_COVERS["s:" + k] || "";
  }}
  return obj.cover || CH_META[obj.creator]?.cover || "";
}}
function lookupAvatar(obj) {{
  return obj.avatar || CH_META[obj.creator]?.avatar || "";
}}

function sleeve(title, sub, obj, kind, sq=true, overlay=false, mkey="") {{
  const h = ((title||"X").charCodeAt(0) + (title||"").length * 7) % PALS.length;
  const [bg, acc] = PALS[h];
  const init = (title||"?").split(/\\s+/).slice(0,2).map(w=>w[0]||"").join("").toUpperCase();
  const preCover = lookupCover(kind, obj || {{}});
  const avatar = kind === "channel" ? lookupAvatar(obj || {{}}) : "";
  const vids = obj?.vids?.length ? obj.vids : (obj?.vid ? [obj.vid] : []);
  let imgTag = "";
  if (preCover) {{
    imgTag = `<img src="${{esc(preCover)}}" alt="" data-mkey="${{esc(mkey)}}" onerror="this.remove()" />`;
  }} else if (kind === "channel" && !vids.length && avatar) {{
    imgTag = `<img src="${{esc(avatar)}}" class="logo-center" alt="" onerror="this.remove()" />`;
  }} else if (vids.length) {{
    const cls = sq ? "yt-crop" : "";
    imgTag = `<img src="https://i.ytimg.com/vi/${{esc(vids[0])}}/hqdefault.jpg" class="${{cls}}" data-mkey="${{esc(mkey)}}" data-vids="${{esc(vids.join(','))}}" data-idx="0" alt="" onload="ytThumbCheck(this)" onerror="ytThumbNext(this)" />`;
  }} else if (mkey) {{
    imgTag = `<img src="" style="display:none" data-mkey="${{esc(mkey)}}" onload="this.style.display='block'" alt="" />`;
  }}
  return `<div class="sleeve ${{sq?'sq':'wide'}}" style="background:${{bg}}">
    <svg viewBox="0 0 200 200" preserveAspectRatio="xMidYMid slice" style="position:absolute;inset:0;width:100%;height:100%">
      <defs><linearGradient id="lg${{h}}" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="${{acc}}" stop-opacity="0.34"/><stop offset="100%" stop-color="${{bg}}"/></linearGradient></defs>
      <rect width="200" height="200" fill="url(#lg${{h}})"/>
      <circle cx="150" cy="52" r="56" fill="none" stroke="${{acc}}" stroke-width="2" opacity="0.28"/>
      <text x="16" y="46" fill="#edf2f8" fill-opacity="0.5" font-weight="800" font-size="30">${{esc(init)}}</text>
    </svg>
    ${{imgTag}}
    <div class="sleeve-grad"></div>
    ${{overlay ? `<div class="ov-text"><div class="truncate" style="font-weight:700;font-size:0.86rem">${{esc(title)}}</div>${{sub?`<div class="truncate" style="font-size:0.74rem;color:rgba(237,242,248,0.75)">${{esc(sub)}}</div>`:""}}</div>` : ""}}
  </div>`;
}}

function hideChannel(name) {{
  HIDDEN_CHANNELS.add(name);
  document.getElementById("modal").style.display = "none";
  resetQuiz();
  render();
}}
function unhideAll() {{
  HIDDEN_CHANNELS.clear();
  resetQuiz();
  render();
}}

async function openModal(kind, name) {{
  const {{ yt, ytm }} = activeData();
  const list = kind === "artist" ? ytm.top_creators : yt.top_creators;
  const it = list.find(x => x.creator === name);
  if (!it) return;
  const allTimeYr = (kind === "artist" ? BUNDLE.all.youtube_music : (noShorts ? BUNDLE.no_shorts.youtube : BUNDLE.all.youtube)).top_creators.find(x => x.creator === name)?.by_year || it.by_year || {{}};
  const yrs = Object.entries(allTimeYr);
  const maxY = Math.max(1, ...yrs.map(x => x[1]));
  const m = document.getElementById("modal");
  const bioKey = `${{kind}}:${{name}}`;
  const langNames = {{en: "English", pl: "Polish", de: "German"}};
  const langTag = it.primary_lang ? ` &bull; ${{langNames[it.primary_lang] || it.primary_lang}}` : "";
  const genre = it.genre || ART_META[name]?.genre || "";
  const wikiBio = it.wiki_bio || (kind === "artist" ? ART_META[name]?.wiki_bio : CH_META[name]?.wiki_bio) || LIVE_BIOS[bioKey] || "";
  const topVids = it.top_videos || [];

  const draw = () => {{
    const wk = wikiBio || LIVE_BIOS[bioKey] || "";
    const mainDesc = kind === "channel" ? (it.derived_bio || wk) : (wk || it.derived_bio || "");
    const avatar = kind === "channel" ? lookupAvatar(it) : "";
    m.innerHTML = `<div onclick="event.stopPropagation()" style="max-width:530px;width:100%;max-height:88vh;overflow-y:auto;background:var(--card);border:1px solid var(--border-strong);border-radius:20px;padding:22px">
      <div style="display:flex;justify-content:space-between;gap:12px;align-items:flex-start;margin-bottom:14px">
        <div style="display:flex;gap:14px;align-items:center;min-width:0">
          <div style="width:${{kind==='channel'?'112px':'76px'}};flex-shrink:0">${{sleeve(it.creator,"",it,kind,kind==="artist",false,kind==="artist"?"a:"+it.creator:"")}}</div>
          <div style="min-width:0">
            <div style="font-size:0.76rem;font-weight:600;color:var(--blue-light)">${{kind==="artist"?(genre||"Artist"):"YouTube channel"}}${{langTag}}</div>
            <div style="display:flex;align-items:center;gap:8px;margin-top:2px">
              ${{avatar ? `<img class="ch-logo" src="${{esc(avatar)}}" alt="" onerror="this.remove()" />` : ""}}
              <div class="display" style="font-size:1.3rem;word-break:break-word">${{esc(it.creator)}}</div>
            </div>
            <div class="muted" style="font-size:0.8rem;margin-top:2px">${{it.plays.toLocaleString()}} plays &bull; ${{it.unique}} unique ${{kind==="artist"?"tracks":"videos"}}${{it.wall_hours!=null?` &bull; ~${{it.wall_hours}}h`:""}}</div>
          </div>
        </div>
        <button class="pill" onclick="document.getElementById('modal').style.display='none'" aria-label="Close">&times;</button>
      </div>
      ${{mainDesc ? `<div style="font-size:0.86rem;color:var(--ink);background:var(--card-2);border:1px solid var(--border);padding:12px 14px;border-radius:12px;margin-bottom:12px">${{esc(mainDesc)}}</div>` : ""}}
      ${{(kind==="channel" && wk && wk !== mainDesc) ? `<div class="muted" style="font-size:0.8rem;margin-bottom:12px;padding:0 2px">${{esc(wk)}}</div>` : ""}}
      ${{topVids.length ? `<div style="margin-bottom:14px">
        <div style="font-size:0.78rem;font-weight:700;color:var(--muted);margin-bottom:6px">${{kind==="artist"?"Most played tracks":"Top videos watched"}}</div>
        <div style="display:flex;flex-direction:column;gap:6px">
          ${{topVids.slice(0,5).map(v => kind==="channel" && v.vid
            ? `<a class="vid-link" href="https://www.youtube.com/watch?v=${{esc(v.vid)}}" target="_blank" rel="noopener"><span class="truncate">${{esc(v.title)}}</span><span class="muted" style="flex-shrink:0">${{v.plays}}x</span></a>`
            : `<div class="vid-link"><span class="truncate">${{esc(v.title)}}</span><span class="muted" style="flex-shrink:0">${{v.plays}}x</span></div>`).join("")}}
        </div>
      </div>` : ""}}
      ${{yrs.length ? `<div style="margin-bottom:14px">
        <div style="font-size:0.78rem;font-weight:700;color:var(--muted);margin-bottom:6px">Plays by year</div>
        ${{yrs.map(([y,v])=>`<div style="display:flex;align-items:center;gap:8px;font-size:0.8rem;margin:5px 0">
          <b style="width:42px">${{esc(y)}}</b>
          <div style="flex:1;height:8px;background:rgba(148,192,240,0.1);border-radius:99px;overflow:hidden"><div style="height:100%;width:${{Math.round(v/maxY*100)}}%;background:var(--blue)"></div></div>
          <span style="width:46px;text-align:right;font-weight:700">${{v}}</span></div>`).join("")}}
      </div>` : ""}}
      <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px">
        <div>
          <div class="muted" style="font-size:0.76rem;margin-bottom:2px">Open on</div>
          ${{kind === "artist" ? musicLinks(it.creator) : channelLinks(it.creator, it.vid)}}
        </div>
        ${{kind === "channel" ? `<button class="pill" style="margin-top:16px" onclick="hideChannel('${{name.replace(/'/g,"\\'")}}')">Hide channel</button>` : ""}}
      </div>
    </div>`;
  }};
  draw();
  m.style.display = "flex";
  if (!wikiBio && kind === "artist" && !LIVE_BIOS[bioKey]) {{
    try {{
      const r = await fetch(`https://en.wikipedia.org/api/rest_v1/page/summary/${{encodeURIComponent(name.replace(/ /g, "_"))}}`);
      if (r.ok) {{
        const j = await r.json();
        if (j.extract && j.type !== "disambiguation" && /(band|music|singer|album|metal|rock|pop|rap|artist|songwriter)/i.test(j.extract)) {{
          LIVE_BIOS[bioKey] = j.extract.split(". ").slice(0, 2).join(". ") + ".";
          draw();
        }}
      }}
    }} catch (_) {{}}
  }}
}}

function fitText(ctx, text, maxWidth) {{
  const s = String(text || "");
  if (ctx.measureText(s).width <= maxWidth) return s;
  let lo = 0, hi = s.length;
  while (lo < hi) {{
    const mid = Math.ceil((lo + hi) / 2);
    if (ctx.measureText(s.slice(0, mid) + "…").width <= maxWidth) lo = mid;
    else hi = mid - 1;
  }}
  return s.slice(0, Math.max(0, lo)) + "…";
}}

function downloadPng(kind) {{
  const {{ yt, ytm, da, topics, spanLabel }} = activeData();
  const isM = kind === "music";
  const c = document.createElement("canvas"); c.width = 1080; c.height = 1350;
  const x = c.getContext("2d");
  if (isM) {{
    const grad = x.createLinearGradient(0, 0, 1080, 1350);
    grad.addColorStop(0, "#123456"); grad.addColorStop(1, "#0b1a2e");
    x.fillStyle = grad; x.fillRect(0, 0, 1080, 1350);
    x.fillStyle = "#3b9ae1"; x.fillRect(0, 0, 1080, 14);
  }} else {{
    x.fillStyle = "#111622"; x.fillRect(0, 0, 1080, 1350);
    x.fillStyle = "#64d2e8"; x.fillRect(0, 0, 1080, 14);
  }}
  const fg = "#edf2f8", sub = "rgba(237,242,248,0.68)", rule = "rgba(148,192,240,0.2)";
  const pad = 72, colW = 440, col2X = 568;

  x.fillStyle = isM ? "#7cc4fa" : "#64d2e8"; x.font = "700 26px Inter,system-ui,sans-serif";
  x.fillText(fitText(x, isM ? "YouTube Music recap" : `YouTube recap ${{noShorts?'(no Shorts)':'(all videos)'}}`, 660), pad, 108, 660);
  x.fillStyle = fg; x.font = "800 92px Inter,system-ui,sans-serif";
  x.fillText(fitText(x, spanLabel || "Recap", 660), pad, 212, 660);

  x.strokeStyle = rule; x.lineWidth = 2;
  x.beginPath(); x.moveTo(pad, 336); x.lineTo(1080 - pad, 336); x.stroke();

  x.fillStyle = sub; x.font = "700 22px Inter,system-ui,sans-serif";
  x.fillText(isM ? "Top artists" : "Top channels", pad, 388, colW);
  x.fillText(isM ? "Top tracks" : (topics.length ? "Top topics" : "More channels"), col2X, 388, colW);

  const c1 = (isM ? ytm.top_creators : yt.top_creators).slice(0, 5).map(i => i.creator);
  const c2 = isM
    ? ytm.top_items.slice(0, 5).map(i => i.title)
    : (topics.length ? topics.slice(0, 5).map(t => t.name) : yt.top_creators.slice(5, 10).map(i => i.creator));
  x.fillStyle = fg; x.font = "700 30px Inter,system-ui,sans-serif";
  c1.forEach((t, i) => x.fillText(fitText(x, `${{i+1}}. ${{t}}`, colW), pad, 452 + i * 72, colW));
  c2.forEach((t, i) => x.fillText(fitText(x, `${{i+1}}. ${{t}}`, colW), col2X, 452 + i * 72, colW));

  x.beginPath(); x.moveTo(pad, 860); x.lineTo(1080 - pad, 860); x.stroke();
  x.fillStyle = sub; x.font = "700 22px Inter,system-ui,sans-serif";
  x.fillText(isM ? "Listening time" : "1x video content", pad, 920, 936);
  x.fillStyle = fg; x.font = "800 78px Inter,system-ui,sans-serif";
  x.fillText(fitText(x, isM ? `${{Math.round((ytm.wall_hours||0)*60).toLocaleString()}} min` : `${{yt.content_1x_hours}} hrs`, 936), pad, 1008, 936);
  x.font = "600 28px Inter,system-ui,sans-serif";
  const subStat = isM
    ? `${{ytm.total_plays.toLocaleString()}} tracks, ~${{ytm.avg_wall_hours_per_active_day || 0}}h per active day`
    : `${{yt.wall_hours}}h watched (+${{yt.hours_saved}}h saved), ~${{yt.avg_wall_hours_per_active_day || 0}}h per active day`;
  x.fillText(fitText(x, subStat, 936), pad, 1066, 936);
  if (topics[0]) {{
    x.fillStyle = sub; x.font = "600 24px Inter,system-ui,sans-serif";
    x.fillText(fitText(x, `Top topic: ${{topics[0].name}}`, 936), pad, 1138, 936);
  }}
  if (da.peak_hour_label) {{
    x.fillStyle = sub; x.font = "600 24px Inter,system-ui,sans-serif";
    x.fillText(fitText(x, `Busiest hour: ${{da.peak_hour_label}}`, 936), pad, 1180, 936);
  }}

  const heroObj = isM ? ytm.top_creators?.[0] : yt.top_creators?.[0];
  const finish = () => {{ const a = document.createElement("a"); a.href = c.toDataURL("image/png"); a.download = `wrapped-${{kind}}-${{selYear}}.png`; a.click(); }};
  const src = heroObj ? lookupCover(isM ? "artist" : "channel", heroObj) : "";
  if (src && src.startsWith("data:")) {{
    const im = new Image();
    im.onload = () => {{
      x.save(); x.beginPath(); x.roundRect(776, 68, 232, 232, 20); x.clip();
      x.drawImage(im, 776, 68, 232, 232); x.restore(); finish();
    }};
    im.onerror = finish;
    im.src = src;
  }} else finish();
}}

function shuffle(arr) {{
  const a = arr.slice();
  for (let i = a.length - 1; i > 0; i--) {{
    const j = Math.floor(Math.random() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }}
  return a;
}}

function buildQuizPool() {{
  const {{ base, yt, ytm, da, topics }} = activeData();
  const pool = [];
  const chs = yt.top_creators || [];
  const arts = ytm.top_creators || [];
  const songs = ytm.top_items || [];

  // Video content questions: match actual watched videos to their channel
  if (chs.length >= 4) {{
    const chNames = chs.map(c => c.creator);
    chs.slice(0, 8).forEach(ch => {{
      const vTitle = ch.top_videos?.[0]?.title;
      if (!vTitle || vTitle.length < 8) return;
      const others = shuffle(chNames.filter(n => n !== ch.creator)).slice(0, 3);
      if (others.length < 3) return;
      const opts = shuffle([ch.creator, ...others]);
      pool.push({{ q: `Which channel posted "${{vTitle}}"?`, opts, ans: opts.indexOf(ch.creator) }});
    }});
  }}

  // Song -> artist questions
  if (arts.length >= 4) {{
    const aNames = arts.map(a => a.creator);
    const seenS = new Set();
    songs.slice(0, 12).forEach(s => {{
      if (!s.title || !s.creator || seenS.has(s.creator)) return;
      seenS.add(s.creator);
      const others = shuffle(aNames.filter(n => n !== s.creator)).slice(0, 3);
      if (others.length < 3) return;
      const opts = shuffle([s.creator, ...others]);
      pool.push({{ q: `Who made "${{cleanSongTitle(s.title)}}"?`, opts, ans: opts.indexOf(s.creator) }});
    }});
  }}

  // Head-to-head comparisons
  if (chs.length >= 6) {{
    const pairs = [[0, 2], [1, 4], [2, 5]];
    pairs.forEach(([i, j]) => {{
      const a = chs[i], b = chs[j];
      if (!a || !b || a.plays === b.plays) return;
      const opts = shuffle([a.creator, b.creator]);
      const win = a.plays > b.plays ? a.creator : b.creator;
      pool.push({{ q: `Which channel did you watch more: ${{a.creator}} or ${{b.creator}}?`, opts, ans: opts.indexOf(win) }});
    }});
  }}
  if (songs.length >= 4 && songs[0].plays !== songs[3].plays) {{
    const opts = shuffle([songs[0].title, songs[3].title]);
    pool.push({{ q: `Which song came up on more days?`, opts, ans: opts.indexOf(songs[0].title) }});
  }}
  if (topics.length >= 3) {{
    const names = topics.map(t => t.name);
    const opts = shuffle([names[0], ...shuffle(names.slice(1)).slice(0, 3)]);
    if (opts.length >= 2) pool.push({{ q: "Which topic took the most watch time?", opts, ans: opts.indexOf(names[0]) }});
  }}

  // Monthly champion question
  const mos = (ytm.monthly_champions || []).filter(m => m.top_creator && m.top_creator !== "—");
  if (mos.length && arts.length >= 4) {{
    const pick = mos[Math.floor(mos.length / 2)];
    const others = shuffle(arts.map(a => a.creator).filter(n => n !== pick.top_creator)).slice(0, 3);
    if (others.length === 3) {{
      const opts = shuffle([pick.top_creator, ...others]);
      pool.push({{ q: `Who was your #1 artist in ${{pick.month}}?`, opts, ans: opts.indexOf(pick.top_creator) }});
    }}
  }}

  // Year peak question
  if (selYear === "all" && arts[0]?.by_year && Object.keys(arts[0].by_year).length >= 2) {{
    const entries = Object.entries(arts[0].by_year);
    const bestY = entries.sort((a, b) => b[1] - a[1])[0][0];
    const opts = shuffle(entries.map(e => e[0])).slice(0, 4);
    if (!opts.includes(bestY)) opts[0] = bestY;
    pool.push({{ q: `Which year had your most plays for ${{arts[0].creator}}?`, opts: shuffle(opts), ans: -1 }});
    pool[pool.length - 1].ans = pool[pool.length - 1].opts.indexOf(bestY);
  }}

  // Routine & numbers
  if (da.peak_hour_label) {{
    const p = da.peak_hour ?? 12;
    const raw = [da.peak_hour_label, `${{String((p+5)%24).padStart(2,'0')}}:00`, `${{String((p+10)%24).padStart(2,'0')}}:00`, `${{String((p+15)%24).padStart(2,'0')}}:00`];
    const opts = shuffle(Array.from(new Set(raw)));
    pool.push({{ q: "What hour of the day had the most plays?", opts, ans: opts.indexOf(da.peak_hour_label) }});
  }}
  if (base.shorts_impact?.shorts_pct > 0) {{
    const sp = base.shorts_impact.shorts_pct + "%";
    const opts = shuffle(Array.from(new Set([sp, "6%", "42%", "85%"])).slice(0, 4));
    if (!opts.includes(sp)) opts[0] = sp;
    pool.push({{ q: "Roughly how much of your raw YouTube history was Shorts?", opts, ans: opts.indexOf(sp) }});
  }}
  if (yt.longest_streak_days > 1) {{
    const sk = `${{yt.longest_streak_days}} days`;
    const opts = shuffle([sk, `${{Math.max(2, Math.round(yt.longest_streak_days*0.5))}} days`, `${{yt.longest_streak_days + 21}} days`, `${{Math.max(3, Math.round(yt.longest_streak_days*0.25))}} days`]);
    pool.push({{ q: "What was your longest daily YouTube streak?", opts, ans: opts.indexOf(sk) }});
  }}

  return shuffle(pool);
}}

function ensureQuiz() {{
  const sig = `${{noShorts}}|${{selYear}}|${{HIDDEN_CHANNELS.size}}`;
  if (sig !== quizSig) {{
    quizSig = sig;
    quizPool = buildQuizPool();
    quizRound = 0;
    quizAns = {{}};
    quizItems = quizPool.slice(0, 5);
  }}
}}
function resetQuiz() {{ quizSig = ""; }}
function newQuizRound() {{
  if (!quizPool.length) return;
  quizRound = (quizRound + 1) % Math.max(1, Math.ceil(quizPool.length / 5));
  const start = quizRound * 5;
  quizItems = quizPool.slice(start, start + 5);
  if (quizItems.length < Math.min(5, quizPool.length)) {{
    quizPool = shuffle(quizPool);
    quizRound = 0;
    quizItems = quizPool.slice(0, 5);
  }}
  quizAns = {{}};
  renderQuizOnly();
}}
function retryQuizRound() {{
  quizAns = {{}};
  renderQuizOnly();
}}

function renderArtistsList() {{
  const el = document.getElementById("artists-list");
  if (!el) return;
  const {{ ytm }} = activeData();
  const q = qArt.trim().toLowerCase();
  const all = (ytm.top_creators || []).filter(a => !q || a.creator.toLowerCase().includes(q));
  const shown = all.slice(0, limArt);
  const top3 = q ? [] : shown.slice(0, 3);
  const rest = q ? shown : shown.slice(3);
  const startRank = q ? 1 : 4;
  el.innerHTML = (top3.length ? `<div class="grid-3" style="margin-bottom:18px">${{top3.map((a, i) => `
    <button class="card-btn" onclick="openModal('artist','${{a.creator.replace(/'/g,"\\'")}}')">
      <div class="vinyl-stage"><div class="vinyl-disc"></div>${{sleeve(a.creator,"",a,"artist",true,false,"a:"+a.creator)}}</div>
      <div style="display:flex;align-items:baseline;gap:7px">
        <span class="rank-num">${{i+1}}.</span>
        <span style="font-weight:700;font-size:1rem">${{esc(a.creator)}}</span>
      </div>
      <div class="muted" style="font-size:0.78rem;margin-top:2px">${{a.plays.toLocaleString()}} plays &bull; ${{a.unique}} tracks${{ART_META[a.creator]?.genre ? ` &bull; ${{esc(ART_META[a.creator].genre)}}` : ""}}</div>
      <div class="muted clamp-2" style="font-size:0.78rem;margin-top:4px">${{esc(ART_META[a.creator]?.wiki_bio || a.derived_bio || "")}}</div>
    </button>`).join("")}}</div>` : "") +
    (rest.length ? `<div class="grid-3">${{rest.map((a, i) => `
      <button class="mini-row" onclick="openModal('artist','${{a.creator.replace(/'/g,"\\'")}}')">
        <div style="width:62px;flex-shrink:0">${{sleeve(a.creator,"",a,"artist",true,false,"a:"+a.creator)}}</div>
        <div style="min-width:0;flex:1">
          <div class="truncate" style="font-weight:700;font-size:0.9rem"><span class="rank-num">${{startRank+i}}.</span> ${{esc(a.creator)}}</div>
          <div style="color:var(--blue-light);font-weight:600;font-size:0.79rem">${{a.plays.toLocaleString()}} plays &bull; ${{a.unique}} tracks</div>
          <div class="muted truncate" style="font-size:0.74rem">${{esc(ART_META[a.creator]?.genre || (a.wall_hours!=null ? `~${{a.wall_hours}}h` : ""))}}</div>
        </div>
      </button>`).join("")}}</div>` : `<div class="muted">No matching artists.</div>`) +
    (all.length > 12 ? `<div class="more-row">
      ${{limArt < all.length ? `<button class="pill" onclick="limArt=Math.min(${{all.length}}, limArt+13);renderArtistsList();hydrateMusicCovers()">Show more (${{all.length - limArt}} left)</button>` : ""}}
      ${{limArt > 12 ? `<button class="pill" onclick="limArt=12;renderArtistsList()">Show less</button>` : ""}}
    </div>` : "");
}}

function renderSongsList() {{
  const el = document.getElementById("songs-list");
  if (!el) return;
  const {{ ytm }} = activeData();
  const q = qSong.trim().toLowerCase();
  const all = (ytm.top_items || []).filter(s => !q || s.title.toLowerCase().includes(q) || (s.creator||"").toLowerCase().includes(q));
  const shown = all.slice(0, limSong);
  el.innerHTML = (shown.length ? `<div class="grid-4">${{shown.map((s, i) => {{
    const sk = "s:" + (s.creator || "") + "::" + s.title;
    return `<div style="min-width:0">
      ${{sleeve(s.title, s.creator, s, "song", true, false, sk)}}
      <div style="display:flex;align-items:baseline;gap:5px;margin-top:6px">
        <span class="rank-num" style="font-size:0.78rem">${{i+1}}.</span>
        <span class="truncate" style="font-weight:700;font-size:0.86rem">${{esc(s.title)}}</span>
      </div>
      <div class="muted truncate" style="font-size:0.75rem">${{esc(s.creator)}} &bull; ${{s.plays}}d</div>
      ${{musicLinks(s.creator, s.title)}}
    </div>`;
  }}).join("")}}</div>` : `<div class="muted">No matching songs.</div>`) +
    (all.length > 12 ? `<div class="more-row">
      ${{limSong < all.length ? `<button class="pill" onclick="limSong=Math.min(${{all.length}}, limSong+13);renderSongsList();hydrateMusicCovers()">Show more (${{all.length - limSong}} left)</button>` : ""}}
      ${{limSong > 12 ? `<button class="pill" onclick="limSong=12;renderSongsList()">Show less</button>` : ""}}
    </div>` : "");
}}

function renderChannelsList() {{
  const el = document.getElementById("channels-list");
  if (!el) return;
  const {{ yt }} = activeData();
  const q = qCh.trim().toLowerCase();
  const all = (yt.top_creators || []).filter(c => !q || c.creator.toLowerCase().includes(q));
  const shown = all.slice(0, limCh);
  const top6 = q ? [] : shown.slice(0, 6);
  const rest = q ? shown : shown.slice(6);
  const startRank = q ? 1 : 7;
  el.innerHTML = (top6.length ? `<div class="grid-3" style="margin-bottom:16px">${{top6.map((c, i) => {{
    const av = lookupAvatar(c);
    return `<button class="card-btn" onclick="openModal('channel','${{c.creator.replace(/'/g,"\\'")}}')">
      ${{sleeve(c.creator, "", c, "channel", false, false)}}
      <div class="ch-head">
        ${{av ? `<img class="ch-logo" src="${{esc(av)}}" alt="" onerror="this.remove()" />` : ""}}
        <span class="rank-num">${{i+1}}.</span>
        <span style="font-weight:700;font-size:0.96rem;line-height:1.25;flex:1;min-width:0">${{esc(c.creator)}}</span>
      </div>
      <div class="muted" style="font-size:0.77rem;margin-top:4px">${{c.plays.toLocaleString()}} plays &bull; ~${{c.wall_hours ?? 0}}h &bull; ${{c.unique}} videos</div>
      <div class="muted clamp-2" style="font-size:0.79rem;margin-top:4px">${{esc(c.derived_bio || "")}}</div>
    </button>`;
  }}).join("")}}</div>` : "") +
    (rest.length ? `<div class="grid-3">${{rest.map((c, i) => {{
      const av = lookupAvatar(c);
      return `<button class="mini-row" onclick="openModal('channel','${{c.creator.replace(/'/g,"\\'")}}')">
        <div style="width:102px;flex-shrink:0">${{sleeve(c.creator, "", c, "channel", false, false)}}</div>
        <div style="min-width:0;flex:1">
          <div style="display:flex;align-items:center;gap:6px;min-width:0">
            ${{av ? `<img class="ch-logo" style="width:20px;height:20px" src="${{esc(av)}}" alt="" onerror="this.remove()" />` : ""}}
            <span class="rank-num" style="font-size:0.8rem">${{startRank+i}}.</span>
            <span class="truncate" style="font-weight:700;font-size:0.88rem">${{esc(c.creator)}}</span>
          </div>
          <div style="color:var(--blue-light);font-weight:600;font-size:0.77rem;margin-top:2px">${{c.plays.toLocaleString()}} plays &bull; ~${{c.wall_hours ?? 0}}h</div>
          <div class="muted clamp-2" style="font-size:0.73rem;margin-top:2px">${{esc(c.derived_bio || "")}}</div>
        </div>
      </button>`;
    }}).join("")}}</div>` : `<div class="muted">No matching channels.</div>`) +
    (all.length > 12 ? `<div class="more-row">
      ${{limCh < all.length ? `<button class="pill" onclick="limCh=Math.min(${{all.length}}, limCh+13);renderChannelsList()">Show more (${{all.length - limCh}} left)</button>` : ""}}
      ${{limCh > 12 ? `<button class="pill" onclick="limCh=12;renderChannelsList()">Show less</button>` : ""}}
    </div>` : "");
}}

function renderQuizOnly() {{
  const el = document.getElementById("quiz-panel");
  if (!el) return;
  const sc = Object.entries(quizAns).filter(([k, v]) => quizItems[k]?.ans === v).length;
  el.innerHTML = `<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;margin-bottom:14px">
    <div>
      <h2 class="display" style="font-size:1.55rem;margin:0">Trivia</h2>
      <div class="muted" style="font-size:0.8rem">Questions pull from your videos, tracks, and listening habits (${{quizPool.length}} in pool).</div>
    </div>
    <div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center">
      <span class="pill">Score: ${{sc}} / ${{quizItems.length}}</span>
      <button class="pill" onclick="retryQuizRound()">Try again</button>
      <button class="pill active" onclick="newQuizRound()">New round</button>
    </div>
  </div>
  <div class="grid-2">${{quizItems.map((q, qi) => `<div style="background:var(--card-2);border:1px solid var(--border);border-radius:14px;padding:14px;min-width:0">
    <div style="font-weight:700;font-size:0.88rem;margin-bottom:10px">${{qi+1}}. ${{esc(q.q)}}</div>
    ${{q.opts.map((o, oi) => {{
      const p = quizAns[qi];
      const bg = p === undefined ? "rgba(148,192,240,0.05)" : (oi === q.ans ? "rgba(59,154,225,0.28)" : (oi === p ? "rgba(210,95,95,0.28)" : "rgba(148,192,240,0.02)"));
      return `<button ${{p !== undefined ? 'disabled' : ''}} onclick="quizAns[${{qi}}]=${{oi}};renderQuizOnly()" style="display:block;width:100%;text-align:left;margin:5px 0;padding:8px 10px;border-radius:9px;border:1px solid var(--border);background:${{bg}};color:var(--ink);font-size:0.8rem;cursor:pointer" class="truncate">${{esc(o)}}</button>`;
    }}).join("")}}</div>`).join("")}}</div>`;
}}

function render() {{
  const {{ base, yt, ytm, da, topics, niches, notInto, blurb, spanLabel }} = activeData();
  const yrs = availableYears();

  document.getElementById("sbars").innerHTML = CHAPS.map((c, i) => `<button class="sbar ${{i===idx?'active':(i<idx?'done':'')}}" onclick="idx=${{i}};render()" title="${{c}}" aria-label="${{c}}"></button>`).join("");
  document.getElementById("cpills").innerHTML = CHAPS.map((c, i) => `<button class="pill ${{i===idx?'active':''}}" onclick="idx=${{i}};render()">${{c}}</button>`).join("");
  const sb = document.getElementById("shorts-btn");
  sb.className = `pill ${{noShorts?'shorts-on':''}}`;
  sb.textContent = noShorts ? "No Shorts: ON" : "No Shorts: OFF";

  document.getElementById("yr-pills").innerHTML =
    `<span class="muted" style="font-size:0.78rem;margin-right:4px">Year:</span>` +
    `<button class="pill ${{selYear==='all'?'yr-active':''}}" onclick="selYear='all';resetQuiz();render()">All years</button>` +
    yrs.map(y => `<button class="pill ${{selYear===y?'yr-active':''}}" onclick="selYear='${{y}}';resetQuiz();render()">${{y}}</button>`).join("");

  document.getElementById("hidden-note").innerHTML = HIDDEN_CHANNELS.size
    ? `${{HIDDEN_CHANNELS.size}} hidden &middot; <button class="pill" style="padding:3px 9px;font-size:0.74rem" onclick="unhideAll()">Restore</button>`
    : "";

  const st = document.getElementById("stage");
  const topA = ytm.top_creators?.[0] || {{creator:"No music data",plays:0}};
  const topC = yt.top_creators?.[0] || {{creator:"No video data",plays:0}};
  const totHrs = Math.round((yt.content_1x_hours || 0) + (ytm.wall_hours || 0));

  if (idx === 0) {{
    st.innerHTML = `<div class="panel">
      <div class="hero-grid">
        <div>
          <div class="muted" style="font-size:0.84rem;font-weight:600;margin-bottom:8px">${{esc(spanLabel)}}</div>
          <h1 class="display" style="font-size:clamp(2rem,4.4vw,3.15rem);margin:0 0 14px">
            ~${{totHrs.toLocaleString()}} hours across YouTube and Music
          </h1>
          <p class="muted" style="font-size:0.95rem;max-width:560px;margin:0 0 16px">${{esc(blurb)}}</p>
          ${{topics.length ? `<div style="display:flex;flex-wrap:wrap;gap:8px">
            ${{topics.slice(0,4).map(t => `<button class="topic-chip" style="cursor:pointer" onclick="idx=3;render()">${{esc(t.name)}} <span style="opacity:.75">${{t.share_pct}}%</span></button>`).join("")}}
          </div>` : ""}}
        </div>
        <div style="display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:16px;align-items:start">
          <div class="vinyl-link" style="cursor:pointer;min-width:0" onclick="openModal('artist','${{topA.creator.replace(/'/g,"\\'")}}')">
            <div class="vinyl-stage"><div class="vinyl-disc"></div>${{sleeve(topA.creator,"",topA,"artist",true,false,"a:"+topA.creator)}}</div>
            <div class="truncate" style="font-weight:700;font-size:0.88rem">${{esc(topA.creator)}}</div>
            <div class="muted" style="font-size:0.75rem">Top artist</div>
          </div>
          <div style="cursor:pointer;min-width:0" onclick="openModal('channel','${{topC.creator.replace(/'/g,"\\'")}}')">
            <div style="margin-bottom:10px">${{sleeve(topC.creator,"",topC,"channel",true,false)}}</div>
            <div class="truncate" style="font-weight:700;font-size:0.88rem">${{esc(topC.creator)}}</div>
            <div class="muted" style="font-size:0.75rem">Top channel</div>
          </div>
        </div>
      </div>
      <div class="stat-strip">
        <div class="stat-box">
          <div class="stat-label">Average per active day</div>
          <div class="stat-val" style="color:var(--blue-light)">${{da.combined_hours_per_active_day ?? 0}}h</div>
          <div class="stat-sub">${{da.combined_content_1x_hours_per_active_day ?? 0}}h at 1x speed</div>
        </div>
        <div class="stat-box">
          <div class="stat-label">YouTube (${{noShorts?'no Shorts':'all'}})</div>
          <div class="stat-val" style="color:var(--ice)">${{yt.wall_hours}}h</div>
          <div class="stat-sub">${{yt.avg_wall_hours_per_active_day||0}}h/day &bull; ${{yt.total_plays.toLocaleString()}} videos</div>
        </div>
        <div class="stat-box">
          <div class="stat-label">YouTube Music</div>
          <div class="stat-val">${{ytm.wall_hours}}h</div>
          <div class="stat-sub">${{ytm.avg_wall_hours_per_active_day||0}}h/day &bull; ${{ytm.total_plays.toLocaleString()}} plays</div>
        </div>
        <div class="stat-box">
          <div class="stat-label">Saved by &gt;1x speed</div>
          <div class="stat-val" style="color:var(--blue)">+${{yt.hours_saved}}h</div>
          <div class="stat-sub">Busiest around ${{esc(da.peak_hour_label||'—')}}</div>
        </div>
      </div>
    </div>`;
  }} else if (idx === 1) {{
    st.innerHTML = `<div class="panel">
      <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;margin-bottom:18px">
        <h2 class="display" style="font-size:1.65rem;margin:0">Top bands &amp; artists (${{esc(spanLabel)}})</h2>
        <input id="q-art" class="search-inp" value="${{esc(qArt)}}" placeholder="Search artists..." />
      </div>
      <div id="artists-list"></div>
    </div>
    <div class="panel">
      <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;margin-bottom:16px">
        <h3 class="display" style="font-size:1.4rem;margin:0">Most played songs</h3>
        <input id="q-song" class="search-inp" value="${{esc(qSong)}}" placeholder="Search songs..." />
      </div>
      <div id="songs-list"></div>
    </div>`;
    renderArtistsList();
    renderSongsList();
    document.getElementById("q-art").addEventListener("input", e => {{ qArt = e.target.value; renderArtistsList(); hydrateMusicCovers(); }});
    document.getElementById("q-song").addEventListener("input", e => {{ qSong = e.target.value; renderSongsList(); hydrateMusicCovers(); }});
  }} else if (idx === 2) {{
    st.innerHTML = `<div class="panel">
      <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;margin-bottom:6px">
        <h2 class="display" style="font-size:1.65rem;margin:0">${{noShorts?'Top YouTube channels (no Shorts)':'All YouTube channels'}} (${{esc(spanLabel)}})</h2>
        <input id="q-ch" class="search-inp" value="${{esc(qCh)}}" placeholder="Search channels..." />
      </div>
      <div class="muted" style="font-size:0.83rem;margin-bottom:16px">Click any channel to see its top videos, yearly breakdown, and links.</div>
      <div id="channels-list"></div>
    </div>`;
    renderChannelsList();
    document.getElementById("q-ch").addEventListener("input", e => {{ qCh = e.target.value; renderChannelsList(); }});
  }} else if (idx === 3) {{
    const hrs = Array.from({{length:24}}, (_, h) => [yt.hourly_plays?.[h]||0, ytm.hourly_plays?.[h]||0]);
    const maxH = Math.max(1, ...hrs.map(x => x[0]+x[1]));
    const [curYt, curYtm] = hrs[selHr];
    const eras = [...(yt.micro_eras||[]), ...(ytm.micro_eras||[])].sort((a,b)=>b.start.localeCompare(a.start)).slice(0,9);
    const maxTopicH = Math.max(1, ...topics.map(t => t.wall_hours || 0));
    st.innerHTML = `<div class="panel">
      <h2 class="display" style="font-size:1.6rem;margin:0 0 14px">What you're into (${{esc(spanLabel)}})</h2>
      ${{topics.length ? `<div class="grid-2">${{topics.map(t => `
        <div style="background:var(--card-2);border:1px solid var(--border);border-radius:14px;padding:15px 16px;min-width:0">
          <div style="display:flex;justify-content:space-between;align-items:baseline;gap:8px">
            <div style="font-weight:700;font-size:0.98rem">${{esc(t.name)}}</div>
            <span style="color:var(--blue-light);font-weight:700;font-size:0.8rem;flex-shrink:0">${{t.share_pct}}% &bull; ~${{t.wall_hours}}h</span>
          </div>
          <div style="height:6px;background:rgba(148,192,240,0.1);border-radius:99px;overflow:hidden;margin:8px 0 10px">
            <div style="height:100%;width:${{Math.max(4, Math.round((t.wall_hours||0)/maxTopicH*100))}}%;background:var(--blue)"></div>
          </div>
          <div style="font-size:0.82rem;margin-bottom:8px">${{esc(t.summary)}}</div>
          ${{t.subtopics?.length ? `<div style="display:flex;flex-wrap:wrap;gap:5px;margin-bottom:8px">${{t.subtopics.map(sw => `<span class="sub-chip">${{esc(sw)}}</span>`).join("")}}</div>` : ""}}
          ${{t.sample_titles?.length ? `<div style="display:flex;flex-direction:column;gap:4px">
            ${{t.sample_titles.slice(0,2).map(s => `<div class="muted truncate" style="font-size:0.75rem">&ldquo;${{esc(s.title)}}&rdquo;</div>`).join("")}}
          </div>` : ""}}
        </div>`).join("")}}</div>` : `<div class="muted">Not enough non-Short videos in ${{esc(spanLabel)}} to group into topics.</div>`}}
    </div>
    ${{niches.length ? `<div class="panel">
      <h3 class="display" style="font-size:1.35rem;margin:0 0 6px">Smaller &amp; niche interests</h3>
      <div class="muted" style="font-size:0.8rem;margin-bottom:14px">More specific pockets inside your ${{esc(spanLabel)}} watch history.</div>
      <div class="grid-3">${{niches.map(n => `<div style="background:var(--card-2);border:1px solid var(--border);border-radius:14px;padding:13px 15px;min-width:0">
        <div style="display:flex;justify-content:space-between;align-items:baseline;gap:8px">
          <div style="font-weight:700;font-size:0.92rem">${{esc(n.name)}}</div>
          <span style="color:var(--ice);font-weight:700;font-size:0.76rem;flex-shrink:0">~${{n.wall_hours}}h</span>
        </div>
        <div class="muted" style="font-size:0.77rem;margin:4px 0 6px">${{n.plays}} plays${{n.top_channels?.length ? ` &bull; ${{esc(n.top_channels.slice(0,2).join(", "))}}` : ""}}</div>
        ${{n.sample_title ? `<div class="muted truncate" style="font-size:0.74rem">&ldquo;${{esc(n.sample_title)}}&rdquo;</div>` : ""}}
      </div>`).join("")}}</div>
    </div>` : ""}}
    ${{notInto.length ? `<div class="panel">
      <h3 class="display" style="font-size:1.35rem;margin:0 0 6px">What you're not into</h3>
      <div class="muted" style="font-size:0.8rem;margin-bottom:14px">Mainstream categories with under 0.5% of your non-Short plays in ${{esc(spanLabel)}}.</div>
      <div style="display:flex;flex-wrap:wrap;gap:8px">${{notInto.map(x => `<span class="sub-chip" style="padding:6px 12px;font-size:0.79rem;color:var(--ink)">${{esc(x.name)}} <span class="muted">(${{x.share_pct}}%)</span></span>`).join("")}}</div>
    </div>` : ""}}
    <div class="panel">
      <h3 class="display" style="font-size:1.4rem;margin:0 0 14px">Daily rhythm (${{esc(spanLabel)}})</h3>
      <div class="stat-strip" style="margin-top:0;padding-top:0;border-top:none;margin-bottom:18px">
        <div class="stat-box"><div class="stat-label">Combined / active day</div><div class="stat-val" style="color:var(--blue-light)">${{da.combined_hours_per_active_day||0}}h</div><div class="stat-sub">${{da.combined_hours_per_calendar_day||0}}h / calendar day</div></div>
        <div class="stat-box"><div class="stat-label">YouTube / active day</div><div class="stat-val" style="color:var(--ice)">${{da.youtube_wall_hours_per_active_day||0}}h</div><div class="stat-sub">${{da.youtube_content_1x_hours_per_active_day||0}}h at 1x speed</div></div>
        <div class="stat-box"><div class="stat-label">YT Music / active day</div><div class="stat-val">${{da.youtube_music_hours_per_active_day||0}}h</div><div class="stat-sub">${{ytm.active_days||0}} active music days</div></div>
        <div class="stat-box"><div class="stat-label">Busiest hour</div><div class="stat-val" style="color:var(--blue)">${{esc(da.peak_hour_label||'—')}}</div><div class="stat-sub">Combined plays</div></div>
      </div>
      <div class="muted" style="font-size:0.79rem;margin-bottom:8px">Click an hour to compare YouTube (ice) and YT Music (blue).</div>
      <div style="display:grid;grid-template-columns:repeat(24,1fr);gap:4px;height:122px;align-items:end;margin-bottom:10px">
        ${{hrs.map(([yv,mv], h) => {{
          const tot = Math.max(8, Math.round((yv+mv)/maxH*100));
          const yp = Math.round(yv/Math.max(1,yv+mv)*100);
          return `<div onclick="selHr=${{h}};render()" style="height:100%;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;cursor:pointer">
            <div style="width:100%;height:${{tot}}%;border-radius:4px 4px 0 0;overflow:hidden;outline:${{selHr===h?'2px solid var(--ink)':'none'}}">
              <div style="height:${{100-yp}}%;background:var(--blue)"></div><div style="height:${{yp}}%;background:var(--ice)"></div>
            </div><span style="font-size:0.65rem;color:${{selHr===h?'var(--ink)':'var(--muted)'}};margin-top:4px">${{h}}</span></div>`;
        }}).join("")}}
      </div>
      <div style="background:var(--card-2);border:1px solid var(--border);border-radius:12px;padding:10px 14px;font-size:0.84rem;display:flex;flex-wrap:wrap;justify-content:space-between;gap:8px">
        <b>${{String(selHr).padStart(2,'0')}}:00–${{String((selHr+1)%24).padStart(2,'0')}}:00</b>
        <span><b style="color:var(--ice)">YouTube: ${{curYt.toLocaleString()}}</b> &bull; <b style="color:var(--blue-light)">YT Music: ${{curYtm.toLocaleString()}}</b></span>
      </div>
    </div>
    ${{eras.length ? `<div class="panel">
      <h3 class="display" style="font-size:1.3rem;margin:0 0 6px">Short phases</h3>
      <div class="muted" style="font-size:0.8rem;margin-bottom:12px">Creators or bands where most plays happened inside a single month.</div>
      <div class="grid-3">${{eras.map(e => `<div style="background:var(--card-2);border:1px solid var(--border);border-radius:14px;padding:12px 14px">
        <div style="font-size:0.74rem;color:var(--blue-light);font-weight:700">${{esc(e.start)}} to ${{esc(e.end)}}</div>
        <div style="font-weight:700;font-size:0.94rem;margin:4px 0">${{esc(e.creator)}}</div>
        <div class="muted" style="font-size:0.78rem">${{e.burst_plays}} of ${{e.total_plays}} plays (${{e.concentration}}%)</div></div>`).join("")}}</div>
    </div>` : ""}}`;
  }} else if (idx === 4) {{
    const ytM = Object.fromEntries((yt.monthly_champions||[]).map(x=>[x.month,x]));
    const ytmM = Object.fromEntries((ytm.monthly_champions||[]).map(x=>[x.month,x]));
    const allMos = Array.from(new Set([...Object.keys(ytM),...Object.keys(ytmM)])).sort().reverse();
    const shownMos = allMos.slice(0, limMos);
    st.innerHTML = `<div class="panel">
      <h2 class="display" style="font-size:1.65rem;margin:0 0 16px">Month by month (${{esc(spanLabel)}})</h2>
      <div class="grid-4">${{shownMos.map(ym => {{
        const a = ytmM[ym], c = ytM[ym];
        const heroName = a?.top_creator && a.top_creator !== "—" ? a.top_creator : (c?.top_creator || "—");
        const heroObj = a?.top_creator && a.top_creator !== "—" ? a : (c || {{}});
        const kind = a?.top_creator && a.top_creator !== "—" ? "artist" : "channel";
        return `<div style="background:var(--card-2);border:1px solid var(--border);border-radius:14px;padding:10px;min-width:0">
          <div style="display:flex;justify-content:space-between;font-size:0.76rem;margin-bottom:6px"><b style="color:var(--blue-light)">${{esc(ym)}}</b><span class="muted">${{(a?.plays||0)+(c?.plays||0)}} plays</span></div>
          ${{sleeve(heroName, "", heroObj, kind, true, false, kind==="artist"?"a:"+heroName:"")}}
          <div class="truncate" style="font-weight:700;font-size:0.8rem;margin-top:6px">${{esc(heroName)}}</div>
          <div class="truncate muted" style="font-size:0.73rem">YT: <b style="color:var(--ink)">${{esc(c?.top_creator || "—")}}</b></div>
        </div>`;
      }}).join("")}}</div>
      ${{allMos.length > 18 ? `<div class="more-row">
        ${{limMos < allMos.length ? `<button class="pill" onclick="limMos=${{allMos.length}};render()">Show all ${{allMos.length}} months</button>` : `<button class="pill" onclick="limMos=18;render()">Show less</button>`}}
      </div>` : ""}}
    </div>`;
  }} else {{
    ensureQuiz();
    const deepCuts = [];
    if (yt.peak_days?.[0]) deepCuts.push(["Biggest YouTube day", `${{yt.peak_days[0].date}} (${{yt.peak_days[0].plays}} plays)`]);
    if (ytm.peak_days?.[0]) deepCuts.push(["Biggest music day", `${{ytm.peak_days[0].date}} (${{ytm.peak_days[0].plays}} tracks)`]);
    const topWiped = base.shorts_impact?.shorts_heavy_channels_filtered?.[0];
    if (topWiped) deepCuts.push(["Shorts channel filtered", `${{topWiped.channel}} (${{topWiped.shorts_pct}}% Shorts)`]);
    if (base.youtube_music?.top_replay_ratios?.[0]) deepCuts.push(["Most replayed artist", `${{base.youtube_music.top_replay_ratios[0].creator}} (${{base.youtube_music.top_replay_ratios[0].ratio}}x avg)`]);
    deepCuts.push(["Average per active day", `~${{da.combined_hours_per_active_day||0}}h`]);
    if (yt.longest_streak_days) deepCuts.push(["Longest YouTube streak", `${{yt.longest_streak_days}} days`]);

    st.innerHTML = `<div class="panel" id="quiz-panel"></div>
    <div class="panel">
      <div style="font-size:0.84rem;font-weight:700;color:var(--muted);margin-bottom:10px">Quick facts (${{esc(spanLabel)}})</div>
      <div class="grid-3">${{deepCuts.map(([lbl, val]) => `<div style="background:var(--card-2);border:1px solid var(--border);border-radius:12px;padding:10px 12px;min-width:0">
        <div class="muted" style="font-size:0.74rem">${{esc(lbl)}}</div>
        <div class="truncate" style="font-weight:700;font-size:0.86rem;margin-top:2px">${{esc(val)}}</div>
      </div>`).join("")}}</div>
    </div>
    <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;background:var(--card);border:1px solid var(--border);border-radius:16px;padding:12px 18px;margin-bottom:16px">
      <span style="font-size:0.86rem;font-weight:600">Download 1080&times;1350 PNG share cards (${{esc(spanLabel)}})</span>
      <div style="display:flex;flex-wrap:wrap;gap:8px">
        <button class="pill active" onclick="downloadPng('music')">Download Music PNG</button>
        <button class="pill shorts-on" onclick="downloadPng('youtube')">Download YouTube PNG</button>
      </div>
    </div>
    <div class="share-grid">
      <div class="share-card" style="background:linear-gradient(155deg,#133658 0%,#0b1a2e 100%);color:var(--ink)">
        <div style="display:flex;justify-content:space-between;gap:14px;align-items:flex-start;min-width:0">
          <div style="min-width:0">
            <div style="font-size:0.78rem;font-weight:700;color:var(--blue-light)">YouTube Music recap</div>
            <div class="display" style="font-size:2.1rem;margin-top:4px">${{esc(spanLabel)}}</div>
          </div>
          <div style="width:92px;flex-shrink:0">${{sleeve(topA.creator, "", topA, "artist", true, false, "a:"+topA.creator)}}</div>
        </div>
        <div class="share-cols" style="border-top:1px solid var(--border-strong);padding-top:12px">
          <div><div style="font-size:0.74rem;font-weight:700;color:var(--muted);margin-bottom:6px">Top artists</div>${{ytm.top_creators.slice(0,5).map((a,i)=>`<div class="truncate" style="font-weight:700;font-size:0.86rem">${{i+1}}. ${{esc(a.creator)}}</div>`).join("")}}</div>
          <div><div style="font-size:0.74rem;font-weight:700;color:var(--muted);margin-bottom:6px">Top tracks</div>${{ytm.top_items.slice(0,5).map((s,i)=>`<div class="truncate" style="font-weight:700;font-size:0.86rem">${{i+1}}. ${{esc(s.title)}}</div>`).join("")}}</div>
        </div>
        <div style="border-top:1px solid var(--border-strong);padding-top:12px;display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-end;gap:8px">
          <div><div style="font-size:0.74rem;font-weight:700;color:var(--muted)">Listening time</div><div class="display" style="font-size:1.85rem">${{Math.round((ytm.wall_hours||0)*60).toLocaleString()}} min</div></div>
          <div class="muted" style="font-weight:700;font-size:0.82rem">~${{ytm.avg_wall_hours_per_active_day||0}}h/day &bull; ${{ytm.total_plays.toLocaleString()}} plays</div>
        </div>
      </div>
      <div class="share-card" style="background:var(--card);color:var(--ink);border-top:4px solid var(--ice)">
        <div style="display:flex;justify-content:space-between;gap:14px;align-items:flex-start;min-width:0">
          <div style="min-width:0">
            <div style="font-size:0.78rem;font-weight:700;color:var(--ice)">YouTube ${{noShorts?'(no Shorts)':'(all videos)'}}</div>
            <div class="display" style="font-size:2.1rem;margin-top:4px">${{esc(spanLabel)}}</div>
          </div>
          <div style="width:120px;flex-shrink:0">${{sleeve(topC.creator, "", topC, "channel", false, false)}}</div>
        </div>
        <div class="share-cols" style="border-top:1px solid var(--border);padding-top:12px">
          <div><div style="font-size:0.74rem;font-weight:700;color:var(--muted);margin-bottom:6px">Top channels</div>${{yt.top_creators.slice(0,5).map((c,i)=>`<div class="truncate" style="font-weight:700;font-size:0.86rem">${{i+1}}. ${{esc(c.creator)}}</div>`).join("")}}</div>
          <div><div style="font-size:0.74rem;font-weight:700;color:var(--muted);margin-bottom:6px">${{topics.length?'Top topics':'More channels'}}</div>${{(topics.length ? topics.slice(0,5).map((t,i)=>`<div class="truncate" style="font-weight:700;font-size:0.86rem">${{i+1}}. ${{esc(t.name)}}</div>`) : yt.top_creators.slice(5,10).map((c,i)=>`<div class="truncate" style="font-weight:700;font-size:0.86rem">${{i+6}}. ${{esc(c.creator)}}</div>`)).join("")}}</div>
        </div>
        <div style="border-top:1px solid var(--border);padding-top:12px;display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-end;gap:8px">
          <div><div style="font-size:0.74rem;font-weight:700;color:var(--muted)">1x video hours</div><div class="display" style="font-size:1.85rem">${{yt.content_1x_hours}} hrs</div></div>
          <div class="muted" style="font-weight:700;font-size:0.82rem">~${{yt.avg_wall_hours_per_active_day||0}}h/day &bull; +${{yt.hours_saved}}h saved</div>
        </div>
      </div>
    </div>`;
    renderQuizOnly();
  }}
  hydrateMusicCovers();
}}
window.addEventListener("keydown", e => {{
  if (e.target.tagName === "INPUT") return;
  if (e.key === "ArrowRight") {{ idx = (idx + 1) % 6; render(); }}
  if (e.key === "ArrowLeft") {{ idx = (idx + 5) % 6; render(); }}
  if (e.key === "Escape") document.getElementById("modal").style.display = "none";
}});
render();
</script>
</body>
</html>"""
