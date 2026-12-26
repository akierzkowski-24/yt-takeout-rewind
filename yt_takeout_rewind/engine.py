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

__version__ = "0.7.0"
SUPPORTED_LANGS = ("en", "pl", "de", "es", "fr")

MD_I18N: dict[str, dict[str, str]] = {
    "en": {
        "title": "YouTube Rewind & YouTube Music Recap",
        "span": "Span",
        "mode": "YouTube Filter Mode",
        "mode_ns": "Long-Form Only (Shorts Excluded)",
        "mode_all": "All Videos (Shorts Included)",
        "speeds": "Playback Speeds Modeled",
        "events": "Total Events",
        "sources": "Sources Merged",
        "paused": "Watch-History Paused/Gap Years Detected",
        "daily_h": "Daily Averages (Hours / Day)",
        "combined": "Combined (YT + YT Music)",
        "active_day": "active day",
        "cal_day": "calendar day",
        "at_1x": "at 1x speed",
        "peak_hour": "Peak Hour",
        "interests_h": "Major Interests & Topics You Follow (Shorts Excluded)",
        "long_run_h": "Long-Running Interests (Multi-Year)",
        "loyalty_h": "Creator Loyalty & Subscriptions",
        "loyalty_lbl": "Creator Loyalty",
        "top10_lbl": "Top 10 Channels Share",
        "from_subs": "From Subscriptions",
        "yt_h": "Part I: Regular YouTube",
        "ytm_h": "Part II: YouTube Music",
        "videos_counted": "Videos Counted",
        "removed": "since deleted/removed",
        "wall_hours": "Wall-Clock Hours",
        "content_1x": "Speed-Adjusted `1x` Content",
        "compressed": "compressed",
        "avg_len": "Average Video Length (Est.)",
        "streak": "Longest Daily Streak",
        "days": "days",
        "yt_period_h": "YouTube Breakdown by",
        "ytm_period_h": "YouTube Music Breakdown by",
        "tracks_played": "Tracks Played",
        "active_days": "Active Days",
        "sync_bursts": "Offline Reconnect Sync Bursts",
        "topic": "Topic",
        "share": "Share",
        "plays": "Plays",
        "wall_h_col": "Wall Hours",
        "top_channels": "Top Channels",
        "interest": "Interest",
        "type": "Type",
        "years_active": "Years Active",
        "peak_year": "Peak Year",
        "year": "Year",
        "rank": "Rank",
        "artist": "Artist",
        "unique_songs": "Unique Songs",
        "binge_h": "Binge Sessions & Rabbit Holes",
        "profile_h": "Content Profile",
        "compare_title": "YouTube & Music Blend",
        "overlap": "Overlap Score",
        "shared_ch": "Shared Channels",
        "shared_ar": "Shared Artists",
        "shared_t": "Shared Topics",
        "unique_to": "Unique to",
        "none": "None",
    },
    "pl": {
        "title": "Podsumowanie YouTube i YouTube Music",
        "span": "Okres",
        "mode": "Tryb filtra YouTube",
        "mode_ns": "Tylko długie formy (bez Shorts)",
        "mode_all": "Wszystkie filmy (ze Shorts)",
        "speeds": "Prędkości odtwarzania",
        "events": "Wszystkie zdarzenia",
        "sources": "Połączone źródła",
        "paused": "Lata z przerwą w historii oglądania",
        "daily_h": "Średnie dzienne (godziny / dzień)",
        "combined": "Łącznie (YT + YT Music)",
        "active_day": "aktywny dzień",
        "cal_day": "dzień kalendarzowy",
        "at_1x": "przy prędkości 1x",
        "peak_hour": "Najaktywniejsza godzina",
        "interests_h": "Główne tematy i zainteresowania (bez Shorts)",
        "long_run_h": "Wieloletnie zainteresowania",
        "loyalty_h": "Lojalność wobec twórców i subskrypcje",
        "loyalty_lbl": "Lojalność wobec twórców",
        "top10_lbl": "Udział Top 10 kanałów",
        "from_subs": "Z subskrypcji",
        "yt_h": "Część I: Zwykły YouTube",
        "ytm_h": "Część II: YouTube Music",
        "videos_counted": "Policzonych filmów",
        "removed": "usuniętych później",
        "wall_hours": "Godziny rzeczywiste",
        "content_1x": "Treść po przeliczeniu na `1x`",
        "compressed": "zaoszczędzono",
        "avg_len": "Średnia długość filmu (szac.)",
        "streak": "Najdłuższa seria dzienna",
        "days": "dni",
        "yt_period_h": "Podział YouTube według",
        "ytm_period_h": "Podział YouTube Music według",
        "tracks_played": "Odtworzone utwory",
        "active_days": "Aktywne dni",
        "sync_bursts": "Serie synchronizacji offline",
        "topic": "Temat",
        "share": "Udział",
        "plays": "Odtworzenia",
        "wall_h_col": "Godziny",
        "top_channels": "Top kanały",
        "interest": "Zainteresowanie",
        "type": "Typ",
        "years_active": "Aktywne lata",
        "peak_year": "Szczytowy rok",
        "year": "Rok",
        "rank": "Miejsce",
        "artist": "Artysta",
        "unique_songs": "Unikalne utwory",
        "binge_h": "Maratony i królicze nory",
        "profile_h": "Profil treści",
        "compare_title": "Porównanie YouTube i Muzyki",
        "overlap": "Wspólna część",
        "shared_ch": "Wspólne kanały",
        "shared_ar": "Wspólni artyści",
        "shared_t": "Wspólne tematy",
        "unique_to": "Wyłącznie u",
        "none": "Brak",
    },
    "de": {
        "title": "YouTube Rewind & YouTube Music Rückblick",
        "span": "Zeitraum",
        "mode": "YouTube-Filtermodus",
        "mode_ns": "Nur Langform (ohne Shorts)",
        "mode_all": "Alle Videos (mit Shorts)",
        "speeds": "Modellierte Wiedergabegeschwindigkeit",
        "events": "Gesamtereignisse",
        "sources": "Zusammengeführte Quellen",
        "paused": "Jahre mit pausiertem Wiedergabeverlauf",
        "daily_h": "Tagesdurchschnitte (Stunden / Tag)",
        "combined": "Kombiniert (YT + YT Music)",
        "active_day": "aktiver Tag",
        "cal_day": "Kalendertag",
        "at_1x": "bei 1x Tempo",
        "peak_hour": "Aktivste Stunde",
        "interests_h": "Hauptinteressen & Themen (ohne Shorts)",
        "long_run_h": "Langjährige Interessen (mehrjährig)",
        "loyalty_h": "Kanaltreue & Abonnements",
        "loyalty_lbl": "Kanaltreue",
        "top10_lbl": "Anteil Top-10-Kanäle",
        "from_subs": "Aus Abonnements",
        "yt_h": "Teil I: Reguläres YouTube",
        "ytm_h": "Teil II: YouTube Music",
        "videos_counted": "Gezählte Videos",
        "removed": "später gelöscht/entfernt",
        "wall_hours": "Echte Stunden",
        "content_1x": "Umgerechnete `1x`-Inhalte",
        "compressed": "gespart",
        "avg_len": "Durchschnittliche Videolänge (gesch.)",
        "streak": "Längste Tagesserie",
        "days": "Tage",
        "yt_period_h": "YouTube-Aufschlüsselung nach",
        "ytm_period_h": "YouTube-Music-Aufschlüsselung nach",
        "tracks_played": "Gespielte Titel",
        "active_days": "Aktive Tage",
        "sync_bursts": "Offline-Synchronisationsschübe",
        "topic": "Thema",
        "share": "Anteil",
        "plays": "Wiedergaben",
        "wall_h_col": "Stunden",
        "top_channels": "Top-Kanäle",
        "interest": "Interesse",
        "type": "Typ",
        "years_active": "Aktive Jahre",
        "peak_year": "Spitzenjahr",
        "year": "Jahr",
        "rank": "Rang",
        "artist": "Künstler",
        "unique_songs": "Einzelne Titel",
        "binge_h": "Binge-Sessions & Themenwechsel",
        "profile_h": "Inhaltsprofil",
        "compare_title": "YouTube- & Musik-Vergleich",
        "overlap": "Übereinstimmung",
        "shared_ch": "Gemeinsame Kanäle",
        "shared_ar": "Gemeinsame Künstler",
        "shared_t": "Gemeinsame Themen",
        "unique_to": "Nur bei",
        "none": "Keine",
    },
    "es": {
        "title": "Resumen de YouTube y YouTube Music",
        "span": "Periodo",
        "mode": "Modo de filtro de YouTube",
        "mode_ns": "Solo formato largo (sin Shorts)",
        "mode_all": "Todos los videos (con Shorts)",
        "speeds": "Velocidades modeladas",
        "events": "Eventos totales",
        "sources": "Fuentes combinadas",
        "paused": "Años con historial en pausa",
        "daily_h": "Promedios diarios (horas / día)",
        "combined": "Combinado (YT + YT Music)",
        "active_day": "día activo",
        "cal_day": "día calendario",
        "at_1x": "a velocidad 1x",
        "peak_hour": "Hora pico",
        "interests_h": "Temas e intereses principales (sin Shorts)",
        "long_run_h": "Intereses sostenidos (varios años)",
        "loyalty_h": "Fidelidad a creadores y suscripciones",
        "loyalty_lbl": "Fidelidad",
        "top10_lbl": "Cuota de los 10 canales principales",
        "from_subs": "Desde suscripciones",
        "yt_h": "Parte I: YouTube regular",
        "ytm_h": "Parte II: YouTube Music",
        "videos_counted": "Videos contados",
        "removed": "eliminados después",
        "wall_hours": "Horas reales",
        "content_1x": "Contenido ajustado a `1x`",
        "compressed": "ahorradas",
        "avg_len": "Duración media de video (est.)",
        "streak": "Racha diaria más larga",
        "days": "días",
        "yt_period_h": "Desglose de YouTube por",
        "ytm_period_h": "Desglose de YouTube Music por",
        "tracks_played": "Canciones reproducidas",
        "active_days": "Días activos",
        "sync_bursts": "Ráfagas de sincronización offline",
        "topic": "Tema",
        "share": "Cuota",
        "plays": "Reproducciones",
        "wall_h_col": "Horas",
        "top_channels": "Canales principales",
        "interest": "Interés",
        "type": "Tipo",
        "years_active": "Años activos",
        "peak_year": "Año pico",
        "year": "Año",
        "rank": "Puesto",
        "artist": "Artista",
        "unique_songs": "Canciones únicas",
        "binge_h": "Sesiones largas y desvíos de tema",
        "profile_h": "Perfil de contenido",
        "compare_title": "Comparación de YouTube y Música",
        "overlap": "Coincidencia",
        "shared_ch": "Canales en común",
        "shared_ar": "Artistas en común",
        "shared_t": "Temas en común",
        "unique_to": "Solo en",
        "none": "Ninguno",
    },
    "fr": {
        "title": "Rétrospective YouTube et YouTube Music",
        "span": "Période",
        "mode": "Mode de filtre YouTube",
        "mode_ns": "Format long uniquement (sans Shorts)",
        "mode_all": "Toutes les vidéos (avec Shorts)",
        "speeds": "Vitesses de lecture modélisées",
        "events": "Événements totaux",
        "sources": "Sources fusionnées",
        "paused": "Années avec historique en pause",
        "daily_h": "Moyennes quotidiennes (heures / jour)",
        "combined": "Combiné (YT + YT Music)",
        "active_day": "jour actif",
        "cal_day": "jour calendaire",
        "at_1x": "à vitesse 1x",
        "peak_hour": "Heure de pointe",
        "interests_h": "Principaux sujets suivis (sans Shorts)",
        "long_run_h": "Intérêts durables (pluriannuels)",
        "loyalty_h": "Fidélité aux créateurs et abonnements",
        "loyalty_lbl": "Fidélité",
        "top10_lbl": "Part du Top 10 des chaînes",
        "from_subs": "Depuis les abonnements",
        "yt_h": "Partie I : YouTube classique",
        "ytm_h": "Partie II : YouTube Music",
        "videos_counted": "Vidéos comptées",
        "removed": "supprimées depuis",
        "wall_hours": "Heures réelles",
        "content_1x": "Contenu ajusté à `1x`",
        "compressed": "gagnées",
        "avg_len": "Durée moyenne d'une vidéo (est.)",
        "streak": "Plus longue série quotidienne",
        "days": "jours",
        "yt_period_h": "Répartition YouTube par",
        "ytm_period_h": "Répartition YouTube Music par",
        "tracks_played": "Titres écoutés",
        "active_days": "Jours actifs",
        "sync_bursts": "Rafales de synchronisation hors ligne",
        "topic": "Sujet",
        "share": "Part",
        "plays": "Lectures",
        "wall_h_col": "Heures",
        "top_channels": "Chaînes principales",
        "interest": "Intérêt",
        "type": "Type",
        "years_active": "Années actives",
        "peak_year": "Année pic",
        "year": "Année",
        "rank": "Rang",
        "artist": "Artiste",
        "unique_songs": "Titres uniques",
        "binge_h": "Sessions longues et changements de sujet",
        "profile_h": "Profil de contenu",
        "compare_title": "Comparaison YouTube et Musique",
        "overlap": "Recoupement",
        "shared_ch": "Chaînes en commun",
        "shared_ar": "Artistes en commun",
        "shared_t": "Sujets en commun",
        "unique_to": "Uniquement chez",
        "none": "Aucun",
    },
}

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
        r"\b(lecture|course|tutorial|crash course|exam|study|studying|university|college|mit|stanford|harvard|degree|notes|guide|how to learn|wykład|matura|egzamin|studia|uczelnia|vorlesung|klausur|studium|lernen|uni)\b",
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
    ("World Politics & Current Affairs", re.compile(
        r"\b(election|elections|parliament|senate|congress|geopolitics|foreign policy|diplomacy|nato|united nations|sanctions|trade war|referendum|summit|protest|current events|international news|political debate|europa|bundestag|sejm|polityka|geopolityka|wybory|kanał zero|simplicissimus)\b",
        re.I,
    )),
    ("Street Interviews & Internet Culture", re.compile(
        r"\b(subwaytakes|kareem rahma|lessons in meme culture|penguinz0|ludwig|internet drama|meme|nyc|hot take)\b",
        re.I,
    )),
    ("Chess & Strategy Games", re.compile(
        r"\b(chess|grandmaster|magnus carlsen|hikaru|gothamchess|stockfish|checkmate|elo|opening theory|civilization|europa universalis|starcraft|age of empires|strategy game)\b",
        re.I,
    )),
    ("Spaceflight & Astronomy", re.compile(
        r"\b(spacex|starship|falcon 9|nasa|james webb|jwst|exoplanet|mars rover|rocket launch|orbital|spaceflight|astronomy|telescope|astrophysics|artemis|blue origin)\b",
        re.I,
    )),
    ("Urbanism & Transit", re.compile(
        r"\b(urbanism|public transit|high.?speed rail|subway|metro|tram|walkable|bike lane|not just bikes|city planning|zoning|housing crisis|car.?centric|bullet train|commuter rail)\b",
        re.I,
    )),
    ("Photography & Filmmaking", re.compile(
        r"\b(photography|cinematography|filmmaking|camera lens|color grading|lighting setup|mirrorless|aperture|shutter speed|davinci resolve|film stock|35mm|director|screenplay)\b",
        re.I,
    )),
    ("Personal Finance & Investing", re.compile(
        r"\b(index fund|etf|dividend|compound interest|roth ira|401k|budgeting|net worth|real estate|mortgage|emergency fund|asset allocation|boglehead|fire movement|passive income)\b",
        re.I,
    )),
    ("Culinary Technique & Food Science", re.compile(
        r"\b(food science|maillard|fermentation|emulsion|knife skills|cast iron|sous vide|braising|umami|flavor pairing|ethnographic|kenji|adam ragusea|baking science|broth)\b",
        re.I,
    )),
    ("Motorsport & F1", re.compile(
        r"\b(formula 1|\bf1\b|grand prix|verstappen|hamilton|leclerc|ferrari|mclaren|red bull racing|motorsport|motogp|rally|wrc|indycar|le mans|endurance racing)\b",
        re.I,
    )),
    ("Retro Tech & Restoration", re.compile(
        r"\b(retro tech|restoration|crt|vhs|game boy|floppy disk|vintage computer|old mac|commodore|amiga|cassette|analog synth|recap|soldering|restored|restoring)\b",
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
    ("ASMR & Mukbang", re.compile(r"\b(asmr|mukbang|whispering|tapping|eating sounds|binge eating|food challenge|tingles)\b", re.I)),
    ("Crypto & Day Trading", re.compile(r"\b(day trading|forex|options trading|altcoin|memecoin|shitcoin|pump and dump|technical analysis|candlestick|leverage trading|airdrop)\b", re.I)),
    ("Travel Vlogs", re.compile(r"\b(travel vlog|backpacking|solo travel|airbnbs?|hotel tour|van life|digital nomad|trip report|resort review)\b", re.I)),
    ("Board Games & Tabletop", re.compile(r"\b(board game|tabletop|dungeons and dragons|d&d|dnd|warhammer|magic the gathering|mtg|catan|kickstarter game|deckbuilder)\b", re.I)),
]

_ORGANIC_NICHE_SKIP = STOPWORDS | {
    "guide", "review", "reviews", "explained", "story", "stories", "watch", "worst", "build",
    "building", "true", "history", "news", "music", "song", "songs", "game", "games", "gaming",
    "channel", "podcast", "interview", "reaction", "reacts", "analysis", "breakdown", "deep",
    "dive", "highlights", "documentary", "essay", "update", "updates", "series", "tier", "list",
    "ranked", "ranking", "tips", "tricks", "mistake", "mistakes", "truth", "secret", "secrets",
    "problem", "problems", "stop", "start", "tested", "testing", "worth", "buying", "hour", "hours",
    "minute", "minutes", "week", "weeks", "month", "months", "today", "tomorrow", "night", "morning",
    "talk", "talks", "show", "stream", "clips", "clip", "highlight", "trailer", "teaser", "behind",
    "scenes", "questions", "answers", "facts", "fact", "reasons", "reason", "things", "stuff",
    "actually", "literally", "totally", "insane", "crazy", "huge", "massive", "simple", "easy",
    "hard", "fast", "slow", "good", "better", "great", "amazing", "wrong", "right", "free", "paid",
    "money", "cost", "price", "cheap", "expensive", "modern", "future", "past", "learn", "learning",
    "work", "works", "working", "using", "used", "take", "takes", "took", "give", "gave", "help",
    "helps", "changed", "change", "changes", "become", "became", "turn", "turns", "turned", "happened",
    "happens", "went", "gone", "come", "comes", "came", "find", "found", "keep", "keeps", "kept",
    "need", "needs", "want", "wants", "try", "tried", "trying", "watch", "watching", "watched",
    "lecture", "course", "tutorial", "introduction", "intro", "overview", "summary", "recap",
    "part", "chapter", "lesson", "session", "class", "demo", "walkthrough", "playthrough",
    "followup", "follow", "random", "quick", "check", "test", "tests", "program", "system", "systems",
}


def _year_stats_fields(yr_counts: Counter) -> dict:
    if not yr_counts:
        return {
            "by_year": {},
            "first_year": None,
            "last_year": None,
            "active_years": 0,
            "span_years": 0,
            "peak_year": None,
        }
    years_sorted = sorted(yr_counts.keys())
    first_y = int(years_sorted[0])
    last_y = int(years_sorted[-1])
    peak_y = int(max(yr_counts.items(), key=lambda kv: (kv[1], kv[0]))[0])
    return {
        "by_year": {str(y): yr_counts[y] for y in years_sorted},
        "first_year": first_y,
        "last_year": last_y,
        "active_years": len(years_sorted),
        "span_years": last_y - first_y + 1,
        "peak_year": peak_y,
    }


def extract_niche_interests(long_vids: list[dict], speeds: dict[str, float], max_items: int = 16) -> list[dict]:
    """Surface smaller, distinctive interest pockets (preset plus data-driven organic clusters)."""
    if not long_vids:
        return []
    buckets: dict[str, dict] = {
        name: {"plays": 0, "wall_s": 0.0, "channels": Counter(), "titles": Counter(), "years": Counter(), "vid_idxs": set()}
        for name, _ in NICHE_TOPIC_PATTERNS
    }
    rec_durs: list[float] = []
    for i, r in enumerate(long_vids):
        text = f"{r.get('title', '')} {r.get('channel') or ''}"
        gap = r["gap_s"] if ("gap_s" in r) else (
            (long_vids[i + 1]["dt"] - r["dt"]).total_seconds() if i + 1 < len(long_vids) else 480.0
        )
        dur = gap if 0 <= gap <= 1800 else 480.0
        rec_durs.append(dur)
        y = r["dt"].year
        for name, rx in NICHE_TOPIC_PATTERNS:
            if rx.search(text):
                b = buckets[name]
                b["plays"] += 1
                b["wall_s"] += dur
                b["years"][y] += 1
                b["vid_idxs"].add(i)
                if r.get("channel"):
                    b["channels"][r["channel"]] += 1
                t = (r.get("title") or "").strip()
                if t and not t.startswith("http"):
                    b["titles"][t] += 1

    min_plays = 4 if len(long_vids) >= 80 else 2
    preset_out: list[dict] = []
    preset_covered_idxs: set[int] = set()
    preset_words: set[str] = set()
    for name, b in buckets.items():
        if b["plays"] < min_plays:
            continue
        preset_covered_idxs.update(b["vid_idxs"])
        for w in _KW_TOKEN_RE.findall(name):
            preset_words.add(w.lower())
        top_ch = [ch for ch, _ in b["channels"].most_common(5)]
        sample_titles = [t for t, _ in b["titles"].most_common(4)]
        sample = sample_titles[0] if sample_titles else ""
        wall_h = round(b["wall_s"] / 3600, 1)
        entry = {
            "name": name,
            "plays": b["plays"],
            "wall_hours": wall_h,
            "top_channels": top_ch,
            "sample_titles": sample_titles,
            "sample_title": sample,
            "source": "preset",
        }
        entry.update(_year_stats_fields(b["years"]))
        preset_out.append(entry)
    preset_out.sort(key=lambda x: (-x["wall_hours"], -x["plays"]))

    # Also skip words that appear verbatim in matched preset niche regexes
    matched_preset_names = {x["name"] for x in preset_out}
    for name, rx in NICHE_TOPIC_PATTERNS:
        if name in matched_preset_names:
            for w in _KW_TOKEN_RE.findall(rx.pattern):
                if len(w) >= 3:
                    preset_words.add(w.lower())

    # Discover up to 6 organic niche clusters from recurring distinctive keywords in titles
    kw_vids: dict[str, set[int]] = defaultdict(set)
    kw_disp: dict[str, str] = {}
    channel_words: set[str] = set()
    for r in long_vids:
        ch = (r.get("channel") or "").strip()
        if ch:
            for w in _KW_TOKEN_RE.findall(ch):
                channel_words.add(w.lower())

    for i, r in enumerate(long_vids):
        t = (r.get("title") or "").strip()
        if not t or t.startswith("http"):
            continue
        seen: set[str] = set()
        for raw_tok in _KW_TOKEN_RE.findall(t):
            low = raw_tok.lower()
            if len(low) < 4 and not (raw_tok.isupper() and len(raw_tok) == 3):
                continue
            if low in _ORGANIC_NICHE_SKIP or low in preset_words or low.isdigit():
                continue
            if low in seen:
                continue
            seen.add(low)
            kw_vids[low].add(i)
            if low not in kw_disp:
                kw_disp[low] = raw_tok if (raw_tok.isupper() and len(raw_tok) <= 5) else raw_tok.title()

    min_org = 3 if len(long_vids) >= 30 else 2
    max_org_share = 0.45 if len(long_vids) >= 40 else 0.85
    cand_kws: list[tuple[float, str, set[int]]] = []
    for kw, idxs in kw_vids.items():
        if len(idxs) < min_org:
            continue
        if len(idxs) / max(1, len(long_vids)) > max_org_share:
            continue
        # Skip keywords whose videos are already mostly covered by a matched preset niche
        if preset_covered_idxs and (len(idxs & preset_covered_idxs) / len(idxs)) >= 0.70:
            continue
        # Require at least 2 distinct titles so a single rewatched video doesn't create a cluster
        distinct_titles = {
            (long_vids[i].get("title") or "").strip().lower()
            for i in idxs
            if (long_vids[i].get("title") or "").strip()
        }
        if len(distinct_titles) < 2:
            continue
        # Slight penalty for exact channel-name-only tokens
        wall_s = sum(rec_durs[i] for i in idxs)
        distinct_ch = len({long_vids[i].get("channel") for i in idxs if long_vids[i].get("channel")})
        bonus = 1.15 if (distinct_ch >= 2 and kw not in channel_words) else (0.75 if kw in channel_words else 1.0)
        score = (wall_s / 3600.0 + len(idxs) * 0.15) * bonus
        cand_kws.append((score, kw, idxs))

    cand_kws.sort(key=lambda x: (-x[0], -len(x[2]), x[1]))
    discovered_out: list[dict] = []
    used_idx_sets: list[set[int]] = []
    for _, kw, idxs in cand_kws:
        if len(discovered_out) >= 6:
            break
        # Avoid near-duplicate organic clusters overlapping heavily on the same videos
        if any((len(idxs & prev) / max(1, min(len(idxs), len(prev)))) >= 0.60 for prev in used_idx_sets):
            continue
        used_idx_sets.append(idxs)
        ch_c: Counter = Counter()
        tit_c: Counter = Counter()
        yr_c: Counter = Counter()
        wall_s = 0.0
        for i in idxs:
            r = long_vids[i]
            wall_s += rec_durs[i]
            yr_c[r["dt"].year] += 1
            if r.get("channel"):
                ch_c[r["channel"]] += 1
            t = (r.get("title") or "").strip()
            if t and not t.startswith("http"):
                tit_c[t] += 1
        top_ch = [ch for ch, _ in ch_c.most_common(5)]
        sample_titles = [t for t, _ in tit_c.most_common(4)]
        entry = {
            "name": kw_disp[kw],
            "plays": len(idxs),
            "wall_hours": round(wall_s / 3600, 1),
            "top_channels": top_ch,
            "sample_titles": sample_titles,
            "sample_title": sample_titles[0] if sample_titles else "",
            "source": "discovered",
        }
        entry.update(_year_stats_fields(yr_c))
        discovered_out.append(entry)

    # Combine presets (first) and discovered clusters while respecting max_items
    preset_keep = max(0, max_items - len(discovered_out))
    combined = preset_out[:preset_keep] + discovered_out
    if len(combined) < max_items:
        combined = preset_out[:max_items - len(discovered_out)] + discovered_out
    return combined[:max_items]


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


def extract_major_interests(long_vids: list[dict], speeds: dict[str, float], max_topics: int = 16) -> list[dict]:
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
            "years": Counter(),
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
                b["years"][r["dt"].year] += 1

    out = []
    min_plays = 3 if total_plays >= 30 else 1
    for name, b in buckets.items():
        if b["plays"] < min_plays:
            continue
        share = round(b["plays"] / max(1, total_plays) * 100, 1)
        if share < 1.0 and total_plays >= 100:
            continue
        top_ch = [ch for ch, _ in b["channels"].most_common(6)]
        sample_titles = [
            {"title": t, "plays": c, "vid": b["title_vids"].get(t, "")}
            for t, c in b["titles"].most_common(6)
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
        yr_fields = _year_stats_fields(b["years"])
        out.append({
            "name": name,
            "plays": b["plays"],
            "share_pct": share,
            "wall_hours": wall_h,
            "content_1x_hours": c1x_h,
            "top_channels": top_ch,
            "subtopics": subtopics,
            "sample_titles": sample_titles,
            "years": sorted(b["years"].keys()),
            "by_year": yr_fields["by_year"],
            "first_year": yr_fields["first_year"],
            "last_year": yr_fields["last_year"],
            "active_years": yr_fields["active_years"],
            "span_years": yr_fields["span_years"],
            "peak_year": yr_fields["peak_year"],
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
        r"\b(pain|injur|tendon|sleep|insomnia|adhd|depress|anxiet|therapy|doctor|symptom|fever|boli|ból|lekarz|bezsenność|schlaf|arzt|schmerz|medical|diagnosis|medication)\b",
        re.I,
    ),
    "relationships_social": re.compile(
        r"\b(dating|girlfriend|boyfriend|tinder|hinge|crush|breakup|relationship|flirt|kiss|marriage|wedding|divorce|dziewczyn|randk|związek|beziehung)\b",
        re.I,
    ),
    "locations_travel_uni": re.compile(
        r"\b(university|college|campus|dorm|apartment|rent|flight|airport|hotel|moving to|living in|near me|commute|transit|hostel|visa|passport|subway|train station)\b",
        re.I,
    ),
    "career_finance_crypto": re.compile(
        r"\b(internship|resume|interview|salary|bitcoin|crypto|etf|stocks|tax|job|freelance|career|cv|mortgage|loan|budget|investing|remote work)\b",
        re.I,
    ),
    "exams_academics": re.compile(
        r"\b(exam|midterm|final exam|linear algebra|econometrics|calculus|algorithm|statistics|gpa|scholarship|thesis|lecture|study guide|homework|sat|gre|lsat|mcat)\b",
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


def _match_topics_for_record(r: dict) -> list[str]:
    text = f"{r.get('title', '')} {r.get('channel') or ''}"
    return [name for name, rx in TOPIC_PATTERNS if rx.search(text)]


def compute_binge_sessions(yt_recs: list[dict], max_gap_s: int = 1800, tail_s: int = 480) -> dict:
    """Group consecutive active YouTube plays separated by <= 1800s into sessions and rabbit holes."""
    if not yt_recs:
        return {"longest_sessions": [], "biggest_marathon_days": [], "rabbit_holes": []}

    sessions: list[list[dict]] = []
    cur = [yt_recs[0]]
    for i in range(1, len(yt_recs)):
        gap = (yt_recs[i]["dt"] - yt_recs[i - 1]["dt"]).total_seconds()
        if 0 <= gap <= max_gap_s:
            cur.append(yt_recs[i])
        else:
            sessions.append(cur)
            cur = [yt_recs[i]]
    sessions.append(cur)

    sess_summaries = []
    rabbit_holes = []
    day_plays: Counter = Counter()
    day_wall_s: Counter = Counter()
    day_ch: dict[str, Counter] = defaultdict(Counter)

    for i, r in enumerate(yt_recs):
        dkey = r["dt"].date().isoformat()
        gap = r["gap_s"] if ("gap_s" in r) else (
            (yt_recs[i + 1]["dt"] - r["dt"]).total_seconds() if i + 1 < len(yt_recs) else tail_s
        )
        dur = gap if 0 <= gap <= max_gap_s else tail_s
        day_plays[dkey] += 1
        day_wall_s[dkey] += dur
        if r.get("channel"):
            day_ch[dkey][r["channel"]] += 1

    for grp in sessions:
        if len(grp) < 2:
            continue
        start_dt = grp[0]["dt"]
        end_dt = grp[-1]["dt"]
        span_min = round(((end_dt - start_dt).total_seconds() + tail_s) / 60.0, 1)
        ch_c = Counter(r["channel"] for r in grp if r.get("channel"))
        top_ch = ch_c.most_common(1)[0][0] if ch_c else ""
        t_seen: list[str] = []
        t_chain: list[str] = []
        for r in grp:
            matched = _match_topics_for_record(r)
            for m in matched:
                if m not in t_seen:
                    t_seen.append(m)
            if matched:
                first_m = matched[0]
                if not t_chain or t_chain[-1] != first_m:
                    t_chain.append(first_m)
        sess_summaries.append({
            "date": start_dt.date().isoformat(),
            "start_time": start_dt.strftime("%H:%M"),
            "end_time": end_dt.strftime("%H:%M"),
            "videos": len(grp),
            "minutes": span_min,
            "top_channel": top_ch,
            "topics": t_seen[:5],
        })
        if len(grp) >= 4 and len(t_seen) >= 3:
            rabbit_holes.append({
                "date": start_dt.date().isoformat(),
                "start_hour": start_dt.hour,
                "videos": len(grp),
                "minutes": span_min,
                "topic_chain": t_chain[:6] if len(t_chain) >= 3 else t_seen[:6],
            })

    sess_summaries.sort(key=lambda s: (-s["minutes"], -s["videos"], s["date"]))
    rabbit_holes.sort(key=lambda s: (-len(s["topic_chain"]), -s["videos"], -s["minutes"]))

    marathon_days = [
        {
            "date": dkey,
            "plays": p,
            "wall_hours": round(day_wall_s[dkey] / 3600.0, 1),
            "top_channel": day_ch[dkey].most_common(1)[0][0] if day_ch[dkey] else "",
        }
        for dkey, p in day_plays.most_common(5)
    ]
    return {
        "longest_sessions": sess_summaries[:5],
        "biggest_marathon_days": marathon_days,
        "rabbit_holes": rabbit_holes[:5],
    }


def compute_content_profile(yt_recs: list[dict], max_gap_s: int = 1800, tail_s: int = 480) -> dict:
    """Compute language mix, time-of-day distribution, and channel concentration."""
    if not yt_recs:
        return {
            "language_mix": [],
            "time_of_day": [],
            "channel_concentration": {"top1_pct": 0.0, "top5_pct": 0.0, "top20_pct": 0.0, "long_tail_pct": 0.0},
        }
    total = len(yt_recs)
    lang_p: Counter = Counter()
    lang_s: Counter = Counter()
    slot_p: Counter = Counter()
    ch_p: Counter = Counter()
    slots = (
        "Morning (06-11)",
        "Afternoon (12-17)",
        "Evening (18-23)",
        "Night (00-05)",
    )
    for i, r in enumerate(yt_recs):
        gap = r["gap_s"] if ("gap_s" in r) else (
            (yt_recs[i + 1]["dt"] - r["dt"]).total_seconds() if i + 1 < len(yt_recs) else tail_s
        )
        dur = gap if 0 <= gap <= max_gap_s else tail_s
        lg = r.get("lang", "en")
        lang_p[lg] += 1
        lang_s[lg] += dur
        hr = r["dt"].hour
        if 6 <= hr <= 11:
            slot_p[slots[0]] += 1
        elif 12 <= hr <= 17:
            slot_p[slots[1]] += 1
        elif 18 <= hr <= 23:
            slot_p[slots[2]] += 1
        else:
            slot_p[slots[3]] += 1
        if r.get("channel"):
            ch_p[r["channel"]] += 1

    language_mix = [
        {
            "lang": lg,
            "plays": c,
            "wall_hours": round(lang_s[lg] / 3600.0, 1),
            "share_pct": round(c / max(1, total) * 100, 1),
        }
        for lg, c in lang_p.most_common()
    ]
    time_of_day = [
        {
            "slot": sl,
            "plays": slot_p[sl],
            "share_pct": round(slot_p[sl] / max(1, total) * 100, 1),
        }
        for sl in slots
    ]
    tot_ch = max(1, sum(ch_p.values()))
    counts = [c for _, c in ch_p.most_common()]
    top1 = round(sum(counts[:1]) / tot_ch * 100, 1) if counts else 0.0
    top5 = round(sum(counts[:5]) / tot_ch * 100, 1) if counts else 0.0
    top20 = round(sum(counts[:20]) / tot_ch * 100, 1) if counts else 0.0
    long_tail = round(max(0.0, 100.0 - top20), 1)
    return {
        "language_mix": language_mix,
        "time_of_day": time_of_day,
        "channel_concentration": {
            "top1_pct": top1,
            "top5_pct": top5,
            "top20_pct": top20,
            "long_tail_pct": long_tail,
        },
    }


def compute_rank_movement(yt_recs: list[dict], ytm_recs: list[dict], major_interests: list[dict]) -> dict:
    """Compute year-over-year rank movement for top channels, artists, and topics."""
    yt_yr_cr: dict[int, Counter] = defaultdict(Counter)
    ytm_yr_cr: dict[int, Counter] = defaultdict(Counter)
    for r in yt_recs:
        if r.get("channel"):
            yt_yr_cr[r["dt"].year][r["channel"]] += 1
    for r in ytm_recs:
        if r.get("artist"):
            ytm_yr_cr[r["dt"].year][r["artist"]] += 1

    years = sorted(set(yt_yr_cr.keys()) | set(ytm_yr_cr.keys()))
    if len(years) < 2:
        return {"years": [str(y) for y in years], "channels": [], "artists": [], "topics": []}
    yr_strs = [str(y) for y in years]

    def _build_series(yr_counters: dict[int, Counter], top_n: int = 8) -> list[dict]:
        totals: Counter = Counter()
        rank_maps: dict[str, dict[str, int]] = {}
        for y in years:
            y_s = str(y)
            c = yr_counters.get(y, Counter())
            totals.update(c)
            rank_maps[y_s] = {name: i + 1 for i, (name, _) in enumerate(c.most_common(40))}
        latest_y = yr_strs[-1]
        prev_y = yr_strs[-2]
        out = []
        for name, _ in totals.most_common(top_n):
            ranks = {ys: rank_maps[ys].get(name) for ys in yr_strs}
            lr = ranks.get(latest_y)
            pr = ranks.get(prev_y)
            delta = (pr - lr) if (lr is not None and pr is not None) else None
            out.append({
                "name": name,
                "ranks": ranks,
                "latest_rank": lr,
                "delta": delta,
            })
        return out

    # Topic ranks per year from major_interests[*].by_year
    topic_yr_counts: dict[int, Counter] = defaultdict(Counter)
    for t in major_interests:
        for ys, cnt in (t.get("by_year") or {}).items():
            if ys.isdigit():
                topic_yr_counts[int(ys)][t["name"]] += cnt

    return {
        "years": yr_strs,
        "channels": _build_series(yt_yr_cr, 8),
        "artists": _build_series(ytm_yr_cr, 8),
        "topics": _build_series(topic_yr_counts, 8),
    }


def analyze_takeout(
    source_path: str | Path | list[str | Path] | tuple[str | Path, ...],
    tz_name: str = "UTC",
    speeds_spec: str = "en=1.0,pl=1.0,de=1.0",
    exclude_shorts: bool = False,
    granularity: str = "year",
    exclude_channels: set[str] | None = None,
    lang: str = "en",
) -> dict:
    lang = (lang or "en").lower()
    if lang not in SUPPORTED_LANGS:
        lang = "en"
    tz = ZoneInfo(tz_name)
    speeds = parse_speeds(speeds_spec)
    sources = list(source_path) if isinstance(source_path, (list, tuple)) else [source_path]
    if not sources:
        raise ValueError("No Takeout source provided.")

    wh: list[dict] = []
    sh: list[dict] = []
    subs: list[dict] = []
    live_chats: list[dict] = []
    channels_meta: list[dict] = []
    ch_urls_meta: list[dict] = []
    playlists_meta: list[dict] = []
    lib_songs: list[dict] = []
    seen_wh: set[tuple[str, str, str]] = set()
    seen_sh: set[tuple[str, str, str]] = set()
    seen_sub_ids: set[str] = set()
    seen_lc: set[tuple[str, ...]] = set()
    seen_ch: set[str] = set()
    seen_pl: set[str] = set()
    seen_lib: set[tuple[str, ...]] = set()
    wh_files: list[str] = []
    file_count = 0

    for sp in sources:
        src = TakeoutSource(sp)
        try:
            wh_part, wh_file = load_history_records(src, "watch")
            if wh_file:
                wh_files.append(wh_file)
            for rec in wh_part:
                k = (rec.get("header", ""), rec.get("time", ""), rec.get("titleUrl") or rec.get("title", ""))
                if k in seen_wh:
                    continue
                seen_wh.add(k)
                wh.append(rec)

            sh_part, _ = load_history_records(src, "search")
            for rec in sh_part:
                k = (rec.get("header", ""), rec.get("time", ""), rec.get("title", ""))
                if k in seen_sh:
                    continue
                seen_sh.add(k)
                sh.append(rec)

            _, subs_raw = src.read_text_matching("subscriptions/subscriptions.csv", "abonnements.csv", "subskrypcje.csv")
            if subs_raw:
                for row in csv.DictReader(io.StringIO(subs_raw)):
                    cid = (row.get("Channel ID") or row.get("Kanal-ID") or "").strip()
                    if cid and cid in seen_sub_ids:
                        continue
                    if cid:
                        seen_sub_ids.add(cid)
                    subs.append(row)

            _, lc_raw = src.read_text_matching("live chats/live chats.csv")
            if lc_raw:
                for row in csv.DictReader(io.StringIO(lc_raw)):
                    rk = tuple(sorted((k, str(v)) for k, v in row.items()))
                    if rk in seen_lc:
                        continue
                    seen_lc.add(rk)
                    live_chats.append(row)

            _, ch_raw = src.read_text_matching("channels/channel.csv")
            if ch_raw:
                for row in csv.DictReader(io.StringIO(ch_raw)):
                    cid = (row.get("Channel ID") or row.get("Channel title (Original)") or "").strip()
                    if cid and cid in seen_ch:
                        continue
                    if cid:
                        seen_ch.add(cid)
                    channels_meta.append(row)

            _, ch_url_raw = src.read_text_matching("channels/channel url configs.csv")
            if ch_url_raw:
                ch_urls_meta.extend(list(csv.DictReader(io.StringIO(ch_url_raw))))

            _, pl_raw = src.read_text_matching("playlists/playlists.csv")
            if pl_raw:
                for row in csv.DictReader(io.StringIO(pl_raw)):
                    pid = (row.get("Playlist ID") or row.get("Playlist title (original)") or "").strip()
                    if pid and pid in seen_pl:
                        continue
                    if pid:
                        seen_pl.add(pid)
                    playlists_meta.append(row)

            _, lib_raw = src.read_text_matching("music library songs.csv")
            if lib_raw:
                for row in csv.DictReader(io.StringIO(lib_raw)):
                    lk = (row.get("Video ID") or row.get("Song Title") or "", row.get("Artist Name 1") or "")
                    if any(lk) and lk in seen_lib:
                        continue
                    if any(lk):
                        seen_lib.add(lk)
                    lib_songs.append(row)

            file_count += len(src.namelist())
        finally:
            src.close()

    if not wh and not wh_files:
        raise FileNotFoundError("Could not find watch-history.json or watch-history.html in Takeout source.")
    wh_file = wh_files[0] if wh_files else None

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

    shorts_yr_counts: dict[int, list[int]] = defaultdict(lambda: [0, 0])
    for r in yt_vids_filtered:
        bucket = shorts_yr_counts[r["dt"].year]
        if r["is_short"]:
            bucket[0] += 1
        else:
            bucket[1] += 1
    shorts_by_year = {
        str(y): {
            "shorts": sh_c,
            "long_form": lf_c,
            "shorts_pct": round(sh_c / max(1, sh_c + lf_c) * 100, 1),
        }
        for y, (sh_c, lf_c) in sorted(shorts_yr_counts.items())
    }

    shorts_impact = {
        "total_videos_all": len(yt_vids_filtered),
        "shorts_count": len(shorts_only),
        "shorts_pct": round(len(shorts_only) / max(1, len(yt_vids_filtered)) * 100, 1),
        "long_form_count": len(long_only),
        "long_form_pct": round(len(long_only) / max(1, len(yt_vids_filtered)) * 100, 1),
        "shorts_by_year": shorts_by_year,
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
                "avg_duration_min": 0.0, "avg_duration_by_year": {}, "avg_duration_by_month": {},
                "duration_buckets": {"<1m": 0, "1-5m": 0, "5-15m": 0, "15-30m": 0, "30m+": 0},
                "duration_bucket_hours": {"<1m": 0.0, "1-5m": 0.0, "5-15m": 0.0, "15-30m": 0.0, "30m+": 0.0},
                "longest_streak_days": 0, "longest_streak_range": [None, None],
                "by_year": {}, "by_period": {}, "monthly_champions": [], "monthly_plays": {}, "hourly_plays": {},
                "weekday_plays": {d: 0 for d in ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")},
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
        ym_dur_s: Counter = Counter()
        dur_buckets = {"<1m": 0, "1-5m": 0, "5-15m": 0, "15-30m": 0, "30m+": 0}
        dur_bucket_s = {"<1m": 0.0, "1-5m": 0.0, "5-15m": 0.0, "15-30m": 0.0, "30m+": 0.0}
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
            ym_dur_s[ym] += dur
            raw_dur = gap if 0 <= gap <= 5400 else tail_s
            if raw_dur < 60:
                bk = "<1m"
            elif raw_dur < 300:
                bk = "1-5m"
            elif raw_dur < 900:
                bk = "5-15m"
            elif raw_dur < 1800:
                bk = "15-30m"
            else:
                bk = "30m+"
            dur_buckets[bk] += 1
            dur_bucket_s[bk] += max(0.0, raw_dur)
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
        tot_dur_s = sum(yr_wall.values())
        avg_dur_min = round((tot_dur_s / max(1, len(recs))) / 60.0, 1)
        avg_dur_by_year = {
            str(y): round((yr_wall[y] / max(1, yr_plays[y])) / 60.0, 1)
            for y in years
        }
        avg_dur_by_month = {
            ym: round((ym_dur_s[ym] / max(1, ym_cts[ym])) / 60.0, 1)
            for ym in sorted(ym_cts.keys())
        }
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
            "avg_duration_min": avg_dur_min,
            "avg_duration_by_year": avg_dur_by_year,
            "avg_duration_by_month": avg_dur_by_month,
            "duration_buckets": dur_buckets,
            "duration_bucket_hours": {k: round(v / 3600.0, 1) for k, v in dur_bucket_s.items()},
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

    def compute_loyalty(yt_recs: list[dict], ytm_recs: list[dict] | None = None) -> dict:
        ch_plays: Counter = Counter()
        ch_wall_s: Counter = Counter()
        ch_years: dict[str, Counter] = defaultdict(Counter)
        yr_ch_plays: dict[int, Counter] = defaultdict(Counter)
        for i, r in enumerate(yt_recs):
            ch = r.get("channel")
            if not ch:
                continue
            gap = r["gap_s"] if ("gap_s" in r) else (
                (yt_recs[i + 1]["dt"] - r["dt"]).total_seconds() if i + 1 < len(yt_recs) else 480.0
            )
            dur = gap if 0 <= gap <= 1800 else 480.0
            y = r["dt"].year
            ch_plays[ch] += 1
            ch_wall_s[ch] += dur
            ch_years[ch][y] += 1
            yr_ch_plays[y][ch] += 1

        tot_named_plays = sum(ch_plays.values())
        tot_named_wall_s = sum(ch_wall_s.values())
        top10_plays = sum(c for _, c in ch_plays.most_common(10))
        top10_wall_s = sum(w for _, w in ch_wall_s.most_common(10))
        repeat_plays = sum(c for c in ch_plays.values() if c >= 5)
        repeat_pct = round(repeat_plays / max(1, tot_named_plays) * 100, 1) if tot_named_plays else 0.0
        loyalty_lbl = "Focused" if repeat_pct >= 75.0 else ("Balanced" if repeat_pct >= 45.0 else "Explorer")

        mainstays = []
        for ch, c in ch_plays.items():
            yrs_c = ch_years[ch]
            if len(yrs_c) >= 2 and c >= 5:
                ys = sorted(yrs_c.keys())
                mainstays.append({
                    "creator": ch,
                    "first_year": int(ys[0]),
                    "last_year": int(ys[-1]),
                    "active_years": len(ys),
                    "plays": c,
                    "wall_hours": round(ch_wall_s[ch] / 3600, 1),
                })
        mainstays.sort(key=lambda x: (-x["active_years"], -x["plays"], x["creator"]))

        music_mainstays = []
        if ytm_recs:
            ar_plays: Counter = Counter()
            ar_wall_s: Counter = Counter()
            ar_years: dict[str, set[int]] = defaultdict(set)
            for i, r in enumerate(ytm_recs):
                ar = r.get("artist")
                if not ar:
                    continue
                gap = (ytm_recs[i + 1]["dt"] - r["dt"]).total_seconds() if i + 1 < len(ytm_recs) else 210.0
                dur = gap if 0 <= gap <= 720 else 210.0
                ar_plays[ar] += 1
                ar_wall_s[ar] += dur
                ar_years[ar].add(r["dt"].year)
            for ar, c in ar_plays.items():
                if len(ar_years[ar]) >= 2 and c >= 5:
                    ys = sorted(ar_years[ar])
                    music_mainstays.append({
                        "creator": ar,
                        "first_year": int(ys[0]),
                        "last_year": int(ys[-1]),
                        "active_years": len(ys),
                        "plays": c,
                        "wall_hours": round(ar_wall_s[ar] / 3600, 1),
                    })
            music_mainstays.sort(key=lambda x: (-x["active_years"], -x["plays"], x["creator"]))

        faded_favorites = []
        yt_yrs_sorted = sorted(yr_ch_plays.keys())
        if len(yt_yrs_sorted) >= 2:
            latest_yr = yt_yrs_sorted[-1]
            for ch, c in ch_plays.items():
                yrs_c = ch_years[ch]
                if c >= 5 and yrs_c[latest_yr] == 0:
                    active_ys = [y for y, cnt in yrs_c.items() if cnt > 0]
                    if active_ys:
                        peak_y = int(max(yrs_c.items(), key=lambda kv: (kv[1], kv[0]))[0])
                        last_y = int(max(active_ys))
                        faded_favorites.append({
                            "creator": ch,
                            "peak_year": peak_y,
                            "last_year": last_y,
                            "plays": c,
                        })
            faded_favorites.sort(key=lambda x: (-x["plays"], x["creator"]))

        seen_ch: set[str] = set()
        loy_by_year = {}
        for y in yt_yrs_sorted:
            cur_ch = set(yr_ch_plays[y].keys())
            new_ch = cur_ch - seen_ch
            ret_ch = cur_ch & seen_ch
            yr_tot = sum(yr_ch_plays[y].values())
            ret_plays = sum(yr_ch_plays[y][ch] for ch in ret_ch)
            loy_by_year[str(y)] = {
                "total_channels": len(cur_ch),
                "new_channels": len(new_ch),
                "returning_channels": len(ret_ch),
                "returning_plays_pct": round(ret_plays / max(1, yr_tot) * 100, 1) if yr_tot else 0.0,
            }
            seen_ch.update(cur_ch)

        return {
            "unique_channels": len(ch_plays),
            "top10_channel_plays_pct": round(top10_plays / max(1, tot_named_plays) * 100, 1) if tot_named_plays else 0.0,
            "top10_channel_hours_pct": round(top10_wall_s / max(1, tot_named_wall_s) * 100, 1) if tot_named_wall_s else 0.0,
            "repeat_creator_share_pct": repeat_pct,
            "loyalty_label": loyalty_lbl,
            "mainstays": mainstays[:8],
            "music_mainstays": music_mainstays[:8],
            "faded_favorites": faded_favorites[:8],
            "by_year": loy_by_year,
        }

    major_interests = extract_major_interests(active_yt_vids, speeds, max_topics=16)
    niche_interests = extract_niche_interests(active_yt_vids, speeds, max_items=16)
    not_into = extract_not_into(active_yt_vids)
    loyalty = compute_loyalty(active_yt_vids, ytm_tracks)
    binge_sessions = compute_binge_sessions(active_yt_vids)
    content_profile = compute_content_profile(active_yt_vids)
    rank_movement = compute_rank_movement(active_yt_vids, ytm_tracks, major_interests)

    long_running_topics = []
    for t in major_interests:
        if t.get("active_years", 0) >= 2:
            long_running_topics.append({
                "name": t["name"],
                "kind": "topic",
                "first_year": t["first_year"],
                "last_year": t["last_year"],
                "active_years": t["active_years"],
                "wall_hours": t["wall_hours"],
                "plays": t["plays"],
                "peak_year": t["peak_year"],
                "top_channels": t.get("top_channels", [])[:5],
            })
    for n in niche_interests:
        if n.get("active_years", 0) >= 2:
            long_running_topics.append({
                "name": n["name"],
                "kind": "niche",
                "first_year": n["first_year"],
                "last_year": n["last_year"],
                "active_years": n["active_years"],
                "wall_hours": n["wall_hours"],
                "plays": n["plays"],
                "peak_year": n["peak_year"],
                "top_channels": n.get("top_channels", [])[:5],
            })
    long_running_topics.sort(key=lambda x: (-x["active_years"], -x["wall_hours"], -x["plays"]))
    long_running_topics = long_running_topics[:10]

    span_start_iso = all_ts[0].isoformat() if all_ts else None
    span_end_iso = all_ts[-1].isoformat() if all_ts else None
    summary_blurb = build_summary_blurb(yt_stats, ytm_stats, daily_averages, major_interests, span_start_iso, span_end_iso)

    sub_ids = {r.get("Channel ID") or r.get("Kanal-ID") or "": r.get("Channel title") or r.get("Kanaltitel") or "" for r in subs}
    sub_ids.pop("", None)

    def compute_subscriptions_paradox(yt_recs: list[dict]) -> dict:
        ch_id_counts = Counter(r["ch_id"] for r in yt_recs if r.get("ch_id"))
        ch_id_names = {r["ch_id"]: r["channel"] for r in yt_recs if r.get("ch_id") and r.get("channel")}
        sub_plays = 0
        unsub_plays = 0
        sub_wall_s = 0.0
        unsub_wall_s = 0.0
        for i, r in enumerate(yt_recs):
            cid = r.get("ch_id")
            if not cid:
                continue
            gap = r["gap_s"] if ("gap_s" in r) else (
                (yt_recs[i + 1]["dt"] - r["dt"]).total_seconds() if i + 1 < len(yt_recs) else 480.0
            )
            dur = gap if 0 <= gap <= 1800 else 480.0
            if cid in sub_ids:
                sub_plays += 1
                sub_wall_s += dur
            else:
                unsub_plays += 1
                unsub_wall_s += dur
        tot_cid_plays = sub_plays + unsub_plays
        tot_cid_wall_s = sub_wall_s + unsub_wall_s
        unsub_top = [
            {"channel": ch_id_names[cid], "plays": c}
            for cid, c in ch_id_counts.most_common(40) if cid not in sub_ids
        ][:12]
        sub_ghosted = [name for cid, name in sub_ids.items() if ch_id_counts[cid] == 0]
        return {
            "has_subscriptions": bool(sub_ids),
            "subscribed_count": len(sub_ids),
            "subscribed_plays": sub_plays,
            "unsubscribed_plays": unsub_plays,
            "subscribed_plays_pct": round(sub_plays / max(1, tot_cid_plays) * 100, 1) if tot_cid_plays else 0.0,
            "subscribed_wall_hours": round(sub_wall_s / 3600, 1),
            "unsubscribed_wall_hours": round(unsub_wall_s / 3600, 1),
            "subscribed_hours_pct": round(sub_wall_s / max(1e-9, tot_cid_wall_s) * 100, 1) if tot_cid_wall_s > 0 else 0.0,
            "top_unsubscribed_binges": unsub_top,
            "subscribed_zero_watches": sub_ghosted,
        }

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
        y_topics = extract_major_interests(yt_yr_recs, speeds, max_topics=16)
        y_niches = extract_niche_interests(yt_yr_recs, speeds, max_items=16)
        y_not_into = extract_not_into(yt_yr_recs)
        y_loyalty = compute_loyalty(yt_yr_recs, ytm_yr_recs)
        y_subp = compute_subscriptions_paradox(yt_yr_recs)
        y_binges = compute_binge_sessions(yt_yr_recs)
        y_profile = compute_content_profile(yt_yr_recs)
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
            "loyalty": y_loyalty,
            "subscriptions_paradox": y_subp,
            "binge_sessions": y_binges,
            "content_profile": y_profile,
            "youtube": {
                "total_plays": y_yt["total_plays"],
                "wall_hours": y_yt["wall_hours"],
                "content_1x_hours": y_yt["content_1x_hours"],
                "hours_saved": y_yt["hours_saved"],
                "active_days": y_yt["active_days"],
                "avg_wall_hours_per_active_day": y_yt["avg_wall_hours_per_active_day"],
                "avg_content_1x_hours_per_active_day": y_yt["avg_content_1x_hours_per_active_day"],
                "avg_duration_min": y_yt["avg_duration_min"],
                "avg_duration_by_year": y_yt["avg_duration_by_year"],
                "avg_duration_by_month": y_yt["avg_duration_by_month"],
                "duration_buckets": y_yt["duration_buckets"],
                "duration_bucket_hours": y_yt["duration_bucket_hours"],
                "longest_streak_days": y_yt["longest_streak_days"],
                "hourly_plays": y_yt["hourly_plays"],
                "weekday_plays": y_yt["weekday_plays"],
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
                "weekday_plays": y_ytm["weekday_plays"],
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

    subscriptions_paradox = compute_subscriptions_paradox(active_yt_vids)

    # Search-to-watch funnel (stripped in --shareable)
    search_by_yr_str = {str(y): c for y, c in sorted(Counter(dt.year for dt, _ in yt_searches).items())}
    lead_counts: Counter = Counter()
    lead_sample: dict[str, str] = {}
    if yt_searches and active_yt_vids:
        sorted_yt_s = sorted(yt_searches, key=lambda pair: pair[0])
        wi = 0
        n_w = len(active_yt_vids)
        for sdt, q in sorted_yt_s:
            while wi < n_w and active_yt_vids[wi]["dt"] < sdt:
                wi += 1
            if wi < n_w:
                cand = active_yt_vids[wi]
                delta = (cand["dt"] - sdt).total_seconds()
                if 0 <= delta <= 900 and cand.get("channel"):
                    ch = cand["channel"]
                    lead_counts[ch] += 1
                    if ch not in lead_sample:
                        lead_sample[ch] = q
    search_to_channel_leads = [
        {"channel": ch, "leads": c, "sample_query": lead_sample.get(ch, "")}
        for ch, c in lead_counts.most_common(8)
    ]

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
            "language": lang,
            "sources_merged": len(sources),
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
        "long_running_topics": long_running_topics,
        "not_into": not_into,
        "loyalty": loyalty,
        "binge_sessions": binge_sessions,
        "rank_movement": rank_movement,
        "content_profile": content_profile,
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
            "by_year": search_by_yr_str,
            "search_to_channel_leads": search_to_channel_leads,
        },
        "subscriptions_paradox": subscriptions_paradox,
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


def compare_reports(
    rep_a: dict,
    rep_b: dict,
    label_a: str = "Person A",
    label_b: str = "Person B",
) -> dict:
    """Compare two analysis reports to find shared and unique channels, artists, and topics."""
    ch_a = {c["creator"]: c["plays"] for c in (rep_a.get("youtube", {}).get("top_creators") or []) if c.get("creator")}
    ch_b = {c["creator"]: c["plays"] for c in (rep_b.get("youtube", {}).get("top_creators") or []) if c.get("creator")}
    ar_a = {a["creator"]: a["plays"] for a in (rep_a.get("youtube_music", {}).get("top_creators") or []) if a.get("creator")}
    ar_b = {a["creator"]: a["plays"] for a in (rep_b.get("youtube_music", {}).get("top_creators") or []) if a.get("creator")}
    tp_a = {t["name"]: t["share_pct"] for t in (rep_a.get("major_interests") or []) if t.get("name")}
    tp_b = {t["name"]: t["share_pct"] for t in (rep_b.get("major_interests") or []) if t.get("name")}

    shared_ch_names = sorted(set(ch_a) & set(ch_b), key=lambda k: -(ch_a[k] + ch_b[k]))
    shared_ar_names = sorted(set(ar_a) & set(ar_b), key=lambda k: -(ar_a[k] + ar_b[k]))
    shared_tp_names = sorted(set(tp_a) & set(tp_b), key=lambda k: -(tp_a[k] + tp_b[k]))

    def _jaccard(sa: set[str], sb: set[str]) -> float:
        union = sa | sb
        return (len(sa & sb) / len(union)) if union else 0.0

    # Blend overlap score across available dimensions
    scores = []
    if ch_a or ch_b:
        scores.append(_jaccard(set(ch_a), set(ch_b)))
    if ar_a or ar_b:
        scores.append(_jaccard(set(ar_a), set(ar_b)))
    if tp_a or tp_b:
        scores.append(_jaccard(set(tp_a), set(tp_b)))
    overlap_pct = round((sum(scores) / len(scores) * 100.0), 1) if scores else 0.0

    return {
        "label_a": label_a,
        "label_b": label_b,
        "overlap_score_pct": overlap_pct,
        "shared_channels": [
            {"name": n, "plays_a": ch_a[n], "plays_b": ch_b[n]}
            for n in shared_ch_names[:15]
        ],
        "shared_artists": [
            {"name": n, "plays_a": ar_a[n], "plays_b": ar_b[n]}
            for n in shared_ar_names[:15]
        ],
        "shared_topics": [
            {"name": n, "share_a": tp_a[n], "share_b": tp_b[n]}
            for n in shared_tp_names[:15]
        ],
        "unique_to_a": {
            "channels": [n for n, _ in sorted(ch_a.items(), key=lambda kv: -kv[1]) if n not in ch_b][:10],
            "artists": [n for n, _ in sorted(ar_a.items(), key=lambda kv: -kv[1]) if n not in ar_b][:10],
        },
        "unique_to_b": {
            "channels": [n for n, _ in sorted(ch_b.items(), key=lambda kv: -kv[1]) if n not in ch_a][:10],
            "artists": [n for n, _ in sorted(ar_b.items(), key=lambda kv: -kv[1]) if n not in ar_a][:10],
        },
    }


def render_compare_markdown(blend: dict, lang: str = "en") -> str:
    """Render a concise Markdown comparison between two YouTube/Music reports."""
    lg = (lang or "en").lower()
    if lg not in MD_I18N:
        lg = "en"
    t = MD_I18N[lg]
    la = blend.get("label_a", "Person A")
    lb = blend.get("label_b", "Person B")
    lines = [
        f"# {t['compare_title']}: {la} vs {lb}",
        "",
        f"- **{t['overlap']}:** `{blend.get('overlap_score_pct', 0.0)}%`",
        "",
        f"## {t['shared_ch']}",
    ]
    sch = blend.get("shared_channels") or []
    if sch:
        lines += [f"| {t['top_channels']} | {la} | {lb} |", "| :--- | ---: | ---: |"]
        for c in sch:
            lines.append(f"| **{c['name']}** | {c['plays_a']} | {c['plays_b']} |")
    else:
        lines.append(f"- {t['none']}")

    lines += ["", f"## {t['shared_ar']}"]
    sar = blend.get("shared_artists") or []
    if sar:
        lines += [f"| {t['artist']} | {la} | {lb} |", "| :--- | ---: | ---: |"]
        for a in sar:
            lines.append(f"| **{a['name']}** | {a['plays_a']} | {a['plays_b']} |")
    else:
        lines.append(f"- {t['none']}")

    lines += ["", f"## {t['shared_t']}"]
    stp = blend.get("shared_topics") or []
    if stp:
        lines += [f"| {t['topic']} | {la} | {lb} |", "| :--- | ---: | ---: |"]
        for tp in stp:
            lines.append(f"| **{tp['name']}** | {tp['share_a']}% | {tp['share_b']}% |")
    else:
        lines.append(f"- {t['none']}")

    ua = blend.get("unique_to_a") or {}
    ub = blend.get("unique_to_b") or {}
    lines += [
        "",
        f"## {t['unique_to']} {la}",
        f"- **{t['top_channels']}:** {', '.join(ua.get('channels')[:5]) or t['none']}",
        f"- **{t['artist']}:** {', '.join(ua.get('artists')[:5]) or t['none']}",
        "",
        f"## {t['unique_to']} {lb}",
        f"- **{t['top_channels']}:** {', '.join(ub.get('channels')[:5]) or t['none']}",
        f"- **{t['artist']}:** {', '.join(ub.get('artists')[:5]) or t['none']}",
    ]
    return "\n".join(lines) + "\n"


def render_markdown(report: dict, lang: str | None = None) -> str:
    yt = report["youtube"]
    ytm = report["youtube_music"]
    si = report["shorts_impact"]
    meta = report["meta"]
    lg = (lang or meta.get("language") or "en").lower()
    if lg not in MD_I18N:
        lg = "en"
    t = MD_I18N[lg]
    start = (meta["span_start"] or "")[:10]
    end = (meta["span_end"] or "")[:10]
    mode_lbl = t["mode_ns"] if meta.get("exclude_shorts") else t["mode_all"]
    lines = [
        f"# {t['title']}",
        "",
        f"- **{t['span']}:** `{start}` to `{end}` (`{meta['timezone']}`, source: `{meta['watch_format'].upper()}`, granularity: `{meta['granularity']}`)",
        f"- **{t['mode']}:** `{mode_lbl}` (Shorts: `{si['shorts_pct']}%` / Long-Form: `{si['long_form_pct']}%`)",
        f"- **{t['speeds']}:** `{meta['speeds']}`",
        f"- **{t['events']}:** `{meta['total_watch_events']:,}` watch/view + `{meta['total_search_events']:,}` searches",
    ]
    if meta.get("sources_merged", 1) > 1:
        lines.append(f"- **{t['sources']}:** `{meta['sources_merged']}`")
    if meta.get("paused_history_years_detected"):
        lines.append(f"- **{t['paused']}:** `{meta['paused_history_years_detected']}`")

    if report.get("summary_blurb"):
        lines += ["", report["summary_blurb"]]

    da = report.get("daily_averages")
    if da:
        lines += [
            "",
            f"## {t['daily_h']}",
            f"- **{t['combined']}:** `{da['combined_hours_per_active_day']} h` / {t['active_day']} (`{da['combined_content_1x_hours_per_active_day']} h` {t['at_1x']}; `{da['combined_hours_per_calendar_day']} h` / {t['cal_day']})",
            f"- **YouTube:** `{da['youtube_wall_hours_per_active_day']} h` / {t['active_day']} (`{da['youtube_content_1x_hours_per_active_day']} h` {t['at_1x']})",
            f"- **YouTube Music:** `{da['youtube_music_hours_per_active_day']} h` / {t['active_day']}",
            f"- **{t['peak_hour']}:** `{da['peak_hour_label']}`",
        ]

    mi = report.get("major_interests") or []
    if mi:
        lines += [
            "",
            f"## {t['interests_h']}",
            f"| {t['topic']} | {t['share']} | {t['plays']} | {t['wall_h_col']} | `1x` | {t['top_channels']} |",
            "| :--- | ---: | ---: | ---: | ---: | :--- |",
        ]
        for tp in mi:
            lines.append(
                f"| **{tp['name']}** | {tp['share_pct']}% | {tp['plays']:,} | {tp['wall_hours']} h | {tp['content_1x_hours']} h | {', '.join(tp['top_channels'][:3]) or '—'} |"
            )

    lrt = report.get("long_running_topics") or []
    if lrt:
        lines += [
            "",
            f"## {t['long_run_h']}",
            f"| {t['interest']} | {t['type']} | {t['years_active']} | {t['span']} | {t['wall_h_col']} | {t['peak_year']} |",
            "| :--- | :--- | ---: | :--- | ---: | ---: |",
        ]
        for x in lrt:
            lines.append(
                f"| **{x['name']}** | {x['kind']} | {x['active_years']} | {x['first_year']}-{x['last_year']} | {x['wall_hours']} h | {x['peak_year']} |"
            )

    loy = report.get("loyalty") or {}
    subp = report.get("subscriptions_paradox") or {}
    if loy.get("unique_channels") or subp.get("has_subscriptions"):
        lines += ["", f"## {t['loyalty_h']}"]
        if loy.get("unique_channels"):
            lines.append(
                f"- **{t['loyalty_lbl']}:** `{loy['repeat_creator_share_pct']}%` (`{loy['loyalty_label']}`)"
            )
            lines.append(
                f"- **{t['top10_lbl']}:** `{loy['top10_channel_plays_pct']}%` plays (`{loy['top10_channel_hours_pct']}%` h) / `{loy['unique_channels']}` channels"
            )
        if subp.get("has_subscriptions"):
            lines.append(
                f"- **{t['from_subs']}:** `{subp['subscribed_plays_pct']}%` plays (`{subp['subscribed_hours_pct']}%` h); "
                f"`{len(subp.get('subscribed_zero_watches') or [])}` ghosted"
            )

    bs = report.get("binge_sessions") or {}
    if bs.get("longest_sessions"):
        top_s = bs["longest_sessions"][0]
        lines += [
            "",
            f"## {t['binge_h']}",
            f"- **{top_s['date']}** (`{top_s['start_time']}-{top_s['end_time']}`): `{top_s['videos']}` videos, `{top_s['minutes']}` min ({top_s['top_channel'] or '—'})",
        ]

    cp = report.get("content_profile") or {}
    if cp.get("language_mix"):
        mix_str = ", ".join(f"{x['lang'].upper()} {x['share_pct']}%" for x in cp["language_mix"][:4])
        lines += ["", f"## {t['profile_h']}", f"- **Languages:** `{mix_str}`"]

    if yt.get("total_plays"):
        lines += [
            "",
            f"## {t['yt_h']} ({mode_lbl})",
            f"- **{t['videos_counted']}:** `{yt['total_plays']:,}` (`{yt['removed_count']:,}` {t['removed']})",
            f"- **{t['wall_hours']}:** `{yt['wall_hours']:,} h` -> **{t['content_1x']}:** `{yt['content_1x_hours']:,} h` (`+{yt['hours_saved']:,} h` {t['compressed']})",
            f"- **{t['avg_len']}:** `{yt.get('avg_duration_min', 0.0)} min`",
            f"- **{t['streak']}:** `{yt['longest_streak_days']}` {t['days']} (`{yt['longest_streak_range'][0]}` .. `{yt['longest_streak_range'][1]}`)",
            "",
            f"| {t['year']} | {t['plays']} | {t['wall_h_col']} | `1x` | Short % | Long % | Night % | #1 |",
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
                f"### {t['yt_period_h']} {meta['granularity'].title()}",
                f"| {meta['granularity'].title()} | {t['plays']} | {t['wall_h_col']} | `1x` | #1 |",
                "| :--- | ---: | ---: | ---: | :--- |",
            ]
            for pk, pst in yt["by_period"].items():
                t1 = f"{pst['top_creators'][0][0]} ({pst['top_creators'][0][1]})" if pst["top_creators"] else "—"
                lines.append(f"| `{pk}` | {pst['plays']:,} | {pst['wall_hours']} h | {pst['content_1x_hours']} h | {t1} |")

    if ytm.get("total_plays"):
        lines += [
            "",
            f"## {t['ytm_h']}",
            f"- **{t['tracks_played']}:** `{ytm['total_plays']:,}` (`~{ytm['wall_hours']:,} h`)",
            f"- **{t['active_days']}:** `{ytm['active_days']}` ({t['streak']}: `{ytm['longest_streak_days']}` {t['days']})",
            f"- **{t['sync_bursts']}:** `{ytm['offline_sync_bursts']['burst_count']}` (`{ytm['offline_sync_bursts']['songs_in_bursts']}`)",
            "",
            f"| {t['rank']} | {t['artist']} | {t['plays']} | {t['unique_songs']} |",
            "| ---: | :--- | ---: | ---: |",
        ]
        for idx, a in enumerate(ytm["top_creators"][:15], 1):
            lines.append(f"| {idx} | **{a['creator']}** | {a['plays']:,} | {a['unique']} |")

        if meta.get("granularity") in ("month", "quarter"):
            lines += [
                "",
                f"### {t['ytm_period_h']} {meta['granularity'].title()}",
                f"| {meta['granularity'].title()} | {t['plays']} | {t['wall_h_col']} | #1 |",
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


def render_standalone_html(
    report_all: dict,
    report_no_shorts: dict | None = None,
    shareable: bool = False,
    lang: str | None = None,
) -> str:
    """Generate a blue-vinyl Wrapped HTML page with i18n, year filtering, smooth search, bump chart, binges, profile, exports, and replayable trivia."""
    init_lang = (lang or report_all.get("meta", {}).get("language") or "en").lower()
    if init_lang not in SUPPORTED_LANGS:
        init_lang = "en"
    r_all = strip_private_report_fields(report_all) if shareable else report_all
    r_ns = strip_private_report_fields(report_no_shorts or report_all) if shareable else (report_no_shorts or report_all)
    payload = json.dumps({"all": r_all, "no_shorts": r_ns}, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="{init_lang}">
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
  .audit-table {{ width: 100%; border-collapse: collapse; font-size: 0.8rem; margin-top: 10px; }}
  .audit-table th, .audit-table td {{ padding: 6px 10px; border-bottom: 1px solid var(--border); text-align: left; }}
  .audit-table th {{ color: var(--muted); font-weight: 600; }}
  .mini-bar-wrap {{ display: flex; align-items: flex-end; gap: 6px; height: 118px; margin-top: 10px; }}
  .mini-bar-col {{ flex: 1; min-width: 0; height: 100%; display: flex; flex-direction: column; justify-content: flex-end; align-items: center; }}
  .mini-bar-lbl {{ font-size: 0.66rem; color: var(--muted); margin-top: 4px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 100%; }}
  .mini-bar-val {{ font-size: 0.64rem; color: var(--ink); margin-bottom: 3px; white-space: nowrap; }}
  .longevity-chip {{
    display: inline-flex; align-items: center; padding: 2px 8px; border-radius: 999px;
    font-size: 0.7rem; font-weight: 600; background: rgba(100,210,232,0.12);
    color: var(--ice); border: 1px solid rgba(100,210,232,0.28);
  }}
  .disc-chip {{
    display: inline-flex; align-items: center; padding: 2px 7px; border-radius: 999px;
    font-size: 0.68rem; font-weight: 600; background: rgba(124,196,250,0.14);
    color: var(--blue-light); border: 1px solid rgba(124,196,250,0.28);
  }}
  .two-tone-bar {{ display: flex; height: 10px; border-radius: 999px; overflow: hidden; background: rgba(148,192,240,0.12); margin: 10px 0 6px; }}
  .detail-toggle {{
    background: transparent; border: none; color: var(--blue-light); padding: 0;
    font-size: 0.75rem; font-weight: 600; cursor: pointer; margin-top: 6px;
  }}
  .detail-toggle:hover {{ text-decoration: underline; }}
  .bump-wrap {{ width: 100%; overflow-x: auto; }}
  .quiz-opt {{
    display: flex; justify-content: space-between; align-items: center; gap: 8px;
    width: 100%; text-align: left; margin: 5px 0; padding: 8px 10px;
    border-radius: 9px; border: 1px solid var(--border); background: rgba(148,192,240,0.05);
    color: var(--ink); font-size: 0.8rem; cursor: pointer;
  }}
  .quiz-opt:disabled {{ cursor: default; }}
  .quiz-opt-txt {{ min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .quiz-badge-ok {{ background:#64d2e8; color:#090c12; padding:2px 8px; border-radius:99px; font-size:0.7rem; font-weight:800; flex-shrink:0; }}
  .quiz-badge-no {{ background:rgba(148,163,184,0.28); color:var(--ink); padding:2px 8px; border-radius:99px; font-size:0.7rem; font-weight:700; flex-shrink:0; }}
  @media print {{
    body {{ background: #fff !important; color: #090c12 !important; }}
    .story-bars, .nav-row, .filter-row, #modal, .more-row, .detail-toggle {{ display: none !important; }}
    .panel, .stat-box, .share-card {{ background: #fff !important; color: #090c12 !important; border: 1px solid #cbd5e1 !important; break-inside: avoid; }}
    .muted {{ color: #475569 !important; }}
  }}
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
    <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap">
      <span id="audit-btn-slot"></span>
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
const I18N = {{
  en: {{
    chaps: ["Overview", "Bands & Songs", "YouTube Channels", "What I'm Into", "By Month", "Trivia & Share"],
    no_shorts_on: "No Shorts: ON", no_shorts_off: "No Shorts: OFF",
    audit_on: "Privacy Audit: ON", audit_off: "Privacy Audit: OFF",
    year: "Year:", all_years: "All years", show_more: "Show more", show_less: "Show less",
    more_details: "More details", less: "Less", restore: "Restore", hide_channel: "Hide channel",
    avg_active_day: "Average per active day", saved_speed: "Saved by >1x speed",
    top_bands: "Top bands &amp; artists", most_songs: "Most played songs",
    top_channels: "Top YouTube channels (no Shorts)", all_channels: "All YouTube channels",
    into_h: "What you're into", niches_h: "Smaller &amp; niche interests", not_into_h: "What you're not into",
    long_run_h: "Long-running interests", len_h: "Video length &amp; duration distribution",
    trend_h: "Watch time &amp; Shorts trend by year", loy_h: "Loyalty &amp; subscriptions",
    rhythm_h: "Daily rhythm", wd_h: "Day-of-week rhythm", by_month_h: "Month by month",
    bump_h: "Year-over-year rank movement", binge_h: "Binge sessions &amp; rabbit holes",
    profile_h: "Content profile", audit_h: "Privacy &amp; schedule audit (local only)",
    search_funnel_h: "Search-to-watch funnel",
    trivia_h: "Trivia", score: "Score", try_again: "Try again", new_round: "New round",
    correct: "Correct", your_pick: "Your pick", wrong_feedback: "Not quite. Correct answer:",
    export_pdf: "Print / Save PDF", export_csv: "Export CSV", export_json: "Export JSON",
    ratio_45: "4:5 Post (1080×1350)", ratio_916: "9:16 Story (1080×1920)", ratio_169: "16:9 Slide (1920×1080)",
    dl_music: "Download Music PNG", dl_yt: "Download YouTube PNG",
    channels: "Channels", artists: "Artists", topics: "Topics",
  }},
  pl: {{
    chaps: ["Przegląd", "Zespoły i utwory", "Kanały YouTube", "Co oglądasz", "Miesiącami", "Quiz i karty"],
    no_shorts_on: "Bez Shorts: WŁ.", no_shorts_off: "Bez Shorts: WYŁ.",
    audit_on: "Audyt prywatności: WŁ.", audit_off: "Audyt prywatności: WYŁ.",
    year: "Rok:", all_years: "Wszystkie lata", show_more: "Pokaż więcej", show_less: "Pokaż mniej",
    more_details: "Więcej szczegółów", less: "Mniej", restore: "Przywróć", hide_channel: "Ukryj kanał",
    avg_active_day: "Średnia na aktywny dzień", saved_speed: "Zaoszczędzone dzięki >1x",
    top_bands: "Top zespoły i artyści", most_songs: "Najczęściej grane utwory",
    top_channels: "Top kanały YouTube (bez Shorts)", all_channels: "Wszystkie kanały YouTube",
    into_h: "Co cię interesuje", niches_h: "Mniejsze i niszowe tematy", not_into_h: "Czego nie oglądasz",
    long_run_h: "Wieloletnie zainteresowania", len_h: "Długość filmów i rozkład czasu",
    trend_h: "Czas oglądania i udział Shorts", loy_h: "Lojalność i subskrypcje",
    rhythm_h: "Rytm dnia", wd_h: "Rytm tygodnia", by_month_h: "Miesiąc po miesiącu",
    bump_h: "Zmiany pozycji rok do roku", binge_h: "Maratony i królicze nory",
    profile_h: "Profil treści", audit_h: "Audyt prywatności i harmonogramu (lokalnie)",
    search_funnel_h: "Od wyszukiwania do kanału",
    trivia_h: "Quiz", score: "Wynik", try_again: "Spróbuj ponownie", new_round: "Nowa runda",
    correct: "Poprawnie", your_pick: "Twój wybór", wrong_feedback: "Nie tym razem. Poprawna odpowiedź:",
    export_pdf: "Drukuj / Zapisz PDF", export_csv: "Eksport CSV", export_json: "Eksport JSON",
    ratio_45: "4:5 Post (1080×1350)", ratio_916: "9:16 Story (1080×1920)", ratio_169: "16:9 Slajd (1920×1080)",
    dl_music: "Pobierz PNG Muzyka", dl_yt: "Pobierz PNG YouTube",
    channels: "Kanały", artists: "Artyści", topics: "Tematy",
  }},
  de: {{
    chaps: ["Überblick", "Bands & Songs", "YouTube-Kanäle", "Interessen", "Monate", "Quiz & Teilen"],
    no_shorts_on: "Ohne Shorts: AN", no_shorts_off: "Ohne Shorts: AUS",
    audit_on: "Datenschutz-Audit: AN", audit_off: "Datenschutz-Audit: AUS",
    year: "Jahr:", all_years: "Alle Jahre", show_more: "Mehr anzeigen", show_less: "Weniger anzeigen",
    more_details: "Mehr Details", less: "Weniger", restore: "Wiederherstellen", hide_channel: "Kanal ausblenden",
    avg_active_day: "Schnitt pro aktivem Tag", saved_speed: "Gespart durch >1x Tempo",
    top_bands: "Top-Bands &amp; Künstler", most_songs: "Meistgespielte Songs",
    top_channels: "Top-Kanäle (ohne Shorts)", all_channels: "Alle YouTube-Kanäle",
    into_h: "Was dich interessiert", niches_h: "Kleinere Nischenthemen", not_into_h: "Was du kaum schaust",
    long_run_h: "Langjährige Interessen", len_h: "Videolänge &amp; Verteilung",
    trend_h: "Sehzeit &amp; Shorts-Anteil pro Jahr", loy_h: "Kanaltreue &amp; Abos",
    rhythm_h: "Tagesrhythmus", wd_h: "Wochenrhythmus", by_month_h: "Monat für Monat",
    bump_h: "Rangverlauf nach Jahren", binge_h: "Binge-Sessions &amp; Themenwechsel",
    profile_h: "Inhaltsprofil", audit_h: "Datenschutz- &amp; Zeitplan-Audit (lokal)",
    search_funnel_h: "Suche-zu-Kanal-Verlauf",
    trivia_h: "Quiz", score: "Punkte", try_again: "Nochmal", new_round: "Neue Runde",
    correct: "Richtig", your_pick: "Deine Wahl", wrong_feedback: "Knapp daneben. Richtige Antwort:",
    export_pdf: "Drucken / PDF speichern", export_csv: "CSV exportieren", export_json: "JSON exportieren",
    ratio_45: "4:5 Post (1080×1350)", ratio_916: "9:16 Story (1080×1920)", ratio_169: "16:9 Folie (1920×1080)",
    dl_music: "Musik-PNG laden", dl_yt: "YouTube-PNG laden",
    channels: "Kanäle", artists: "Künstler", topics: "Themen",
  }},
  es: {{
    chaps: ["Resumen", "Bandas y canciones", "Canales", "Intereses", "Por mes", "Quiz y tarjetas"],
    no_shorts_on: "Sin Shorts: SÍ", no_shorts_off: "Sin Shorts: NO",
    audit_on: "Auditoría: SÍ", audit_off: "Auditoría: NO",
    year: "Año:", all_years: "Todos los años", show_more: "Ver más", show_less: "Ver menos",
    more_details: "Más detalles", less: "Menos", restore: "Restaurar", hide_channel: "Ocultar canal",
    avg_active_day: "Promedio por día activo", saved_speed: "Ahorrado con >1x",
    top_bands: "Principales bandas y artistas", most_songs: "Canciones más escuchadas",
    top_channels: "Canales principales (sin Shorts)", all_channels: "Todos los canales",
    into_h: "Lo que te interesa", niches_h: "Intereses más pequeños", not_into_h: "Lo que casi no ves",
    long_run_h: "Intereses de varios años", len_h: "Duración y distribución",
    trend_h: "Horas vistas y Shorts por año", loy_h: "Fidelidad y suscripciones",
    rhythm_h: "Ritmo diario", wd_h: "Ritmo semanal", by_month_h: "Mes a mes",
    bump_h: "Cambio de posición anual", binge_h: "Sesiones largas y desvíos",
    profile_h: "Perfil de contenido", audit_h: "Auditoría de privacidad (local)",
    search_funnel_h: "De búsqueda a canal",
    trivia_h: "Quiz", score: "Puntos", try_again: "Reintentar", new_round: "Nueva ronda",
    correct: "Correcto", your_pick: "Tu elección", wrong_feedback: "No es correcta. Respuesta:",
    export_pdf: "Imprimir / PDF", export_csv: "Exportar CSV", export_json: "Exportar JSON",
    ratio_45: "4:5 Post (1080×1350)", ratio_916: "9:16 Historia (1080×1920)", ratio_169: "16:9 Diapositiva (1920×1080)",
    dl_music: "Descargar PNG Música", dl_yt: "Descargar PNG YouTube",
    channels: "Canales", artists: "Artistas", topics: "Temas",
  }},
  fr: {{
    chaps: ["Aperçu", "Artistes & titres", "Chaînes", "Centres d'intérêt", "Par mois", "Quiz & partage"],
    no_shorts_on: "Sans Shorts : OUI", no_shorts_off: "Sans Shorts : NON",
    audit_on: "Audit confidentialité : OUI", audit_off: "Audit confidentialité : NON",
    year: "Année :", all_years: "Toutes les années", show_more: "Voir plus", show_less: "Voir moins",
    more_details: "Plus de détails", less: "Moins", restore: "Restaurer", hide_channel: "Masquer la chaîne",
    avg_active_day: "Moyenne par jour actif", saved_speed: "Gagné via >1x",
    top_bands: "Meilleurs artistes", most_songs: "Titres les plus écoutés",
    top_channels: "Meilleures chaînes (sans Shorts)", all_channels: "Toutes les chaînes",
    into_h: "Ce que vous regardez", niches_h: "Intérêts plus précis", not_into_h: "Ce que vous évitez",
    long_run_h: "Intérêts durables", len_h: "Durée et répartition",
    trend_h: "Temps de visionnage et Shorts", loy_h: "Fidélité et abonnements",
    rhythm_h: "Rythme quotidien", wd_h: "Rythme hebdomadaire", by_month_h: "Mois par mois",
    bump_h: "Évolution du classement annuel", binge_h: "Sessions longues et digressions",
    profile_h: "Profil de contenu", audit_h: "Audit de confidentialité (local)",
    search_funnel_h: "Parcours recherche vers chaîne",
    trivia_h: "Quiz", score: "Score", try_again: "Réessayer", new_round: "Nouvelle manche",
    correct: "Correct", your_pick: "Votre choix", wrong_feedback: "Pas tout à fait. Bonne réponse :",
    export_pdf: "Imprimer / PDF", export_csv: "Exporter CSV", export_json: "Exporter JSON",
    ratio_45: "4:5 Post (1080×1350)", ratio_916: "9:16 Story (1080×1920)", ratio_169: "16:9 Diapo (1920×1080)",
    dl_music: "PNG Musique", dl_yt: "PNG YouTube",
    channels: "Chaînes", artists: "Artistes", topics: "Sujets",
  }},
}};
const uiLang = "{init_lang}";
const t = k => (I18N[uiLang]?.[k] ?? I18N.en[k] ?? k);
const PALS = [["#132238","#3b9ae1"],["#102636","#64d2e8"],["#161f33","#7cc4fa"],["#112030","#2c7bb6"],["#142536","#4fa3d9"]];
const LIVE_COVERS = {{}};
const LIVE_BIOS = {{}};
const HIDDEN_CHANNELS = new Set();
let idx = 0, noShorts = true, selYear = "all", selHr = 12, showAudit = false, bumpKind = "channels", pngRatio = "4:5";
let qArt = "", qSong = "", qCh = "";
let limArt = 12, limSong = 12, limCh = 12, limMos = 18;
let limTopics = 6, limNiches = 6;
const expandedTopics = new Set();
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
  let yt, ytm, da, topics, niches, notInto, loyalty, subp, binges, profile, blurb, spanLabel;
  if (selYear !== "all" && base.by_year_detail?.[selYear]) {{
    const yd = base.by_year_detail[selYear];
    yt = yd.youtube;
    ytm = yd.youtube_music;
    da = yd.daily_averages || {{}};
    topics = yd.major_interests || [];
    niches = yd.niche_interests || [];
    notInto = yd.not_into || [];
    loyalty = yd.loyalty || base.loyalty || {{}};
    subp = yd.subscriptions_paradox || base.subscriptions_paradox || {{}};
    binges = yd.binge_sessions || base.binge_sessions || {{}};
    profile = yd.content_profile || base.content_profile || {{}};
    blurb = yd.summary_blurb || "";
    spanLabel = selYear;
  }} else {{
    yt = base.youtube;
    ytm = base.youtube_music;
    da = base.daily_averages || {{}};
    topics = base.major_interests || [];
    niches = base.niche_interests || [];
    notInto = base.not_into || [];
    loyalty = base.loyalty || {{}};
    subp = base.subscriptions_paradox || {{}};
    binges = base.binge_sessions || {{}};
    profile = base.content_profile || {{}};
    blurb = base.summary_blurb || "";
    const y1 = base.meta.span_start?.slice(0,4) || "";
    const y2 = base.meta.span_end?.slice(0,4) || "";
    spanLabel = (y1 && y2 && y1 !== y2) ? `${{y1}}-${{y2}}` : (y1 || y2);
  }}
  const visCh = (yt.top_creators || []).filter(c => !HIDDEN_CHANNELS.has(c.creator));
  const visLoyalty = {{
    ...loyalty,
    mainstays: (loyalty.mainstays || []).filter(m => !HIDDEN_CHANNELS.has(m.creator)),
    faded_favorites: (loyalty.faded_favorites || []).filter(f => !HIDDEN_CHANNELS.has(f.creator)),
  }};
  const visSubp = {{
    ...subp,
    top_unsubscribed_binges: (subp.top_unsubscribed_binges || []).filter(x => !HIDDEN_CHANNELS.has(x.channel)),
  }};
  const visBinges = {{
    ...binges,
    longest_sessions: (binges.longest_sessions || []).filter(s => !HIDDEN_CHANNELS.has(s.top_channel)),
    biggest_marathon_days: (binges.biggest_marathon_days || []).filter(d => !HIDDEN_CHANNELS.has(d.top_channel)),
    rabbit_holes: binges.rabbit_holes || [],
  }};
  const rawRm = base.rank_movement || {{}};
  const rankMovement = {{
    ...rawRm,
    channels: (rawRm.channels || []).filter(c => !HIDDEN_CHANNELS.has(c.name)),
  }};
  return {{ base, yt: {{ ...yt, top_creators: visCh }}, ytm, da, topics, niches, notInto, loyalty: visLoyalty, subp: visSubp, binges: visBinges, rankMovement, profile, blurb, spanLabel }};
}}

function toggleTopic(name) {{
  if (expandedTopics.has(name)) expandedTopics.delete(name);
  else expandedTopics.add(name);
  render();
}}

function renderAuditPanel() {{
  const pa = BUNDLE.all.privacy_audit;
  if (!pa || BUNDLE.all.meta?.shareable_redacted) return "";
  const cats = Object.entries(pa.sensitive_search_category_counts || {{}});
  const circ = Object.entries(BUNDLE.all.circadian || {{}});
  const pls = pa.private_playlists || [];
  const ids = pa.channel_identities || [];
  const leads = BUNDLE.all.searches?.search_to_channel_leads || [];
  const sByYr = Object.entries(BUNDLE.all.searches?.by_year || {{}}).sort((a,b) => a[0].localeCompare(b[0]));
  return `<div class="panel" style="border-color:var(--border-strong);background:linear-gradient(160deg,#111a2c 0%,#0f1522 100%)">
    <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;margin-bottom:10px">
      <div>
        <h2 class="display" style="font-size:1.3rem;margin:0">${{t("audit_h")}}</h2>
        <div class="muted" style="font-size:0.78rem">Not included when you export with --shareable.</div>
      </div>
      <span class="longevity-chip">${{esc(pa.risk_level || "LOCAL")}}</span>
    </div>
    <div class="stat-strip" style="margin-top:10px;padding-top:12px">
      <div class="stat-box"><div class="stat-label">Channel identities</div><div class="stat-val" style="color:var(--blue-light)">${{ids.length}}</div></div>
      <div class="stat-box"><div class="stat-label">Private playlists</div><div class="stat-val">${{pls.length}}</div></div>
      <div class="stat-box"><div class="stat-label">Live chat messages</div><div class="stat-val">${{(pa.live_chat_messages || 0).toLocaleString()}}</div></div>
      <div class="stat-box"><div class="stat-label">Searches exposed</div><div class="stat-val" style="color:var(--ice)">${{(pa.search_queries_exposed || 0).toLocaleString()}}</div><div class="stat-sub">${{(pa.late_night_3am_5am_searches || 0).toLocaleString()}} between 02:00-05:00</div></div>
    </div>
    ${{pls.length ? `<div style="margin-top:12px;font-size:0.8rem"><b class="muted">Private playlists:</b> ${{pls.map(p => `<span class="sub-chip" style="margin:2px 4px 2px 0">${{esc(p)}}</span>`).join("")}}</div>` : ""}}
    ${{cats.length ? `<div style="margin-top:12px">
      <div class="muted" style="font-size:0.76rem;font-weight:600;margin-bottom:6px">Sensitive search category hits</div>
      <div style="display:flex;flex-wrap:wrap;gap:6px">${{cats.map(([k, v]) => `<span class="sub-chip" style="color:var(--ink)">${{esc(k.replace(/_/g, " "))}}: <b style="color:var(--blue-light)">${{v}}</b></span>`).join("")}}</div>
    </div>` : ""}}
    ${{(leads.length || sByYr.length) ? `<div style="margin-top:14px">
      <div class="muted" style="font-size:0.76rem;font-weight:600;margin-bottom:6px">${{t("search_funnel_h")}}</div>
      ${{sByYr.length ? `<div style="display:flex;flex-wrap:wrap;gap:6px;margin-bottom:8px">${{sByYr.map(([y,c]) => `<span class="sub-chip">${{esc(y)}}: <b style="color:var(--ink)">${{c}}</b></span>`).join("")}}</div>` : ""}}
      ${{leads.length ? `<table class="audit-table"><thead><tr><th>Channel</th><th>Leads</th><th>Sample query</th></tr></thead><tbody>${{leads.map(l => `<tr><td><b>${{esc(l.channel)}}</b></td><td>${{l.leads}}</td><td class="muted">${{esc(l.sample_query)}}</td></tr>`).join("")}}</tbody></table>` : ""}}
    </div>` : ""}}
    ${{circ.length ? `<div style="margin-top:14px;overflow-x:auto">
      <div class="muted" style="font-size:0.76rem;font-weight:600">Circadian median sleep/wake estimates by year</div>
      <table class="audit-table">
        <thead><tr><th>Year</th><th>Nights</th><th>Median quiet hrs</th><th>Median last play</th><th>Median first play</th><th>Past 01:00 %</th></tr></thead>
        <tbody>${{circ.map(([yr, c]) => `<tr><td><b>${{esc(yr)}}</b></td><td>${{c.nights_measured}}</td><td>${{c.median_quiet_hours}}h</td><td>${{esc(c.median_last_play)}}</td><td>${{esc(c.median_first_play)}}</td><td>${{c.past_1am_pct}}%</td></tr>`).join("")}}</tbody>
      </table>
    </div>` : ""}}
  </div>`;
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
        ${{kind === "channel" ? `<button class="pill" style="margin-top:16px" onclick="hideChannel('${{name.replace(/'/g,"\\'")}}')">${{t("hide_channel")}}</button>` : ""}}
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
  const dims = pngRatio === "9:16" ? [1080, 1920] : (pngRatio === "16:9" ? [1920, 1080] : [1080, 1350]);
  const [W, H] = dims;
  const c = document.createElement("canvas"); c.width = W; c.height = H;
  const x = c.getContext("2d");
  if (isM) {{
    const grad = x.createLinearGradient(0, 0, W, H);
    grad.addColorStop(0, "#123456"); grad.addColorStop(1, "#0b1a2e");
    x.fillStyle = grad; x.fillRect(0, 0, W, H);
    x.fillStyle = "#3b9ae1"; x.fillRect(0, 0, W, 14);
  }} else {{
    x.fillStyle = "#111622"; x.fillRect(0, 0, W, H);
    x.fillStyle = "#64d2e8"; x.fillRect(0, 0, W, 14);
  }}
  const fg = "#edf2f8", sub = "rgba(237,242,248,0.68)", rule = "rgba(148,192,240,0.2)";
  const pad = W >= 1600 ? 96 : 72;
  const colW = Math.floor((W - pad * 2 - 56) / 2);
  const col2X = pad + colW + 56;
  const isWide = W > H;
  const div1Y = isWide ? 280 : (H > 1500 ? 420 : 336);
  const listStartY = div1Y + 100;
  const rowStep = isWide ? 62 : (H > 1500 ? 94 : 72);
  const div2Y = listStartY + 5 * rowStep + 40;

  x.fillStyle = isM ? "#7cc4fa" : "#64d2e8"; x.font = "700 26px Inter,system-ui,sans-serif";
  x.fillText(fitText(x, isM ? "YouTube Music recap" : `YouTube recap ${{noShorts?'(no Shorts)':'(all videos)'}}`, W - pad * 2 - 260), pad, isWide ? 102 : 108, W - pad * 2 - 260);
  x.fillStyle = fg; x.font = `800 ${{isWide ? 78 : 92}}px Inter,system-ui,sans-serif`;
  x.fillText(fitText(x, spanLabel || "Recap", W - pad * 2 - 260), pad, isWide ? 196 : 212, W - pad * 2 - 260);

  x.strokeStyle = rule; x.lineWidth = 2;
  x.beginPath(); x.moveTo(pad, div1Y); x.lineTo(W - pad, div1Y); x.stroke();

  x.fillStyle = sub; x.font = "700 22px Inter,system-ui,sans-serif";
  x.fillText(isM ? "Top artists" : "Top channels", pad, div1Y + 48, colW);
  x.fillText(isM ? "Top tracks" : (topics.length ? "Top topics" : "More channels"), col2X, div1Y + 48, colW);

  const c1 = (isM ? ytm.top_creators : yt.top_creators).slice(0, 5).map(i => i.creator);
  const c2 = isM
    ? ytm.top_items.slice(0, 5).map(i => i.title)
    : (topics.length ? topics.slice(0, 5).map(tp => tp.name) : yt.top_creators.slice(5, 10).map(i => i.creator));
  x.fillStyle = fg; x.font = "700 30px Inter,system-ui,sans-serif";
  c1.forEach((txt, i) => x.fillText(fitText(x, `${{i+1}}. ${{txt}}`, colW), pad, listStartY + i * rowStep, colW));
  c2.forEach((txt, i) => x.fillText(fitText(x, `${{i+1}}. ${{txt}}`, colW), col2X, listStartY + i * rowStep, colW));

  x.beginPath(); x.moveTo(pad, div2Y); x.lineTo(W - pad, div2Y); x.stroke();
  x.fillStyle = sub; x.font = "700 22px Inter,system-ui,sans-serif";
  x.fillText(isM ? "Listening time" : "1x video content", pad, div2Y + 56, W - pad * 2);
  x.fillStyle = fg; x.font = "800 72px Inter,system-ui,sans-serif";
  x.fillText(fitText(x, isM ? `${{Math.round((ytm.wall_hours||0)*60).toLocaleString()}} min` : `${{yt.content_1x_hours}} hrs`, W - pad * 2), pad, div2Y + 138, W - pad * 2);
  x.font = "600 28px Inter,system-ui,sans-serif";
  const subStat = isM
    ? `${{ytm.total_plays.toLocaleString()}} tracks, ~${{ytm.avg_wall_hours_per_active_day || 0}}h per active day`
    : `${{yt.wall_hours}}h watched (+${{yt.hours_saved}}h saved), ~${{yt.avg_wall_hours_per_active_day || 0}}h per active day`;
  x.fillText(fitText(x, subStat, W - pad * 2), pad, div2Y + 194, W - pad * 2);
  if (topics[0] && div2Y + 250 < H - 40) {{
    x.fillStyle = sub; x.font = "600 24px Inter,system-ui,sans-serif";
    x.fillText(fitText(x, `Top topic: ${{topics[0].name}}`, W - pad * 2), pad, div2Y + 248, W - pad * 2);
  }}
  if (da.peak_hour_label && div2Y + 292 < H - 20) {{
    x.fillStyle = sub; x.font = "600 24px Inter,system-ui,sans-serif";
    x.fillText(fitText(x, `Busiest hour: ${{da.peak_hour_label}}`, W - pad * 2), pad, div2Y + 290, W - pad * 2);
  }}

  const heroObj = isM ? ytm.top_creators?.[0] : yt.top_creators?.[0];
  const rSlug = pngRatio.replace(":", "x");
  const finish = () => {{ const a = document.createElement("a"); a.href = c.toDataURL("image/png"); a.download = `wrapped-${{kind}}-${{selYear}}-${{rSlug}}.png`; a.click(); }};
  const src = heroObj ? lookupCover(isM ? "artist" : "channel", heroObj) : "";
  if (src && src.startsWith("data:")) {{
    const im = new Image();
    const imgSize = isWide ? 186 : 232;
    im.onload = () => {{
      x.save(); x.beginPath(); x.roundRect(W - pad - imgSize, 56, imgSize, imgSize, 20); x.clip();
      x.drawImage(im, W - pad - imgSize, 56, imgSize, imgSize); x.restore(); finish();
    }};
    im.onerror = finish;
    im.src = src;
  }} else finish();
}}

function exportCsv() {{
  const {{ yt, ytm, topics, spanLabel }} = activeData();
  const rows = [["type", "rank", "name", "plays", "wall_hours", "extra"]];
  (yt.top_creators || []).forEach((c, i) => rows.push(["channel", i+1, c.creator, c.plays, c.wall_hours ?? "", c.unique ?? ""]));
  (ytm.top_creators || []).forEach((a, i) => rows.push(["artist", i+1, a.creator, a.plays, a.wall_hours ?? "", a.unique ?? ""]));
  (topics || []).forEach((tp, i) => rows.push(["topic", i+1, tp.name, tp.plays, tp.wall_hours ?? "", tp.share_pct + "%"]));
  const csv = rows.map(r => r.map(v => `"${{String(v ?? "").replace(/"/g, '""')}}"`).join(",")).join("\\n");
  const blob = new Blob([csv], {{ type: "text/csv;charset=utf-8" }});
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = `yt-rewind-${{spanLabel}}.csv`; a.click();
}}

function exportJson() {{
  const {{ base, spanLabel }} = activeData();
  const blob = new Blob([JSON.stringify(base, null, 2)], {{ type: "application/json;charset=utf-8" }});
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = `yt-rewind-${{spanLabel}}.json`; a.click();
}}

function renderBumpChart(rm) {{
  const yrs = rm?.years || [];
  const rows = rm?.[bumpKind] || [];
  if (yrs.length < 2 || !rows.length) return "";
  const W = 720, H = 250, padL = 150, padR = 34, padT = 26, padB = 34;
  const colW = (W - padL - padR) / Math.max(1, yrs.length - 1);
  const maxR = Math.max(3, ...rows.flatMap(r => Object.values(r.ranks || {{}}).filter(v => v != null)));
  const yPos = rk => padT + ((rk - 1) / Math.max(1, maxR - 1)) * (H - padT - padB);
  const colors = ["#3b9ae1", "#64d2e8", "#7cc4fa", "#2c7bb6", "#4fa3d9", "#93c5fd", "#38bdf8", "#8b9cb5"];
  const grid = yrs.map((yr, i) => {{
    const x = padL + i * colW;
    return `<line x1="${{x}}" y1="${{padT}}" x2="${{x}}" y2="${{H-padB}}" stroke="rgba(148,192,240,0.14)" stroke-dasharray="3 3" />
      <text x="${{x}}" y="${{H-10}}" fill="#8b9cb5" font-size="11" text-anchor="middle">${{esc(yr)}}</text>`;
  }}).join("");
  const lines = rows.slice(0, 8).map((r, idx) => {{
    const col = colors[idx % colors.length];
    const pts = [];
    yrs.forEach((yr, i) => {{
      const rk = r.ranks?.[yr];
      if (rk != null) pts.push([padL + i * colW, yPos(rk), rk]);
    }});
    if (!pts.length) return "";
    const path = pts.map((p, i) => `${{i===0?'M':'L'}}${{p[0].toFixed(1)}},${{p[1].toFixed(1)}}`).join(" ");
    const dots = pts.map(p => `<circle cx="${{p[0].toFixed(1)}}" cy="${{p[1].toFixed(1)}}" r="4" fill="${{col}}" stroke="#090c12" stroke-width="1.5"><title>${{esc(r.name)}}: #${{p[2]}}</title></circle>`).join("");
    const lblY = pts[0][1];
    const shortName = r.name.length > 20 ? r.name.slice(0, 18) + "…" : r.name;
    const dlt = r.delta != null ? (r.delta > 0 ? ` ↑${{r.delta}}` : (r.delta < 0 ? ` ↓${{Math.abs(r.delta)}}` : "")) : "";
    return `<path d="${{path}}" fill="none" stroke="${{col}}" stroke-width="2.2" opacity="0.88" />
      ${{dots}}
      <text x="${{padL - 10}}" y="${{(lblY + 4).toFixed(1)}}" fill="#edf2f8" font-size="10.5" text-anchor="end">${{esc(shortName + dlt)}}</text>`;
  }}).join("");
  return `<div class="bump-wrap"><svg viewBox="0 0 ${{W}} ${{H}}" style="width:100%;max-width:100%;height:auto">${{grid}}${{lines}}</svg></div>`;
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
    const names = topics.map(tp => tp.name);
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
      ${{limArt < all.length ? `<button class="pill" onclick="limArt=Math.min(${{all.length}}, limArt+13);renderArtistsList();hydrateMusicCovers()">${{t("show_more")}} (${{all.length - limArt}})</button>` : ""}}
      ${{limArt > 12 ? `<button class="pill" onclick="limArt=12;renderArtistsList()">${{t("show_less")}}</button>` : ""}}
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
      ${{limSong < all.length ? `<button class="pill" onclick="limSong=Math.min(${{all.length}}, limSong+13);renderSongsList();hydrateMusicCovers()">${{t("show_more")}} (${{all.length - limSong}})</button>` : ""}}
      ${{limSong > 12 ? `<button class="pill" onclick="limSong=12;renderSongsList()">${{t("show_less")}}</button>` : ""}}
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
      ${{limCh < all.length ? `<button class="pill" onclick="limCh=Math.min(${{all.length}}, limCh+13);renderChannelsList()">${{t("show_more")}} (${{all.length - limCh}})</button>` : ""}}
      ${{limCh > 12 ? `<button class="pill" onclick="limCh=12;renderChannelsList()">${{t("show_less")}}</button>` : ""}}
    </div>` : "");
}}

function renderQuizOnly() {{
  const el = document.getElementById("quiz-panel");
  if (!el) return;
  const sc = Object.entries(quizAns).filter(([k, v]) => quizItems[k]?.ans === v).length;
  el.innerHTML = `<div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;margin-bottom:14px">
    <div>
      <h2 class="display" style="font-size:1.55rem;margin:0">${{t("trivia_h")}}</h2>
      <div class="muted" style="font-size:0.8rem">Questions pull from your videos, tracks, and listening habits (${{quizPool.length}} in pool).</div>
    </div>
    <div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center">
      <span class="pill">${{t("score")}}: ${{sc}} / ${{quizItems.length}}</span>
      <button class="pill" onclick="retryQuizRound()">${{t("try_again")}}</button>
      <button class="pill active" onclick="newQuizRound()">${{t("new_round")}}</button>
    </div>
  </div>
  <div class="grid-2">${{quizItems.map((q, qi) => {{
    const p = quizAns[qi];
    const isRight = p !== undefined && p === q.ans;
    const fb = p === undefined ? "" : (isRight
      ? `<div style="font-size:0.78rem;color:#64d2e8;font-weight:700;margin-top:8px">✓ ${{t("correct")}}</div>`
      : `<div style="font-size:0.78rem;color:#94a3b8;margin-top:8px">✕ ${{t("wrong_feedback")}} <b style="color:#edf2f8">${{esc(q.opts[q.ans])}}</b></div>`);
    return `<div style="background:var(--card-2);border:1px solid var(--border);border-radius:14px;padding:14px;min-width:0">
      <div style="font-weight:700;font-size:0.88rem;margin-bottom:10px">${{qi+1}}. ${{esc(q.q)}}</div>
      ${{q.opts.map((o, oi) => {{
        let st = "background:rgba(148,192,240,0.05);border:1px solid var(--border);color:var(--ink)";
        let badge = "";
        if (p !== undefined) {{
          if (oi === q.ans) {{
            st = "background:rgba(56,189,248,0.26);border:2px solid #64d2e8;box-shadow:0 0 0 1px rgba(100,210,232,0.35);font-weight:700;color:var(--ink)";
            badge = `<span class="quiz-badge-ok">✓ ${{t("correct")}}</span>`;
          }} else if (oi === p) {{
            st = "background:rgba(148,163,184,0.22);border:2px dashed #94a3b8;color:#cbd5e1;text-decoration:line-through";
            badge = `<span class="quiz-badge-no">✕ ${{t("your_pick")}}</span>`;
          }} else {{
            st = "opacity:0.42;background:rgba(148,192,240,0.02);border:1px solid var(--border);color:var(--muted)";
          }}
        }}
        return `<button class="quiz-opt" ${{p !== undefined ? 'disabled' : ''}} onclick="quizAns[${{qi}}]=${{oi}};renderQuizOnly()" style="${{st}}"><span class="quiz-opt-txt">${{esc(o)}}</span>${{badge}}</button>`;
      }}).join("")}}
      ${{fb}}
    </div>`;
  }}).join("")}}</div>`;
}}

function render() {{
  const {{ base, yt, ytm, da, topics, niches, notInto, loyalty, subp, binges, rankMovement, profile, blurb, spanLabel }} = activeData();
  const yrs = availableYears();
  const chaps = t("chaps");

  document.getElementById("sbars").innerHTML = chaps.map((c, i) => `<button class="sbar ${{i===idx?'active':(i<idx?'done':'')}}" onclick="idx=${{i}};render()" title="${{esc(c)}}" aria-label="${{esc(c)}}"></button>`).join("");
  document.getElementById("cpills").innerHTML = chaps.map((c, i) => `<button class="pill ${{i===idx?'active':''}}" onclick="idx=${{i}};render()">${{esc(c)}}</button>`).join("");
  const canAudit = !BUNDLE.all.meta?.shareable_redacted && !!BUNDLE.all.privacy_audit;
  const abSlot = document.getElementById("audit-btn-slot");
  if (abSlot) {{
    abSlot.innerHTML = canAudit
      ? `<button class="pill ${{showAudit?'shorts-on':''}}" id="audit-btn" onclick="showAudit=!showAudit;render()">${{showAudit?t('audit_on'):t('audit_off')}}</button>`
      : "";
  }}
  const sb = document.getElementById("shorts-btn");
  sb.className = `pill ${{noShorts?'shorts-on':''}}`;
  sb.textContent = noShorts ? t("no_shorts_on") : t("no_shorts_off");

  document.getElementById("yr-pills").innerHTML =
    `<span class="muted" style="font-size:0.78rem;margin-right:4px">${{t("year")}}</span>` +
    `<button class="pill ${{selYear==='all'?'yr-active':''}}" onclick="selYear='all';resetQuiz();render()">${{t("all_years")}}</button>` +
    yrs.map(y => `<button class="pill ${{selYear===y?'yr-active':''}}" onclick="selYear='${{y}}';resetQuiz();render()">${{y}}</button>`).join("");

  document.getElementById("hidden-note").innerHTML = HIDDEN_CHANNELS.size
    ? `${{HIDDEN_CHANNELS.size}} hidden &middot; <button class="pill" style="padding:3px 9px;font-size:0.74rem" onclick="unhideAll()">${{t("restore")}}</button>`
    : "";

  const st = document.getElementById("stage");
  const auditHtml = (canAudit && showAudit) ? renderAuditPanel() : "";
  const topA = ytm.top_creators?.[0] || {{creator:"No music data",plays:0}};
  const topC = yt.top_creators?.[0] || {{creator:"No video data",plays:0}};
  const totHrs = Math.round((yt.content_1x_hours || 0) + (ytm.wall_hours || 0));

  let bodyHtml = "";
  if (idx === 0) {{
    bodyHtml = `<div class="panel">
      <div class="hero-grid">
        <div>
          <div class="muted" style="font-size:0.84rem;font-weight:600;margin-bottom:8px">${{esc(spanLabel)}}</div>
          <h1 class="display" style="font-size:clamp(2rem,4.4vw,3.15rem);margin:0 0 14px">
            ~${{totHrs.toLocaleString()}} hours across YouTube and Music
          </h1>
          <p class="muted" style="font-size:0.95rem;max-width:560px;margin:0 0 16px">${{esc(blurb)}}</p>
          ${{topics.length ? `<div style="display:flex;flex-wrap:wrap;gap:8px">
            ${{topics.slice(0,4).map(tp => `<button class="topic-chip" style="cursor:pointer" onclick="idx=3;render()">${{esc(tp.name)}} <span style="opacity:.75">${{tp.share_pct}}%</span></button>`).join("")}}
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
          <div class="stat-label">${{t("avg_active_day")}}</div>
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
    bodyHtml = `<div class="panel">
      <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;margin-bottom:18px">
        <h2 class="display" style="font-size:1.65rem;margin:0">${{t("top_bands")}} (${{esc(spanLabel)}})</h2>
        <input id="q-art" class="search-inp" value="${{esc(qArt)}}" placeholder="Search artists..." />
      </div>
      <div id="artists-list"></div>
    </div>
    <div class="panel">
      <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;margin-bottom:16px">
        <h3 class="display" style="font-size:1.4rem;margin:0">${{t("most_songs")}}</h3>
        <input id="q-song" class="search-inp" value="${{esc(qSong)}}" placeholder="Search songs..." />
      </div>
      <div id="songs-list"></div>
    </div>`;
    st.innerHTML = auditHtml + bodyHtml;
    renderArtistsList();
    renderSongsList();
    document.getElementById("q-art").addEventListener("input", e => {{ qArt = e.target.value; renderArtistsList(); hydrateMusicCovers(); }});
    document.getElementById("q-song").addEventListener("input", e => {{ qSong = e.target.value; renderSongsList(); hydrateMusicCovers(); }});
  }} else if (idx === 2) {{
    bodyHtml = `<div class="panel">
      <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;margin-bottom:6px">
        <h2 class="display" style="font-size:1.65rem;margin:0">${{noShorts?t("top_channels"):t("all_channels")}} (${{esc(spanLabel)}})</h2>
        <input id="q-ch" class="search-inp" value="${{esc(qCh)}}" placeholder="Search channels..." />
      </div>
      <div class="muted" style="font-size:0.83rem;margin-bottom:16px">Click any channel to see its top videos, yearly breakdown, and links.</div>
      <div id="channels-list"></div>
    </div>`;
    st.innerHTML = auditHtml + bodyHtml;
    renderChannelsList();
    document.getElementById("q-ch").addEventListener("input", e => {{ qCh = e.target.value; renderChannelsList(); }});
  }} else if (idx === 3) {{
    const hrs = Array.from({{length:24}}, (_, h) => [yt.hourly_plays?.[h]||0, ytm.hourly_plays?.[h]||0]);
    const maxH = Math.max(1, ...hrs.map(x => x[0]+x[1]));
    const [curYt, curYtm] = hrs[selHr];
    const wdOrder = ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"];
    const wds = wdOrder.map(d => [d, yt.weekday_plays?.[d]||0, ytm.weekday_plays?.[d]||0]);
    const maxWd = Math.max(1, ...wds.map(x => x[1]+x[2]));
    const eras = [...(yt.micro_eras||[]), ...(ytm.micro_eras||[])].sort((a,b)=>b.start.localeCompare(a.start)).slice(0,9);
    const maxTopicH = Math.max(1, ...topics.map(tp => tp.wall_hours || 0));
    const shownTopics = topics.slice(0, limTopics);
    const shownNiches = niches.slice(0, limNiches);
    const lrt = (selYear === "all") ? (base.long_running_topics || []) : [];

    // Video length & duration distribution (by hours watched in each category)
    const durBucketsOrder = ["<1m","1-5m","5-15m","15-30m","30m+"];
    const durBH = yt.duration_bucket_hours || {{}};
    const totDurBH = Math.max(0.01, durBucketsOrder.reduce((s, k) => s + (durBH[k] || 0), 0));
    const maxDurBH = Math.max(0.01, ...durBucketsOrder.map(k => durBH[k] || 0));
    const topDurEntry = durBucketsOrder.map(k => [k, durBH[k] || 0]).sort((a,b) => b[1]-a[1])[0] || ["—", 0];
    const avgLenEntries = selYear === "all"
      ? Object.entries(yt.avg_duration_by_year || {{}})
      : Object.entries(yt.avg_duration_by_month || {{}}).slice(-12);
    const maxAvgLen = Math.max(1, ...avgLenEntries.map(x => x[1] || 0));

    // Watch time & Shorts trend by year (all years, >= 2 yrs)
    const ytByYr = base.youtube?.by_year || {{}};
    const ytmByYr = base.youtube_music?.by_year || {{}};
    const trendYrs = Array.from(new Set([...Object.keys(ytByYr), ...Object.keys(ytmByYr)])).sort();
    const maxYrHrs = Math.max(1, ...trendYrs.map(y => (ytByYr[y]?.wall_hours || 0) + (ytmByYr[y]?.wall_hours || 0)));
    const sByYr = base.shorts_impact?.shorts_by_year || {{}};
    const hasAnyShorts = Object.values(sByYr).some(x => (x.shorts || 0) > 0);

    // Loyalty & Subscriptions (uses year-scoped subp from activeData)
    const loyByYr = Object.entries(loyalty.by_year || {{}}).sort((a,b) => a[0].localeCompare(b[0]));
    const maxLoyCh = Math.max(1, ...loyByYr.map(([,v]) => (v.new_channels||0) + (v.returning_channels||0)));
    const mainstays = (selYear === "all") ? (loyalty.mainstays || []) : [];
    const faded = (selYear === "all") ? (loyalty.faded_favorites || []) : [];

    bodyHtml = `<div class="panel">
      <h2 class="display" style="font-size:1.6rem;margin:0 0 14px">${{t("into_h")}} (${{esc(spanLabel)}})</h2>
      ${{shownTopics.length ? `<div class="grid-2">${{shownTopics.map(tp => {{
        const isExp = expandedTopics.has(tp.name);
        const canExp = (tp.top_channels?.length > 2) || (tp.sample_titles?.length > 2);
        const lonLbl = (tp.active_years >= 2 && tp.first_year && tp.last_year) ? `${{tp.first_year}}-${{tp.last_year}} &middot; ${{tp.active_years}} yrs` : "";
        const chShown = isExp ? (tp.top_channels || []).slice(0, 6) : (tp.top_channels || []).slice(0, 2);
        const titShown = isExp ? (tp.sample_titles || []).slice(0, 6) : (tp.sample_titles || []).slice(0, 2);
        const yrEntries = Object.entries(tp.by_year || {{}}).sort((a,b) => a[0].localeCompare(b[0]));
        return `<div style="background:var(--card-2);border:1px solid var(--border);border-radius:14px;padding:15px 16px;min-width:0">
          <div style="display:flex;justify-content:space-between;align-items:baseline;gap:8px;flex-wrap:wrap">
            <div style="font-weight:700;font-size:0.98rem">${{esc(tp.name)}}</div>
            <span style="color:var(--blue-light);font-weight:700;font-size:0.8rem;flex-shrink:0">${{tp.share_pct}}% &bull; ~${{tp.wall_hours}}h</span>
          </div>
          ${{lonLbl ? `<div style="margin-top:5px"><span class="longevity-chip">${{lonLbl}}</span></div>` : ""}}
          <div style="height:6px;background:rgba(148,192,240,0.1);border-radius:99px;overflow:hidden;margin:8px 0 10px">
            <div style="height:100%;width:${{Math.max(4, Math.round((tp.wall_hours||0)/maxTopicH*100))}}%;background:var(--blue)"></div>
          </div>
          <div style="font-size:0.82rem;margin-bottom:8px">${{esc(tp.summary)}}</div>
          ${{tp.subtopics?.length ? `<div style="display:flex;flex-wrap:wrap;gap:5px;margin-bottom:8px">${{tp.subtopics.map(sw => `<span class="sub-chip">${{esc(sw)}}</span>`).join("")}}</div>` : ""}}
          ${{isExp && chShown.length ? `<div style="margin-bottom:8px;font-size:0.76rem"><b class="muted">Channels:</b> ${{chShown.map(c => `<span class="sub-chip" style="color:var(--ink);margin:2px 4px 2px 0">${{esc(c)}}</span>`).join("")}}</div>` : ""}}
          ${{titShown.length ? `<div style="display:flex;flex-direction:column;gap:4px">
            ${{titShown.map(s => `<div class="muted truncate" style="font-size:0.75rem">&ldquo;${{esc(s.title)}}&rdquo;</div>`).join("")}}
          </div>` : ""}}
          ${{isExp && yrEntries.length ? `<div style="display:flex;flex-wrap:wrap;gap:5px;margin-top:8px">${{yrEntries.map(([y,cnt]) => `<span class="sub-chip">${{esc(y)}}: <b style="color:var(--ink)">${{cnt}}</b></span>`).join("")}}</div>` : ""}}
          ${{canExp ? `<button class="detail-toggle" onclick="toggleTopic('${{tp.name.replace(/'/g,"\\'")}}')">${{isExp ? t("less") : t("more_details")}}</button>` : ""}}
        </div>`;
      }}).join("")}}</div>` : `<div class="muted">Not enough non-Short videos in ${{esc(spanLabel)}} to group into topics.</div>`}}
      ${{topics.length > 6 ? `<div class="more-row">
        ${{limTopics < topics.length ? `<button class="pill" onclick="limTopics=Math.min(${{topics.length}}, limTopics+6);render()">${{t("show_more")}} (${{topics.length - limTopics}})</button>` : ""}}
        ${{limTopics > 6 ? `<button class="pill" onclick="limTopics=6;render()">${{t("show_less")}}</button>` : ""}}
      </div>` : ""}}
    </div>
    ${{lrt.length ? `<div class="panel">
      <h3 class="display" style="font-size:1.35rem;margin:0 0 6px">${{t("long_run_h")}}</h3>
      <div class="muted" style="font-size:0.8rem;margin-bottom:14px">Topics and niches active across two or more years.</div>
      <div class="grid-3">${{lrt.map(x => `<div style="background:var(--card-2);border:1px solid var(--border);border-radius:14px;padding:12px 14px;min-width:0">
        <div style="display:flex;justify-content:space-between;align-items:baseline;gap:6px">
          <div style="font-weight:700;font-size:0.9rem" class="truncate">${{esc(x.name)}}</div>
          <span class="longevity-chip">${{x.first_year}}-${{x.last_year}}</span>
        </div>
        <div class="muted" style="font-size:0.76rem;margin-top:4px">${{x.active_years}} yrs &bull; ~${{x.wall_hours}}h &bull; ${{x.plays}} plays &bull; peak ${{x.peak_year}}</div>
      </div>`).join("")}}</div>
    </div>` : ""}}
    ${{shownNiches.length ? `<div class="panel">
      <h3 class="display" style="font-size:1.35rem;margin:0 0 6px">${{t("niches_h")}}</h3>
      <div class="muted" style="font-size:0.8rem;margin-bottom:14px">More specific pockets inside your ${{esc(spanLabel)}} watch history.</div>
      <div class="grid-3">${{shownNiches.map(n => {{
        const lonLbl = (n.active_years >= 2 && n.first_year && n.last_year) ? `${{n.first_year}}-${{n.last_year}} &middot; ${{n.active_years}} yrs` : "";
        return `<div style="background:var(--card-2);border:1px solid var(--border);border-radius:14px;padding:13px 15px;min-width:0">
          <div style="display:flex;justify-content:space-between;align-items:baseline;gap:8px">
            <div style="font-weight:700;font-size:0.92rem">${{esc(n.name)}}</div>
            <span style="color:var(--ice);font-weight:700;font-size:0.76rem;flex-shrink:0">~${{n.wall_hours}}h</span>
          </div>
          <div style="display:flex;flex-wrap:wrap;gap:5px;margin-top:5px">
            ${{lonLbl ? `<span class="longevity-chip">${{lonLbl}}</span>` : ""}}
            ${{n.source === "discovered" ? `<span class="disc-chip">Discovered</span>` : ""}}
          </div>
          <div class="muted" style="font-size:0.77rem;margin:5px 0 6px">${{n.plays}} plays${{n.top_channels?.length ? ` &bull; ${{esc(n.top_channels.slice(0,2).join(", "))}}` : ""}}</div>
          ${{n.sample_title ? `<div class="muted truncate" style="font-size:0.74rem">&ldquo;${{esc(n.sample_title)}}&rdquo;</div>` : ""}}
        </div>`;
      }}).join("")}}</div>
      ${{niches.length > 6 ? `<div class="more-row">
        ${{limNiches < niches.length ? `<button class="pill" onclick="limNiches=Math.min(${{niches.length}}, limNiches+6);render()">${{t("show_more")}} (${{niches.length - limNiches}})</button>` : ""}}
        ${{limNiches > 6 ? `<button class="pill" onclick="limNiches=6;render()">${{t("show_less")}}</button>` : ""}}
      </div>` : ""}}
    </div>` : ""}}
    ${{notInto.length ? `<div class="panel">
      <h3 class="display" style="font-size:1.35rem;margin:0 0 6px">${{t("not_into_h")}}</h3>
      <div class="muted" style="font-size:0.8rem;margin-bottom:14px">Mainstream categories with under 0.5% of your ${{noShorts ? "non-Short plays" : "plays"}} in ${{esc(spanLabel)}}.</div>
      <div style="display:flex;flex-wrap:wrap;gap:8px">${{notInto.map(x => `<span class="sub-chip" style="padding:6px 12px;font-size:0.79rem;color:var(--ink)">${{esc(x.name)}} <span class="muted">(${{x.share_pct}}%)</span></span>`).join("")}}</div>
    </div>` : ""}}
    <div class="panel">
      <h3 class="display" style="font-size:1.35rem;margin:0 0 12px">${{t("len_h")}} (${{esc(spanLabel)}})</h3>
      <div class="stat-strip" style="margin-top:0;padding-top:0;border-top:none;margin-bottom:16px">
        <div class="stat-box"><div class="stat-label">Avg video length</div><div class="stat-val" style="color:var(--ice)">${{yt.avg_duration_min ?? 0}} min</div><div class="stat-sub">Estimated from session gaps</div></div>
        <div class="stat-box"><div class="stat-label">Top length bucket</div><div class="stat-val" style="color:var(--blue-light)">${{esc(topDurEntry[0])}}</div><div class="stat-sub">${{Math.round(topDurEntry[1] / totDurBH * 100)}}% of hours (${{topDurEntry[1]}}h)</div></div>
      </div>
      <div class="grid-2">
        <div style="background:var(--card-2);border:1px solid var(--border);border-radius:14px;padding:14px;min-width:0">
          <div style="font-size:0.82rem;font-weight:700;margin-bottom:4px">Average length over time</div>
          <div class="muted" style="font-size:0.74rem;margin-bottom:6px">${{selYear === "all" ? "Minutes per play by year" : "Minutes per play by month"}}</div>
          ${{avgLenEntries.length ? `<div class="mini-bar-wrap">${{avgLenEntries.map(([lbl, val]) => {{
            const hPct = Math.max(8, Math.round((val || 0) / maxAvgLen * 100));
            return `<div class="mini-bar-col">
              <div class="mini-bar-val">${{val}}</div>
              <div style="width:100%;max-width:34px;height:${{hPct}}%;background:var(--ice);border-radius:4px 4px 0 0"></div>
              <div class="mini-bar-lbl">${{esc(selYear === "all" ? lbl : lbl.slice(5))}}</div>
            </div>`;
          }}).join("")}}</div>` : `<div class="muted" style="font-size:0.78rem">No duration data yet.</div>`}}
        </div>
        <div style="background:var(--card-2);border:1px solid var(--border);border-radius:14px;padding:14px;min-width:0">
          <div style="font-size:0.82rem;font-weight:700;margin-bottom:8px">Duration distribution (hours watched)</div>
          ${{durBucketsOrder.map(k => {{
            const hrsVal = durBH[k] || 0;
            const pct = Math.round(hrsVal / totDurBH * 100);
            const wPct = hrsVal ? Math.max(3, Math.round(hrsVal / maxDurBH * 100)) : 0;
            return `<div style="display:flex;align-items:center;gap:8px;font-size:0.78rem;margin:7px 0">
              <span style="width:48px;color:var(--muted);flex-shrink:0">${{k}}</span>
              <div style="flex:1;height:9px;background:rgba(148,192,240,0.1);border-radius:99px;overflow:hidden"><div style="height:100%;width:${{wPct}}%;background:var(--blue)"></div></div>
              <span style="width:86px;text-align:right;flex-shrink:0"><b>${{pct}}%</b> <span class="muted">(${{hrsVal}}h)</span></span>
            </div>`;
          }}).join("")}}
        </div>
      </div>
    </div>
    ${{(selYear === "all" && trendYrs.length >= 2) ? `<div class="panel">
      <h3 class="display" style="font-size:1.35rem;margin:0 0 12px">${{t("trend_h")}}</h3>
      <div class="grid-2">
        <div style="background:var(--card-2);border:1px solid var(--border);border-radius:14px;padding:14px;min-width:0">
          <div style="font-size:0.82rem;font-weight:700;margin-bottom:4px">Yearly watch time (hours)</div>
          <div class="muted" style="font-size:0.74rem;margin-bottom:6px">YouTube (ice) and YT Music (blue)</div>
          <div class="mini-bar-wrap">${{trendYrs.map(y => {{
            const yh = ytByYr[y]?.wall_hours || 0;
            const mh = ytmByYr[y]?.wall_hours || 0;
            const tot = yh + mh;
            const hPct = tot ? Math.max(8, Math.round(tot / maxYrHrs * 100)) : 0;
            const yp = Math.round(yh / Math.max(0.1, tot) * 100);
            return `<div class="mini-bar-col">
              <div class="mini-bar-val">${{Math.round(tot)}}h</div>
              <div style="width:100%;max-width:40px;height:${{hPct}}%;border-radius:4px 4px 0 0;overflow:hidden">
                <div style="height:${{100-yp}}%;background:var(--blue)"></div>
                <div style="height:${{yp}}%;background:var(--ice)"></div>
              </div>
              <div class="mini-bar-lbl">${{esc(y)}}</div>
            </div>`;
          }}).join("")}}</div>
        </div>
        ${{hasAnyShorts ? `<div style="background:var(--card-2);border:1px solid var(--border);border-radius:14px;padding:14px;min-width:0">
          <div style="font-size:0.82rem;font-weight:700;margin-bottom:4px">Shorts % vs. Long-form %</div>
          <div class="muted" style="font-size:0.74rem;margin-bottom:6px">Shorts (light blue) and Long-form (deep blue)</div>
          <div class="mini-bar-wrap">${{Object.entries(sByYr).sort((a,b)=>a[0].localeCompare(b[0])).map(([y, sv]) => {{
            const sp = Math.round(sv.shorts_pct || 0);
            return `<div class="mini-bar-col">
              <div class="mini-bar-val">${{sp}}%</div>
              <div style="width:100%;max-width:40px;height:100%;border-radius:4px 4px 0 0;overflow:hidden;border:1px solid var(--border)">
                <div style="height:${{100-sp}}%;background:var(--blue-deep)"></div>
                <div style="height:${{sp}}%;background:var(--blue-light)"></div>
              </div>
              <div class="mini-bar-lbl">${{esc(y)}}</div>
            </div>`;
          }}).join("")}}</div>
        </div>` : ""}}
      </div>
    </div>` : ""}}
    ${{(loyalty.unique_channels || subp.has_subscriptions) ? `<div class="panel">
      <h3 class="display" style="font-size:1.35rem;margin:0 0 12px">${{t("loy_h")}} (${{esc(spanLabel)}})</h3>
      <div class="stat-strip" style="margin-top:0;padding-top:0;border-top:none;margin-bottom:14px">
        <div class="stat-box"><div class="stat-label">Creator loyalty</div><div class="stat-val" style="color:var(--blue-light)">${{loyalty.repeat_creator_share_pct ?? 0}}%</div><div class="stat-sub">${{esc(loyalty.loyalty_label || "")}} (5+ plays)</div></div>
        <div class="stat-box"><div class="stat-label">Top 10 channels</div><div class="stat-val" style="color:var(--ice)">${{loyalty.top10_channel_plays_pct ?? 0}}%</div><div class="stat-sub">${{loyalty.top10_channel_hours_pct ?? 0}}% of watch hours</div></div>
        <div class="stat-box"><div class="stat-label">Unique channels</div><div class="stat-val">${{(loyalty.unique_channels || 0).toLocaleString()}}</div></div>
        ${{subp.has_subscriptions ? `<div class="stat-box"><div class="stat-label">From subscriptions</div><div class="stat-val" style="color:var(--blue)">${{subp.subscribed_plays_pct ?? 0}}%</div><div class="stat-sub">${{subp.subscribed_hours_pct ?? 0}}% of hours</div></div>` : ""}}
      </div>
      ${{subp.has_subscriptions ? `<div style="background:var(--card-2);border:1px solid var(--border);border-radius:14px;padding:13px 15px;margin-bottom:14px">
        <div style="display:flex;justify-content:space-between;font-size:0.78rem;font-weight:600">
          <span style="color:var(--blue-light)">Subscribed: ${{subp.subscribed_plays_pct ?? 0}}% (${{(subp.subscribed_plays || 0).toLocaleString()}} plays)</span>
          <span style="color:var(--ice)">Discovery: ${{Math.max(0, Math.round((100 - (subp.subscribed_plays_pct || 0)) * 10) / 10)}}% (${{(subp.unsubscribed_plays || 0).toLocaleString()}} plays)</span>
        </div>
        <div class="two-tone-bar">
          <div style="width:${{subp.subscribed_plays_pct ?? 0}}%;background:var(--blue)"></div>
          <div style="flex:1;background:var(--ice);opacity:0.65"></div>
        </div>
        <div class="muted" style="font-size:0.76rem">
          ${{(subp.subscribed_zero_watches || []).length}} subscribed channels with 0 watches.${{subp.top_unsubscribed_binges?.[0] ? ` Most watched unsubscribed channel: ${{esc(subp.top_unsubscribed_binges[0].channel)}} (${{subp.top_unsubscribed_binges[0].plays}} plays).` : ""}}
        </div>
      </div>` : ""}}
      ${{(selYear === "all" && loyByYr.length >= 2) ? `<div style="background:var(--card-2);border:1px solid var(--border);border-radius:14px;padding:14px;margin-bottom:14px">
        <div style="font-size:0.82rem;font-weight:700;margin-bottom:4px">New vs. returning channels by year</div>
        <div class="muted" style="font-size:0.74rem;margin-bottom:6px">Returning (blue) and New (ice)</div>
        <div class="mini-bar-wrap">${{loyByYr.map(([y, v]) => {{
          const tot = (v.new_channels || 0) + (v.returning_channels || 0);
          const hPct = tot ? Math.max(8, Math.round(tot / maxLoyCh * 100)) : 0;
          const rp = Math.round((v.returning_channels || 0) / Math.max(1, tot) * 100);
          return `<div class="mini-bar-col">
            <div class="mini-bar-val">${{v.returning_plays_pct}}%</div>
            <div style="width:100%;max-width:40px;height:${{hPct}}%;border-radius:4px 4px 0 0;overflow:hidden">
              <div style="height:${{100-rp}}%;background:var(--ice)"></div>
              <div style="height:${{rp}}%;background:var(--blue)"></div>
            </div>
            <div class="mini-bar-lbl">${{esc(y)}}</div>
          </div>`;
        }}).join("")}}</div>
      </div>` : ""}}
      ${{(mainstays.length || faded.length) ? `<div class="grid-2">
        ${{mainstays.length ? `<div style="background:var(--card-2);border:1px solid var(--border);border-radius:14px;padding:13px 15px;min-width:0">
          <div style="font-size:0.82rem;font-weight:700;margin-bottom:8px">Multi-year mainstays</div>
          <div style="display:flex;flex-direction:column;gap:5px">${{mainstays.slice(0,6).map(m => `<div style="display:flex;justify-content:space-between;gap:8px;font-size:0.78rem">
            <span class="truncate"><b>${{esc(m.creator)}}</b></span>
            <span class="muted" style="flex-shrink:0">${{m.first_year}}-${{m.last_year}} &middot; ${{m.plays}}</span>
          </div>`).join("")}}</div>
        </div>` : ""}}
        ${{faded.length ? `<div style="background:var(--card-2);border:1px solid var(--border);border-radius:14px;padding:13px 15px;min-width:0">
          <div style="font-size:0.82rem;font-weight:700;margin-bottom:8px">Faded favorites</div>
          <div style="display:flex;flex-direction:column;gap:5px">${{faded.slice(0,6).map(f => `<div style="display:flex;justify-content:space-between;gap:8px;font-size:0.78rem">
            <span class="truncate"><b>${{esc(f.creator)}}</b></span>
            <span class="muted" style="flex-shrink:0">peak ${{f.peak_year}} &middot; ${{f.plays}}</span>
          </div>`).join("")}}</div>
        </div>` : ""}}
      </div>` : ""}}
    </div>` : ""}}
    <div class="panel">
      <h3 class="display" style="font-size:1.4rem;margin:0 0 14px">${{t("rhythm_h")}} (${{esc(spanLabel)}})</h3>
      <div class="stat-strip" style="margin-top:0;padding-top:0;border-top:none;margin-bottom:18px">
        <div class="stat-box"><div class="stat-label">Combined / active day</div><div class="stat-val" style="color:var(--blue-light)">${{da.combined_hours_per_active_day||0}}h</div><div class="stat-sub">${{da.combined_hours_per_calendar_day||0}}h / calendar day</div></div>
        <div class="stat-box"><div class="stat-label">YouTube / active day</div><div class="stat-val" style="color:var(--ice)">${{da.youtube_wall_hours_per_active_day||0}}h</div><div class="stat-sub">${{da.youtube_content_1x_hours_per_active_day||0}}h at 1x speed</div></div>
        <div class="stat-box"><div class="stat-label">YT Music / active day</div><div class="stat-val">${{da.youtube_music_hours_per_active_day||0}}h</div><div class="stat-sub">${{ytm.active_days||0}} active music days</div></div>
        <div class="stat-box"><div class="stat-label">Busiest hour</div><div class="stat-val" style="color:var(--blue)">${{esc(da.peak_hour_label||'—')}}</div><div class="stat-sub">Combined plays</div></div>
      </div>
      <div class="grid-2" style="align-items:end">
        <div style="min-width:0">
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
            <b>${{String(selHr).padStart(2,'0')}}:00-${{String((selHr+1)%24).padStart(2,'0')}}:00</b>
            <span><b style="color:var(--ice)">YouTube: ${{curYt.toLocaleString()}}</b> &bull; <b style="color:var(--blue-light)">YT Music: ${{curYtm.toLocaleString()}}</b></span>
          </div>
        </div>
        <div style="background:var(--card-2);border:1px solid var(--border);border-radius:14px;padding:14px;min-width:0">
          <div style="font-size:0.82rem;font-weight:700;margin-bottom:4px">${{t("wd_h")}}</div>
          <div class="muted" style="font-size:0.74rem;margin-bottom:6px">Mon-Sun plays (YouTube ice, YT Music blue)</div>
          <div class="mini-bar-wrap" style="height:122px">${{wds.map(([d, yv, mv]) => {{
            const tot = yv + mv;
            const hPct = tot ? Math.max(8, Math.round(tot / maxWd * 100)) : 0;
            const yp = Math.round(yv / Math.max(1, tot) * 100);
            return `<div class="mini-bar-col">
              <div class="mini-bar-val">${{tot}}</div>
              <div style="width:100%;max-width:34px;height:${{hPct}}%;border-radius:4px 4px 0 0;overflow:hidden">
                <div style="height:${{100-yp}}%;background:var(--blue)"></div>
                <div style="height:${{yp}}%;background:var(--ice)"></div>
              </div>
              <div class="mini-bar-lbl">${{d}}</div>
            </div>`;
          }}).join("")}}</div>
        </div>
      </div>
    </div>
    ${{eras.length ? `<div class="panel">
      <h3 class="display" style="font-size:1.3rem;margin:0 0 6px">Short phases</h3>
      <div class="muted" style="font-size:0.8rem;margin-bottom:12px">Creators or bands where most plays happened inside a single month.</div>
      <div class="grid-3">${{eras.map(e => `<div style="background:var(--card-2);border:1px solid var(--border);border-radius:14px;padding:12px 14px">
        <div style="font-size:0.74rem;color:var(--blue-light);font-weight:700">${{esc(e.start)}} to ${{esc(e.end)}}</div>
        <div style="font-weight:700;font-size:0.94rem;margin:4px 0">${{esc(e.creator)}}</div>
        <div class="muted" style="font-size:0.78rem">${{e.burst_plays}} of ${{e.total_plays}} plays (${{e.concentration}}%)</div></div>`).join("")}}</div>
    </div>` : ""}}
    ${{(selYear === "all" && (rankMovement?.years || []).length >= 2) ? `<div class="panel">
      <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;margin-bottom:10px">
        <h3 class="display" style="font-size:1.35rem;margin:0">${{t("bump_h")}}</h3>
        <div class="pills">
          <button class="pill ${{bumpKind==='channels'?'active':''}}" onclick="bumpKind='channels';render()">${{t("channels")}}</button>
          <button class="pill ${{bumpKind==='artists'?'active':''}}" onclick="bumpKind='artists';render()">${{t("artists")}}</button>
          <button class="pill ${{bumpKind==='topics'?'active':''}}" onclick="bumpKind='topics';render()">${{t("topics")}}</button>
        </div>
      </div>
      ${{renderBumpChart(rankMovement)}}
    </div>` : ""}}
    ${{((binges?.longest_sessions || []).length || (binges?.rabbit_holes || []).length) ? `<div class="panel">
      <h3 class="display" style="font-size:1.35rem;margin:0 0 12px">${{t("binge_h")}} (${{esc(spanLabel)}})</h3>
      <div class="grid-2">
        ${{(binges?.longest_sessions || []).length ? `<div style="background:var(--card-2);border:1px solid var(--border);border-radius:14px;padding:13px 15px;min-width:0">
          <div style="font-size:0.82rem;font-weight:700;margin-bottom:8px">Longest sessions</div>
          ${{binges.longest_sessions.map(s => `<div style="display:flex;justify-content:space-between;gap:8px;font-size:0.78rem;padding:4px 0;border-bottom:1px solid var(--border)">
            <span class="truncate"><b>${{esc(s.date)}}</b> (${{esc(s.start_time)}}-${{esc(s.end_time)}})</span>
            <span class="muted" style="flex-shrink:0">${{s.videos}} vids &middot; ${{s.minutes}}m</span>
          </div>`).join("")}}
        </div>` : ""}}
        ${{(binges?.rabbit_holes || []).length ? `<div style="background:var(--card-2);border:1px solid var(--border);border-radius:14px;padding:13px 15px;min-width:0">
          <div style="font-size:0.82rem;font-weight:700;margin-bottom:8px">Rabbit holes</div>
          ${{binges.rabbit_holes.map(r => `<div style="padding:5px 0;border-bottom:1px solid var(--border);font-size:0.77rem">
            <div style="display:flex;justify-content:space-between;gap:8px"><b>${{esc(r.date)}}</b><span class="muted">${{r.videos}} vids &middot; ${{r.minutes}}m</span></div>
            <div class="muted truncate">${{esc((r.topic_chain || []).join(" -> "))}}</div>
          </div>`).join("")}}
        </div>` : ""}}
      </div>
    </div>` : ""}}
    ${{((profile?.language_mix || []).length || (profile?.time_of_day || []).length) ? `<div class="panel">
      <h3 class="display" style="font-size:1.35rem;margin:0 0 12px">${{t("profile_h")}} (${{esc(spanLabel)}})</h3>
      <div class="grid-3">
        ${{(profile.language_mix || []).length ? `<div style="background:var(--card-2);border:1px solid var(--border);border-radius:14px;padding:13px 15px;min-width:0">
          <div style="font-size:0.82rem;font-weight:700;margin-bottom:8px">Language mix</div>
          ${{profile.language_mix.map(l => `<div style="display:flex;justify-content:space-between;font-size:0.78rem;margin:5px 0"><span><b>${{esc(l.lang.toUpperCase())}}</b></span><span class="muted">${{l.share_pct}}% (${{l.wall_hours}}h)</span></div>`).join("")}}
        </div>` : ""}}
        ${{(profile.time_of_day || []).length ? `<div style="background:var(--card-2);border:1px solid var(--border);border-radius:14px;padding:13px 15px;min-width:0">
          <div style="font-size:0.82rem;font-weight:700;margin-bottom:8px">Time of day</div>
          ${{profile.time_of_day.map(s => `<div style="display:flex;justify-content:space-between;font-size:0.78rem;margin:5px 0"><span>${{esc(s.slot)}}</span><span class="muted"><b>${{s.share_pct}}%</b></span></div>`).join("")}}
        </div>` : ""}}
        ${{profile.channel_concentration ? `<div style="background:var(--card-2);border:1px solid var(--border);border-radius:14px;padding:13px 15px;min-width:0">
          <div style="font-size:0.82rem;font-weight:700;margin-bottom:8px">Channel concentration</div>
          <div style="font-size:0.78rem;display:flex;flex-direction:column;gap:5px">
            <div style="display:flex;justify-content:space-between"><span>Top 1</span><b>${{profile.channel_concentration.top1_pct}}%</b></div>
            <div style="display:flex;justify-content:space-between"><span>Top 5</span><b>${{profile.channel_concentration.top5_pct}}%</b></div>
            <div style="display:flex;justify-content:space-between"><span>Top 20</span><b>${{profile.channel_concentration.top20_pct}}%</b></div>
            <div style="display:flex;justify-content:space-between"><span class="muted">Long tail</span><span class="muted">${{profile.channel_concentration.long_tail_pct}}%</span></div>
          </div>
        </div>` : ""}}
      </div>
    </div>` : ""}}`;
    st.innerHTML = auditHtml + bodyHtml;
  }} else if (idx === 4) {{
    const ytM = Object.fromEntries((yt.monthly_champions||[]).map(x=>[x.month,x]));
    const ytmM = Object.fromEntries((ytm.monthly_champions||[]).map(x=>[x.month,x]));
    const allMos = Array.from(new Set([...Object.keys(ytM),...Object.keys(ytmM)])).sort().reverse();
    const shownMos = allMos.slice(0, limMos);
    bodyHtml = `<div class="panel">
      <h2 class="display" style="font-size:1.65rem;margin:0 0 16px">${{t("by_month_h")}} (${{esc(spanLabel)}})</h2>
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
        ${{limMos < allMos.length ? `<button class="pill" onclick="limMos=${{allMos.length}};render()">${{t("show_more")}} (${{allMos.length - limMos}})</button>` : `<button class="pill" onclick="limMos=18;render()">${{t("show_less")}}</button>`}}
      </div>` : ""}}
    </div>`;
    st.innerHTML = auditHtml + bodyHtml;
  }} else {{
    ensureQuiz();
    const deepCuts = [];
    if (yt.peak_days?.[0]) deepCuts.push(["Biggest YouTube day", `${{yt.peak_days[0].date}} (${{yt.peak_days[0].plays}} plays)`]);
    if (ytm.peak_days?.[0]) deepCuts.push(["Biggest music day", `${{ytm.peak_days[0].date}} (${{ytm.peak_days[0].plays}} tracks)`]);
    const topWiped = base.shorts_impact?.shorts_heavy_channels_filtered?.[0];
    if (topWiped) deepCuts.push(["Shorts channel filtered", `${{topWiped.channel}} (${{topWiped.shorts_pct}}% Shorts)`]);
    if (base.youtube_music?.top_replay_ratios?.[0]) deepCuts.push(["Most replayed artist", `${{base.youtube_music.top_replay_ratios[0].creator}} (${{base.youtube_music.top_replay_ratios[0].ratio}}x avg)`]);
    deepCuts.push([t("avg_active_day"), `~${{da.combined_hours_per_active_day||0}}h`]);
    if (yt.longest_streak_days) deepCuts.push(["Longest YouTube streak", `${{yt.longest_streak_days}} days`]);

    bodyHtml = `<div class="panel" id="quiz-panel"></div>
    <div class="panel">
      <div style="font-size:0.84rem;font-weight:700;color:var(--muted);margin-bottom:10px">Quick facts (${{esc(spanLabel)}})</div>
      <div class="grid-3">${{deepCuts.map(([lbl, val]) => `<div style="background:var(--card-2);border:1px solid var(--border);border-radius:12px;padding:10px 12px;min-width:0">
        <div class="muted" style="font-size:0.74rem">${{esc(lbl)}}</div>
        <div class="truncate" style="font-weight:700;font-size:0.86rem;margin-top:2px">${{esc(val)}}</div>
      </div>`).join("")}}</div>
    </div>
    <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px;background:var(--card);border:1px solid var(--border);border-radius:16px;padding:12px 18px;margin-bottom:16px">
      <div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center">
        <span style="font-size:0.84rem;font-weight:600;margin-right:4px">PNG (${{esc(spanLabel)}})</span>
        <button class="pill ${{pngRatio==='4:5'?'yr-active':''}}" onclick="pngRatio='4:5';render()">${{t("ratio_45")}}</button>
        <button class="pill ${{pngRatio==='9:16'?'yr-active':''}}" onclick="pngRatio='9:16';render()">${{t("ratio_916")}}</button>
        <button class="pill ${{pngRatio==='16:9'?'yr-active':''}}" onclick="pngRatio='16:9';render()">${{t("ratio_169")}}</button>
      </div>
      <div style="display:flex;flex-wrap:wrap;gap:6px">
        <button class="pill active" onclick="downloadPng('music')">${{t("dl_music")}}</button>
        <button class="pill shorts-on" onclick="downloadPng('youtube')">${{t("dl_yt")}}</button>
        <button class="pill" onclick="exportCsv()">${{t("export_csv")}}</button>
        <button class="pill" onclick="exportJson()">${{t("export_json")}}</button>
        <button class="pill" onclick="window.print()">${{t("export_pdf")}}</button>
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
          <div><div style="font-size:0.74rem;font-weight:700;color:var(--muted);margin-bottom:6px">${{topics.length?'Top topics':'More channels'}}</div>${{(topics.length ? topics.slice(0,5).map((tp,i)=>`<div class="truncate" style="font-weight:700;font-size:0.86rem">${{i+1}}. ${{esc(tp.name)}}</div>`) : yt.top_creators.slice(5,10).map((c,i)=>`<div class="truncate" style="font-weight:700;font-size:0.86rem">${{i+6}}. ${{esc(c.creator)}}</div>`)).join("")}}</div>
        </div>
        <div style="border-top:1px solid var(--border);padding-top:12px;display:flex;flex-wrap:wrap;justify-content:space-between;align-items:flex-end;gap:8px">
          <div><div style="font-size:0.74rem;font-weight:700;color:var(--muted)">1x video hours</div><div class="display" style="font-size:1.85rem">${{yt.content_1x_hours}} hrs</div></div>
          <div class="muted" style="font-weight:700;font-size:0.82rem">~${{yt.avg_wall_hours_per_active_day||0}}h/day &bull; +${{yt.hours_saved}}h saved</div>
        </div>
      </div>
    </div>`;
    st.innerHTML = auditHtml + bodyHtml;
    renderQuizOnly();
  }}
  if (idx === 0) st.innerHTML = auditHtml + bodyHtml;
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
