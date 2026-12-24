# yt-takeout-rewind

**A YouTube + YouTube Music "Wrapped" for your whole history, built from a Google Takeout export.** Runs locally, no API keys, Python stdlib only (or straight in the browser).

Use **the full repo** (CLI package + browser app + tests) or copy **just the standalone AI agent skill** (`skills/yt-takeout-rewind/`).

---

## What it does

| | Typical "YouTube Wrapped" scripts | yt-takeout-rewind |
| :--- | :--- | :--- |
| **Input** | `watch-history.json` only | `.zip`, extracted folder, `.json`, or the default `.html` (7 languages) |
| **Streams** | Everything mixed together | Videos, Community Posts, YouTube Music, searches, and ads kept separate |
| **API key** | Often needed for durations | None. Durations are estimated from gaps between plays |
| **Year filter** | All-time or single year | Switch between `All years` and any individual year across every tab |
| **Playback speed** | Assumes 1x | Per-language speeds (`--speeds en=2.0,pl=2.5,de=1.0`), wall time, 1x time, and **hours/day** |
| **Shorts** | Counted like normal videos | `--exclude-shorts` + live toggle (gap, end-of-session, Shorts-first channels) + `--exclude-channels` |
| **Topics & summaries** | Raw counts only | Specific topic cards with recurring subtopics, watched-video channel descriptions, plain WP:AISIGNS copy |
| **Covers** | Broken or wrong artwork | Strict artist+track cover matching (iTunes / Deezer), non-Short channel thumbnails, optional channel logos |
| **Design & UX** | Cluttered cards | Dark ocean-blue marbled vinyl UI, clean search inputs, **Show more** (up to 50), clickable detail modals |
| **Trivia & share** | Static 3-question quiz | Replayable trivia pool built from your actual videos/songs + overflow-safe `1080x1350` PNG cards |
| **Privacy** | Nothing | Audit of what your export reveals, `--shareable` HTML, and `sanitize` for a clean zip |
| **AI agents** | Nothing | Self-contained `skills/yt-takeout-rewind/` (with bundled `scripts/yt_rewind.py`) + `plugin.json` |

> [!NOTE]
> It does not guess your mood from your music. The audit only looks at schedule data (active hours, overnight gaps) if you ask for it.

---

## 3 ways to use it

### 1. Browser app (`web/index.html` or GitHub Pages)
Open `web/index.html` in a browser (or enable the included `pages.yml` workflow).
- Drop your `takeout-*.zip`, `watch-history.json`, or `watch-history.html`. Everything runs locally using `DecompressionStream`, nothing is uploaded.
- Switch years, toggle Shorts, adjust playback speeds, hide individual channels, play replayable trivia, and download `1080x1350` PNG share cards.
- **Try sample data** if you just want to look around.

### 2. Standalone AI agent skill (Antigravity, Claude Code, Cursor)
`skills/yt-takeout-rewind/` works on its own. It includes `SKILL.md` (with plain-English `WP:AISIGNS` writing rules), `references/takeout-quirks-and-schemas.md`, and the single-file stdlib script `scripts/yt_rewind.py`.
- **Whole repo:** Open this repo as a workspace; `.agents/skills/yt-takeout-rewind/` is loaded automatically.
- **Just the skill:** Copy `skills/yt-takeout-rewind/` into `~/.gemini/config/skills/` or `~/.claude/skills/` (no `pip install` needed).

### 3. Python CLI (Python 3.10+, no dependencies)

```bash
pip install -e .   # optional, gives you the `yt-rewind` command

# Markdown or JSON recap (speeds, Shorts excluded, manual channel hiding, monthly split)
yt-rewind analyze takeout.zip --tz Europe/Warsaw --speeds en=2.0,pl=2.5,de=1.0 --exclude-shorts --granularity month -o output/rewind.md
yt-rewind analyze takeout.zip --tz Europe/Warsaw --speeds en=2.0,pl=2.5,de=1.0 --exclude-shorts --exclude-channels "Sambucha" --granularity month -o output/rewind.json

# Interactive blue-vinyl HTML dashboard (embeds verified covers, channel logos & descriptions)
#   --shareable         strips searches/private stuff so you can send it to friends
#   --offline           skips the network step (the page then tries to load covers in the browser)
#   --exclude-channels  comma-separated channel names to exclude manually
yt-rewind html takeout.zip --speeds en=2.0,pl=2.5,de=1.0 --shareable -o output/wrapped_for_friends.html

# Privacy + schedule audit
yt-rewind audit takeout.zip --tz Europe/Warsaw

# Clean zip you can hand to someone else
yt-rewind sanitize takeout.zip -o output/takeout_safe.zip
```

Without installing, run `python3 yt_rewind.py ...` from the repo root, or `python3 skills/yt-takeout-rewind/scripts/yt_rewind.py ...` from anywhere.

---

## Open Issues / Roadmap

- Connect and merge multiple Google Takeout exports / multiple Google accounts into one combined timeline.
- Optional thumbnail resizing/JPEG re-compression to shrink embedded offline HTML file sizes.

## Development

```bash
python3 examples/generate_demo_takeout.py
python3 -m unittest discover -s tests -v
python3 tools/bundle_skill.py   # rebuild the standalone skill scripts after editing yt_takeout_rewind/
```

See [AGENTS.md](AGENTS.md) for the repo's writing and design guidelines.

## License

MIT
