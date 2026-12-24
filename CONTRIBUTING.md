# Contributing to `yt-takeout-rewind`

Contributions are welcome! To keep `yt-takeout-rewind` fast, portable, and safe for sensitive personal Takeout archives, please follow these project invariants:

1. **Zero External Dependencies:** The Python package (`yt_takeout_rewind/`) and standalone skill script (`skills/yt-takeout-rewind/scripts/yt_rewind.py`) use **Python 3.10+ standard library only**. The client-side Web App (`web/index.html`) uses vanilla HTML/CSS/JS and browser-native `DecompressionStream` with zero external CDNs.
2. **100% Local Execution:** Never add telemetry, analytics beacons, or external API calls that transmit user history filenames, titles, or search queries off-device.
3. **Never Commit Real Takeout Data:** Use `python3 examples/generate_demo_takeout.py` for fixtures, benchmarks, and screenshots.
4. **Sync the Portable Skill Script:** After editing `yt_takeout_rewind/engine.py` or `yt_takeout_rewind/cli.py`, re-bundle `skills/yt-takeout-rewind/scripts/yt_rewind.py` (and `.agents/skills/yt-takeout-rewind/scripts/yt_rewind.py`) and run:
   ```bash
   python3 -m unittest discover -s tests -v
   ```
