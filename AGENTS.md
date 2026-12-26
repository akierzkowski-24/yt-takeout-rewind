# yt-takeout-rewind Repository Rules

Keep these rules in mind whenever editing copy, UI, or skills in this repo.

## Writing Style (WP:AISIGNS Checklist)
Based on Wikipedia's community guide `Wikipedia:Signs of AI writing`:
- Write plain, direct sentences like a normal person. No edgy "redditor" banter, no hype, no corporate buzzwords.
- Avoid significance puffery ("pivotal", "turning point", "enduring legacy", "reflects broader trends").
- Avoid superficial `-ing` tag-alongs ("...highlighting its commitment to...", "...underscoring the importance of...").
- Avoid overused AI words (`delve`, `tapestry`, `intricate`, `foster`, `realm`, `beacon`, `underscore`, `vibrant`, `testament`, `boasts`, `showcase`).
- Avoid copula avoidance ("serves as", "acts as") when "is" or "are" works.
- Avoid forced rule-of-three lists and formulaic textbook transitions.
- Avoid em-dash overuse; use commas, periods, or parentheses instead.
- Never include vague attributions ("experts argue", "listeners love") when you can cite a concrete number, channel, or video title from the data.

## Product & Design Rules
- Palette: dark ocean-blue vinyl theme (`#090c12` background, `#111622` / `#171f30` cards, `#edf2f8` ink, `#3b9ae1` / `#7cc4fa` / `#64d2e8` accents). Do not use neon yellow/lime/amber or clashing reds.
- Vinyl discs sit cleanly behind the square album sleeve inside `.vinyl-stage` (`padding-right: 22%`) with zero overlap onto text or neighboring cards.
- Do not put `#number` rank badges over album covers or channel thumbnails. Place rank numbers cleanly beside the title.
- Never include "Sound Town" or "Most rewatched videos".
- Never use Shorts thumbnails as channel covers. Use non-Short videos or channel logos/avatars.
- Always support: year filter (updating topics, hours/day, rankings, trivia, share cards), decoupled smooth search inputs (never re-rendering the input on keystroke), "Show more" / "Show less" buttons on top lists, manual channel hiding (`--exclude-channels` + modal button), and replayable content-based trivia.
- Match report language (`--lang en|pl|de|es|fr`) to the user's language (auto-detected from browser locale in `web/index.html`) rather than adding a UI language switch dropdown, and check the bundled script version before running the skill.
- Ensure all charts and panels respect the active Shorts, Year, and Hidden Channels filters.
- Keep trivia right/wrong feedback clearly distinguishable within the ocean-blue palette (bright cyan border + `✓` badge for correct, dashed slate border + `✕` badge + inline answer note for wrong, dimmed unselected options) with zero clashing reds.
- After editing `yt_takeout_rewind/`, run `python3 tools/bundle_skill.py` and keep both `SKILL.md` copies identical.
- After bumping `__version__`, run `python3 tools/rerun_local.py` against a local Takeout archive (when available) to write versioned HTML/JSON snapshots into gitignored `output/` and refresh `output/versions.html` (never commit `output/`).
