---
name: yt-takeout-rewind
description: Analyze Google Takeout YouTube and YouTube Music exports (.zip, extracted folder, watch-history.json, or default watch-history.html) to build personalizable multi-year YouTube Rewinds, YouTube Music Recaps, multi-export merges, friend Blend comparisons, year-filtered views, hours/day summaries, specific topic breakdowns, binge-session reports, rank-movement charts, Shorts-excluded leaderboards, speed-adjusted content-hour reports, circadian schedule audits, OSINT privacy checks, and sanitized shareable Takeout zips. Make sure to use this skill whenever a user uploads or references one or more Google Takeout archives, watch-history.json, watch-history.html, search-history.json, asks for a YouTube Wrapped/Recap/Rewind or friend Blend, or asks whether a Takeout zip is safe to share.
---

# YouTube & YouTube Music Takeout Rewind Skill (v0.7.0)

Generate personalizable YouTube Rewinds, YouTube Music Recaps, multi-export merges, friend Blend comparisons, Shorts-vs-Long-Form comparisons, **hours per day** averages, **specific topic and niche breakdowns**, binge-session and content-profile stats, creator loyalty stats, watched-video channel descriptions, privacy/OSINT audits, and sanitized Takeout archives, locally with zero external dependencies and no YouTube Data API key.

This folder (`skills/yt-takeout-rewind/`) is **self-contained**: copy just this folder into your agent config and run `scripts/yt_rewind.py` directly, or clone the full repo for the CLI package (`yt-rewind`) and local zero-upload browser app (`web/index.html`).

## Step 0: Version Check & Language Match

1. **Check the script version first:** Run `python3 scripts/yt_rewind.py --version` and note the active version before running any command on user data. If you are inside the repo and the bundled script is behind `yt_takeout_rewind/engine.py` or `pyproject.toml`, run `python3 tools/bundle_skill.py` first.
2. **Match the user's language (`--lang en|pl|de|es|fr`):** Set `--lang` to the language the user is writing in so the generated Markdown, HTML, or compare report matches them directly.
3. **Keep filters consistent:** All graphs and breakdowns respect the active Shorts filter (`No Shorts: ON/OFF`), year filter, and hidden channels.

## Step 1: Personalize the Recap to the User

Adapt the output format and flags to what the user asked for (or offer these options afterward):

1. **Visuals vs. Text-Only (`graphics` preference):**
   - **No graphics / text-only:** Deliver a plain Markdown report (`analyze`) with a summary blurb, hours/day averages, topics and niche breakdown, binge sessions, content profile stats, creator loyalty and subscription share (when `subscriptions.csv` is present), annual/monthly rankings, and quick facts.
   - **With graphics / interactive UI:** Run `html` to build a dark-blue vinyl dashboard with these sections:
     - **Year filter** (`All years` + every year) that updates Overview, Bands & Songs, YouTube Channels, What I'm Into, By Month, Trivia, and Share Cards.
     - **Overview:** Plain 2-sentence summary that names real topics, daily hours, busiest hour, #1 artist, and #1 channel. Also includes watch time and Shorts % by year, average estimated video length over time, duration distribution (`<1m` to `30m+`), day-of-week rhythm, and a pure-SVG year-over-year rank movement bump chart.
     - **Bands & Songs:** Blue marbled vinyl sleeves (no overlapping discs, no `#number` badges blocking art), strict artist+track cover matching (`iTunes` / `Deezer`), smooth decoupled search, and **Show more** up to 50 items.
     - **YouTube Channels:** Clean clickable channel cards with **non-Short thumbnails only** (or channel logo/avatar), hours watched, watched-video summary, smooth search, **Show more**, creator loyalty metrics (repeat-creator share, top-10 concentration, new vs. returning by year, multi-year mainstays, faded favorites), subscribed % watch share when `subscriptions.csv` is present, and a detail modal with top 5 videos, year bars, links, and a **Hide channel** button. No "Most rewatched videos" section.
     - **What I'm Into:** Three parts that update per year: (1) core topics with subtopic keywords, long-running topic arcs across years, and sample titles, (2) **Smaller & niche interests** (preset + discovered niches from organic keyword clusters), and (3) **What you're not into** (broadened baseline categories under 0.5% share). Topics and Niche Interests include **Show more / Show less** and expandable details. Below them sit hours/day, the 24h clock, weekday rhythm, binge sessions and rabbit holes (longest sessions, marathon days, topic-jump chains), and content profile stats (language mix, time-of-day mix, channel concentration).
     - **By Month:** Monthly #1 artist and channel cards with **Show all months**.
     - **Friend Blend:** Local comparison modal inside the browser app (with a built-in sample friend), paired with `compare` in the CLI.
     - **Trivia, Exports & Share:** Dynamic question pool (video-to-channel, song-to-artist, head-to-head matchups, monthly #1, peak year, peak hour, Shorts %, streak) dealt 5 at a time with **Try again** and **New round**. Answer states must be unmistakable: bright ocean-cyan border + `✓` badge for correct answers, and dashed slate border + `✕` badge + inline correct-answer line for wrong answers. Export options include CSV, JSON, Print / Save PDF, and overflow-safe `4:5` (`1080x1350`), `9:16`, and `16:9` PNG share cards. No "Sound Town".
     - **Privacy & schedule audit (opt-in):** Off by default in the HTML dashboard and browser app, and omitted in `--shareable` mode. Includes the search-to-watch funnel when `search-history.json` is present.
2. **Multi-Export Merging & Compact HTML:**
   - Pass multiple input paths to merge exports or accounts into one timeline (e.g., `export1.zip export2.zip`), or drop multiple files in the browser app.
   - Pass `--compact-images` to `html` to shrink embedded thumbnails for smaller offline HTML files.
3. **Time Split Granularity (`--granularity year | quarter | month`):**
   - Default to annual tables and switch to `--granularity month` (or `quarter`) when monthly or seasonal splits are requested.
4. **Shorts Exclusion (`--exclude-shorts` & `--exclude-channels`):**
   - Always check `shorts_impact` in the JSON output. Detection uses `#short` / `/shorts/` markers, `<=75s` forward gaps, end-of-session swipe detection, known Shorts-first channels, and channel-level ratio profiling (`>=8` plays and `>=60%` rapid/short, or `>=45%` with median gap `<=100s`).
   - Users can also pass `--exclude-channels "ChannelOne,ChannelTwo"` or click **Hide channel** inside any channel modal.
   - Never use `is_short` videos or end-of-session clips as channel cover thumbnails; prioritize videos with active `240-1800s` watch gaps (`creator_long_vids`) first.
5. **Playback Speed Profile (optional, e.g., `--speeds en=1.5,es=1.0`):**
   - When the user shares typical playback speed(s) per language, pass `--speeds` so **Wall-Clock Hours**, **1x Content Hours** (+ hours saved), and **Hours per Active Day** reflect their pace. Omit `--speeds` to assume 1x.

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
   - Score music covers on **both** `artistName` and `trackName`, clean `(Official Video)`/`[Lyrics]` noise, and penalize covers, tributes, and karaoke. Refuse unrelated artists (never return `results[0]` blindly).
   - Palette: deep ocean blue + dark slate (`#090c12`, `#111622`, `#3b9ae1`, `#7cc4fa`, `#64d2e8`, `#edf2f8`). Avoid neon yellow/lime.
   - Keep rank numbers outside images, wrap vinyl discs in `.vinyl-stage` so they never overlap text, keep search inputs outside re-rendered list containers so typing stays smooth, and include `Show more` / `Show less` pagination.
   - Enforce `min-width: 0; overflow: hidden;` inside CSS Grid share cards and `fitText()` + `maxWidth` on Canvas PNG exports (`4:5`, `9:16`, and `16:9`).
   - Include **Spotify, YouTube Music, Apple Music, Last.fm, and RYM** links for songs/artists and **YouTube / Sample video** links for channels.
7. **Privacy / OSINT Audit & Sanitization:** Audit `channels/channel.csv`, `live chats.csv`, `playlists.csv` (`Private` playlists), and `search-history.json` before sharing. In the HTML dashboard and browser app, the privacy audit (including the search-to-watch funnel) sits behind an opt-in toggle that defaults to OFF and is omitted in `--shareable` mode. Offer `sanitize` or `html --shareable` when a user plans to share results.

## Bundled CLI Commands

Run `scripts/yt_rewind.py` using Python 3.10+ stdlib (no `pip install` needed):

```bash
# 1. Structured JSON (includes by_year_detail, daily_averages, duration stats, rank movement, binge sessions, content profile, major_interests, organic niche discovery, topic arcs, creator loyalty, subscription share, derived_bio, shorts_impact)
python3 scripts/yt_rewind.py analyze /path/to/takeout.zip --tz UTC --lang en --exclude-shorts --granularity month -o rewind.json

# 2. Text-only Markdown recap (no graphics; add optional --speeds en=1.5,es=1.0 if desired)
python3 scripts/yt_rewind.py analyze /path/to/takeout.zip --tz America/New_York --lang en --speeds en=1.5 --exclude-shorts --granularity month -o rewind.md

# 3. Interactive blue-vinyl HTML dashboard (supports multiple inputs, --compact-images, --lang; privacy audit & search funnel default OFF and are omitted with --shareable)
python3 scripts/yt_rewind.py html export1.zip export2.zip --tz UTC --lang en --speeds en=1.5,es=1.0 --exclude-channels "ChannelOne,ChannelTwo" --compact-images --shareable -o dashboard.html

# 4. Local friend comparison ("Blend")
python3 scripts/yt_rewind.py compare friend_a.zip friend_b.zip --tz UTC --lang en -o blend.md

# 5. OSINT, circadian schedule & search-to-watch audit
python3 scripts/yt_rewind.py audit /path/to/takeout.zip --tz UTC

# 6. Export a privacy-sanitized .zip safe to share
python3 scripts/yt_rewind.py sanitize /path/to/takeout.zip --exclude-shorts -o takeout_safe.zip
```

In the full repo, users who want versioned local reruns compared in `output/versions.html` (`output/` is gitignored) can run:

```bash
python3 tools/rerun_local.py /path/to/takeout.zip --tz UTC --speeds en=1.5,es=1.0 --lang en
```
