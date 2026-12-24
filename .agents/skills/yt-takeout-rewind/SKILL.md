---
name: yt-takeout-rewind
description: Analyze Google Takeout YouTube and YouTube Music exports (.zip, extracted folder, watch-history.json, or default watch-history.html) to build personalizable multi-year YouTube Rewinds, YouTube Music Recaps, year-filtered views, hours/day summaries, specific topic breakdowns, Shorts-excluded leaderboards, speed-adjusted content-hour reports, circadian schedule audits, OSINT privacy checks, and sanitized shareable Takeout zips. Make sure to use this skill whenever a user uploads or references a Google Takeout archive, watch-history.json, watch-history.html, search-history.json, asks for a YouTube Wrapped/Recap/Rewind, or asks whether a Takeout zip is safe to share.
---

# YouTube & YouTube Music Takeout Rewind Skill

Generate personalizable YouTube Rewinds, YouTube Music Recaps, Shorts-vs-Long-Form comparisons, **hours per day** averages, **specific topic breakdowns**, watched-video channel descriptions, privacy/OSINT audits, and sanitized Takeout archives—locally with zero external dependencies and no YouTube Data API key.

This folder (`skills/yt-takeout-rewind/`) is **self-contained**: copy just this folder into your agent config and run `scripts/yt_rewind.py` directly, or clone the full repo for the CLI package (`yt-rewind`) and local zero-upload browser app (`web/index.html`).

## Step 1: Personalize the Recap to the User

Adapt the output format and flags to what the user asked for (or offer these options afterward):

1. **Visuals vs. Text-Only (`graphics` preference):**
   - **No graphics / text-only:** Deliver a plain Markdown report (`analyze`) with summary blurb, hours/day averages, topics table, annual/monthly rankings, and quick facts.
   - **With graphics / interactive UI:** Run `html` to build a clean dark-blue vinyl dashboard featuring:
     - **Year filter** (`All years` + every year) updating Overview, Bands & Songs, YouTube Channels, What I'm Into, By Month, Trivia, and Share Cards.
     - **Overview:** Plain 2-sentence summary naming real topics, daily hours, busiest hour, #1 artist, and #1 channel.
     - **Bands & Songs:** Blue marbled vinyl sleeves (no overlapping discs, no `#number` badges blocking art), strict artist+track cover matching (`iTunes` / `Deezer`), smooth decoupled search, and **Show more** up to 50 items.
     - **YouTube Channels:** Clean clickable channel cards using **non-Short thumbnails only** (or channel logo/avatar), hours watched, watched-video summary, smooth search, **Show more**, and a detail modal with top 5 videos, year bars, links, and a **Hide channel** button. No "Most rewatched videos" section.
     - **What I'm Into:** Three parts updating per year: (1) core topics with subtopic keywords and sample titles, (2) **Smaller & niche interests** (distinctive pockets like lifting science, NBA, archaeology debunks, metal commentary, AI tools), and (3) **What you're not into** (mainstream categories under 0.5% share), followed by hours/day and the 24h clock.
     - **By Month:** Monthly #1 artist & channel cards with **Show all months**.
     - **Trivia & Share:** Dynamic question pool (video-to-channel, song-to-artist, head-to-head matchups, monthly #1, peak year, peak hour, Shorts %, streak) dealt 5 at a time with **Try again** and **New round**, plus overflow-safe HTML & `1080x1350` PNG share cards. No "Sound Town".
2. **Time Split Granularity (`--granularity year | quarter | month`):**
   - Default to annual tables and switch to `--granularity month` (or `quarter`) when monthly or seasonal splits are requested.
3. **Shorts Exclusion (`--exclude-shorts` & `--exclude-channels`):**
   - Always check `shorts_impact` in the JSON output. Detection uses `#short` / `/shorts/` markers, `<=75s` forward gaps, end-of-session swipe detection, known Shorts-first channels (e.g., Sambucha, Zack D. Films), and channel-level ratio profiling (`>=8` plays and `>=60%` rapid/short, or `>=45%` with median gap `<=100s`).
   - Users can also pass `--exclude-channels "ChannelA,ChannelB"` or click **Hide channel** inside any channel modal.
   - Never use `is_short` videos or end-of-session clips as channel cover thumbnails; prioritize videos with active `240–1800s` watch gaps (`creator_long_vids`) first.
4. **Playback Speed Profile (`--speeds en=2.0,pl=2.5,de=1.0`):**
   - Apply the user's typical playback speed(s) per language so **Wall-Clock Hours**, **1x Content Hours** (+ hours saved), and **Hours per Active Day** are accurate.

## Step 2: Writing Rules (WP:AISIGNS Checklist)

Follow Wikipedia's `Wikipedia:Signs of AI writing` guide so every recap reads like a normal person wrote it:

- **No edgy "redditor" banter, hype, or corporate buzzwords.**
- **No significance puffery:** Skip "pivotal", "turning point", "enduring legacy", "reflects broader trends", "crowning achievement".
- **No `-ing` tag-alongs:** Cut trailing phrases like "...highlighting your curiosity..." or "...underscoring your focus...".
- **Skip cliché AI words:** `delve`, `tapestry`, `intricate`, `foster`, `realm`, `beacon`, `underscore`, `vibrant`, `testament`, `boasts`, `showcase`.
- **Use plain verbs:** Say "is" / "are" instead of "serves as" / "acts as".
- **Avoid forced rule-of-three lists** and formulaic transitions.
- **Avoid em-dash overuse.** Use commas, periods, or parentheses instead.
- **Cite real data:** Name actual channels, video titles, songs, topics, and numbers instead of vague filler.

## Step 3: Core Domain Rules

1. **Separate the 4 Streams First:** Regular YouTube videos (`Watched ...`), Community Posts (`Viewed ...` / `/post/`), YouTube Music tracks (`header == "YouTube Music"`, stripping ` - Topic` / `VEVO`), and searches / `Ask Music` prompts. See `references/takeout-quirks-and-schemas.md` for schema/localization details.
2. **Support Both JSON and Default HTML Exports:** Never ask a user to re-export if they left history in default `HTML`; the CLI parses both `.json` and `.html` across EN, PL, DE, ES, FR, IT, and PT.
3. **Never Diagnose Mood From Genres ("The Metalhead Fallacy"):** Heavy, dark, or melancholic music is often used for focus, gym energy, or sonic taste, not sadness. Only use schedule telemetry (overnight quiet gaps, late-night hours) when asked about habits.
4. **Explain Takeout Telemetry Quirks:** Paused watch-history years (reconstruct from `search-history.json`), same-day repeat deduplication, and offline reconnect queue dumps (`<2s` bursts).
5. **Describe Channels From Watched Videos:** Use `derived_bio` (hours, language, recurring keywords, example video) as the primary description and keep Wikipedia blurbs as verified supplemental context only.
6. **Accurate Covers, Blue Vinyl Design & Clean UX:**
   - Score music covers on **both** `artistName` and `trackName`, cleaning `(Official Video)`/`[Lyrics]` noise and penalizing covers/tributes/karaoke. Refuse unrelated artists (never return `results[0]` blindly).
   - Palette: deep ocean blue + dark slate (`#090c12`, `#111622`, `#3b9ae1`, `#7cc4fa`, `#64d2e8`, `#edf2f8`). Avoid neon yellow/lime.
   - Keep rank numbers outside images, wrap vinyl discs in `.vinyl-stage` so they never overlap text, keep search inputs outside re-rendered list containers so typing never glitches, and add `Show more` pagination.
   - Enforce `min-width: 0; overflow: hidden;` inside CSS Grid share cards and `fitText()` + `maxWidth` on Canvas PNG exports.
   - Include **Spotify, YouTube Music, Apple Music, Last.fm, and RYM** links for songs/artists and **YouTube / Sample video** links for channels.
7. **Privacy / OSINT Audit & Sanitization:** Audit `channels/channel.csv`, `live chats.csv`, `playlists.csv` (`Private` playlists), and `search-history.json` before sharing; offer `sanitize` or `html --shareable`.

## Bundled CLI Commands

Run `scripts/yt_rewind.py` using Python 3.10+ stdlib (no `pip install` needed):

```bash
# 1. Structured JSON (includes by_year_detail, daily_averages, major_interests with subtopics, derived_bio, shorts_impact)
python3 scripts/yt_rewind.py analyze /path/to/takeout.zip --tz Europe/Warsaw --speeds en=2.0,pl=2.5,de=1.0 --exclude-shorts --granularity month -o rewind.json

# 2. Text-only Markdown recap (no graphics)
python3 scripts/yt_rewind.py analyze /path/to/takeout.zip --tz Europe/Warsaw --speeds en=2.0,pl=2.5,de=1.0 --exclude-shorts --granularity month -o rewind.md

# 3. Interactive blue-vinyl HTML dashboard (--shareable for friends, --offline for air-gapped runs, --exclude-channels for manual hiding)
python3 scripts/yt_rewind.py html /path/to/takeout.zip --tz Europe/Warsaw --speeds en=2.0,pl=2.5,de=1.0 --shareable -o dashboard.html

# 4. OSINT & circadian schedule audit
python3 scripts/yt_rewind.py audit /path/to/takeout.zip --tz Europe/Warsaw

# 5. Export a privacy-sanitized .zip safe to share
python3 scripts/yt_rewind.py sanitize /path/to/takeout.zip --exclude-shorts -o takeout_safe.zip
```
