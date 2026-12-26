# yt-takeout-rewind

**A YouTube + YouTube Music "Wrapped" for your whole history, built from a Google Takeout export.** Runs locally, no API keys, Python stdlib only (or straight in the browser).

Use **the full repo** (CLI package + browser app + tests) or copy **just the standalone AI agent skill** (`skills/yt-takeout-rewind/`).

---

## What it does

| | Typical "YouTube Wrapped" scripts | yt-takeout-rewind |
| :--- | :--- | :--- |
| **Input** | Single `watch-history.json` | One or more `.zip` files, extracted folders, `.json`, or default `.html` (7 languages), with multi-export and multi-account merging |
| **Report language** | English only | Matched report language (`--lang en\|pl\|de\|es\|fr` in CLI/skill; auto-matched from browser locale in `web/index.html`) across Markdown, HTML, browser app, and compare output |
| **Streams** | Everything mixed together | Videos, Community Posts, YouTube Music, searches, and ads kept separate |
| **API key** | Often needed for durations | None. Durations are estimated from gaps between plays |
| **Year filter** | All-time or single year | Switch between `All years` and any individual year; all graphs and breakdowns respect the active Shorts filter (`No Shorts: ON/OFF`), year filter, and hidden channels |
| **Playback speed** | Assumes 1x | Optional per-language speeds (e.g., `--speeds en=1.5,es=1.0`), wall time, 1x time, and **hours/day** |
| **Shorts** | Counted like normal videos | `--exclude-shorts` + live toggle (gap, end-of-session, Shorts-first channels) + `--exclude-channels` |
| **Charts & trends** | Basic counts or bars | Average estimated video length over time, duration distribution (`<1m` to `30m+`), watch time and Shorts % by year, day-of-week rhythm, and a pure-SVG rank movement bump chart |
| **Sessions & profile** | Not tracked | Binge sessions and rabbit holes (longest sessions, marathon days, topic-jump chains), plus content profile stats (language mix, time-of-day mix, channel concentration) |
| **Topics & niches** | Raw counts only | Preset niches + organic keyword clusters, broadened "What you're not into", long-running topic arcs across years, watched-video channel descriptions, **Show more / Show less**, and expandable details |
| **Loyalty & subscriptions** | Not tracked | Repeat-creator share, top-10 concentration, new vs. returning by year, multi-year mainstays, faded favorites, and subscribed % watch share when `subscriptions.csv` is present |
| **Friend comparison** | Not supported | Local "Blend" comparison via `yt-rewind compare a.zip b.zip` and a browser Blend modal (with sample friend data) |
| **Covers & size** | Broken artwork or huge files | Strict artist+track cover matching (iTunes / Deezer), non-Short channel thumbnails, optional channel logos, and `--compact-images` for smaller offline HTML exports |
| **Design & UX** | Cluttered cards | Dark ocean-blue marbled vinyl UI, clean search inputs, **Show more** (up to 50 on lists), clickable detail modals |
| **Trivia & exports** | Static quiz, single image | Replayable trivia pool with clear right/wrong feedback (bright ocean-cyan border + `✓` for correct, dashed slate border + `✕` + inline correct answer for wrong), plus CSV, JSON, Print / Save PDF, and overflow-safe `4:5`, `9:16`, and `16:9` PNG share cards |
| **Privacy** | Nothing | Opt-in OSINT / privacy and schedule audit toggle in the HTML dashboard and browser app (off by default, stripped in `--shareable` mode), including a search-to-watch funnel when `search-history.json` is present, plus `sanitize` for a clean zip |
| **AI agents** | Nothing | Self-contained `skills/yt-takeout-rewind/` (with bundled `scripts/yt_rewind.py`) + `plugin.json` |

> [!NOTE]
> It does not guess your mood from your music. The audit only looks at schedule data (active hours, overnight gaps) and the search-to-watch funnel if you run `audit` or turn on the opt-in toggle.

---

## 3 ways to use it

### 1. Browser app (`web/index.html` or GitHub Pages)
Open `web/index.html` in a browser (or enable the included `pages.yml` workflow).
- Drop one or more `takeout-*.zip`, `watch-history.json`, or `watch-history.html` files to analyze or merge multiple exports/accounts. Everything runs locally using `DecompressionStream`, nothing is uploaded.
- Text auto-matches your browser locale (`en`, `pl`, `de`, `es`, `fr`). Filter by year, toggle Shorts (`No Shorts: ON/OFF`), adjust optional playback speeds, and hide individual channels. All graphs and breakdowns respect those active filters.
- Inspect trend charts, the year-over-year rank movement bump chart, binge sessions and rabbit holes, content profile stats, creator loyalty, and subscription share.
- Open the **Blend** modal to compare locally against a second export or the built-in sample friend.
- Enable the opt-in privacy audit toggle if you want schedule checks and the search-to-watch funnel.
- Play replayable trivia with high-visibility right/wrong feedback (bright ocean-cyan border + `✓` badge for correct; dashed slate border + `✕` badge + inline correct-answer line for wrong).
- Export CSV, JSON, Print / Save PDF, and `4:5` (`1080x1350`), `9:16`, or `16:9` PNG share cards.
- **Try sample data** if you just want to look around.

### 2. Standalone AI agent skill (Antigravity, Claude Code, Cursor)
`skills/yt-takeout-rewind/` works on its own. It includes `SKILL.md` (with plain-English `WP:AISIGNS` writing rules), `references/takeout-quirks-and-schemas.md`, and the single-file stdlib script `scripts/yt_rewind.py`.
- **Whole repo:** Open this repo as a workspace; `.agents/skills/yt-takeout-rewind/` is loaded automatically.
- **Just the skill:** Copy `skills/yt-takeout-rewind/` into `~/.gemini/config/skills/` or `~/.claude/skills/` (no `pip install` needed).

### 3. Python CLI (Python 3.10+, no dependencies)

```bash
pip install -e .   # optional, gives you the `yt-rewind` command

# Markdown or JSON recap (Shorts excluded, manual channel hiding, monthly split)
# Optional flags: --lang en|pl|de|es|fr and per-language speeds like --speeds en=1.5,es=1.0
yt-rewind analyze takeout.zip --tz UTC --lang en --exclude-shorts --granularity month -o output/rewind.md
yt-rewind analyze takeout.zip --tz America/New_York --speeds en=1.5 --exclude-shorts --exclude-channels "ChannelOne,ChannelTwo" --granularity month -o output/rewind.json

# Interactive blue-vinyl HTML dashboard (supports merging multiple exports/accounts)
#   --lang              output language (en, pl, de, es, fr)
#   --shareable         strips the privacy audit, search-to-watch funnel, searches, and sleep-hour metadata
#   --compact-images    resizes/compresses embedded thumbnails for smaller offline HTML files
#   --offline           skips the network step (the page then tries to load covers in the browser)
#   --exclude-channels  comma-separated channel names to exclude manually
yt-rewind html export1.zip export2.zip --tz UTC --lang en --speeds en=1.5,es=1.0 --compact-images --shareable -o output/wrapped_for_friends.html

# Local friend comparison ("Blend")
yt-rewind compare friend_a.zip friend_b.zip --tz UTC --lang en -o output/blend.md

# Privacy + schedule audit (includes search-to-watch funnel when search-history.json is present)
yt-rewind audit takeout.zip --tz UTC

# Clean zip you can hand to someone else
yt-rewind sanitize takeout.zip -o output/takeout_safe.zip
```

Without installing, run `python3 yt_rewind.py ...` from the repo root, or `python3 skills/yt-takeout-rewind/scripts/yt_rewind.py ...` from anywhere.

---

## Open Issues / Roadmap

The v0.7.0 roadmap is complete. Open an issue if you have a feature idea or hit a bug.

## Development

```bash
python3 examples/generate_demo_takeout.py
python3 -m unittest discover -s tests -v
python3 tools/bundle_skill.py   # rebuild the standalone skill scripts after editing yt_takeout_rewind/

# Create versioned local HTML/JSON snapshots and compare them in output/versions.html
# (output/ is gitignored and never committed)
python3 tools/rerun_local.py <takeout.zip> [--tz UTC] [--speeds en=1.5,es=1.0] [--lang en]
```

See [AGENTS.md](AGENTS.md) for the repo's writing and design guidelines.

## License

MIT
