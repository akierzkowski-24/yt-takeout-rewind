# Security & Privacy Policy

## Privacy Architecture

Google Takeout YouTube & YouTube Music archives contain years of private search queries, daily sleep/wake timestamps, livestream chat messages, private playlists, and public channel identifiers.

`yt-takeout-rewind` is built around strict local-only guarantees:
- **No Network Uploads:** Neither the Python CLI (`yt_rewind.py`) nor the client-side browser app (`web/index.html`) uploads archives or telemetry anywhere.
- **Friend-Safe Exports (`sanitize` & `html --shareable`):**
  - `yt_rewind.py sanitize` strips `search-history`, `live chats`, `channels/`, `Private` playlists, `Watch later`, Community Post scroll logs, and optional sub-hour timestamp precision (`--blur-hours`) before you share raw test data with another person's project.
  - `yt_rewind.py html --shareable` strips `privacy_audit`, `searches`, and `circadian` sleep-hour objects from the embedded JSON inside generated `.html` dashboards so recipients cannot inspect sensitive metadata via `View Source`.

## Reporting a Privacy Leak or Vulnerability

If you discover a Takeout file type, localized filename, or metadata field that is not stripped by `sanitize` or `html --shareable`, please open an issue or pull request with a **synthetic** reproduction case (never attach real personal Takeout files).
