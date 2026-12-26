#!/usr/bin/env python3
"""Run yt-takeout-rewind on a local Takeout archive and build output/versions.html.

Writes versioned HTML and lightweight JSON snapshots into gitignored output/
so you can open and compare past builds side by side. Uses Python stdlib only.
"""
from __future__ import annotations

import argparse
import html
import inspect
import json
import re
import shutil
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from yt_takeout_rewind.covers import enrich_reports_with_covers_and_bios
from yt_takeout_rewind.engine import __version__, analyze_takeout, render_standalone_html

_HTML_VER_RE = re.compile(r"^wrapped(?:_v([0-9][0-9A-Za-z._-]*?))?(_shareable)?\.html$")
_JSON_VER_RE = re.compile(r"^rewind_v([0-9][0-9A-Za-z._-]*)\.json$")
_BLOB_KEYS = {"cover", "avatar", "vids", "wiki_bio"}
_SECTION_SUMMARY_KEYS = (
    "total_plays",
    "removed_count",
    "wall_hours",
    "content_1x_hours",
    "hours_saved",
    "active_days",
    "span_days",
    "avg_wall_hours_per_active_day",
    "avg_content_1x_hours_per_active_day",
    "avg_wall_hours_per_calendar_day",
    "avg_duration_min",
    "duration_buckets",
    "longest_streak_days",
    "longest_streak_range",
    "unique_creators",
    "unique_items",
)


def _strip_data_uris(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {
            k: _strip_data_uris(v)
            for k, v in obj.items()
            if k not in _BLOB_KEYS
        }
    if isinstance(obj, list):
        return [_strip_data_uris(item) for item in obj]
    if isinstance(obj, str) and obj.startswith("data:image/"):
        return ""
    return obj


def _compact_section(section: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(section, dict):
        return {}
    out: dict[str, Any] = {}
    for key in _SECTION_SUMMARY_KEYS:
        if key in section:
            out[key] = _strip_data_uris(section[key])
    out["top_creators"] = _strip_data_uris((section.get("top_creators") or [])[:10])
    out["top_items"] = _strip_data_uris((section.get("top_items") or [])[:10])
    return out


def build_snapshot(rep_ns: dict[str, Any]) -> dict[str, Any]:
    """Create a lightweight JSON snapshot without raw search queries or base64 cover blobs."""
    snapshot: dict[str, Any] = {
        "meta": _strip_data_uris(rep_ns.get("meta") or {}),
        "daily_averages": _strip_data_uris(rep_ns.get("daily_averages") or {}),
        "youtube": _compact_section(rep_ns.get("youtube")),
        "youtube_music": _compact_section(rep_ns.get("youtube_music")),
        "major_interests": _strip_data_uris(rep_ns.get("major_interests") or []),
        "loyalty": _strip_data_uris(rep_ns.get("loyalty") or {}),
        "subscriptions_paradox": _strip_data_uris(rep_ns.get("subscriptions_paradox") or {}),
        "shorts_impact": _strip_data_uris(rep_ns.get("shorts_impact") or {}),
        "long_running_topics": _strip_data_uris(rep_ns.get("long_running_topics") or []),
    }
    for optional_key in ("content_profile", "binge_sessions"):
        if optional_key in rep_ns:
            snapshot[optional_key] = _strip_data_uris(rep_ns[optional_key])
    return snapshot


def _version_sort_key(ver: str) -> tuple[tuple[int, int], ...]:
    nums = re.findall(r"\d+", ver)
    if nums:
        return tuple((1, int(n)) for n in nums)
    return ((0, 0),)


def _html_label(filename: str) -> tuple[str, int]:
    if filename == "wrapped_latest.html":
        return ("Latest", 0)
    if filename == "wrapped.html":
        return ("Legacy wrapped.html", 3)
    m = _HTML_VER_RE.match(filename)
    if m and m.group(1):
        suffix = " (shareable)" if m.group(2) else ""
        return (f"v{m.group(1)}{suffix}", 1 if not m.group(2) else 2)
    return (filename, 4)


def _html_sort_key(path: Path) -> tuple[Any, ...]:
    name = path.name
    if name == "wrapped_latest.html":
        return (0, (), 0, name)
    m = _HTML_VER_RE.match(name)
    if m and m.group(1):
        ver_key = tuple(-x[1] for x in _version_sort_key(m.group(1)))
        return (1, ver_key, 1 if m.group(2) else 0, name)
    if name == "wrapped.html":
        return (2, (), 0, name)
    return (3, (), 0, name)


def _fmt_num(val: Any, suffix: str = "", decimals: int = 1) -> str:
    if val is None or val == "":
        return "-"
    if isinstance(val, bool):
        return "-"
    if isinstance(val, int):
        return f"{val:,}{suffix}"
    if isinstance(val, float):
        return f"{val:,.{decimals}f}{suffix}"
    return f"{val}{suffix}"


def _extract_metrics_row(ver: str, data: dict[str, Any]) -> dict[str, str]:
    yt = data.get("youtube") or {}
    ytm = data.get("youtube_music") or {}
    loyalty = data.get("loyalty") or {}
    subs = data.get("subscriptions_paradox") or {}
    topics = data.get("major_interests") or []
    top_ch_list = yt.get("top_creators") or []
    top_ar_list = ytm.get("top_creators") or []

    top_ch = top_ch_list[0].get("creator", "-") if top_ch_list and isinstance(top_ch_list[0], dict) else "-"
    top_ar = top_ar_list[0].get("creator", "-") if top_ar_list and isinstance(top_ar_list[0], dict) else "-"

    loyalty_pct = loyalty.get("top10_channel_plays_pct")
    if loyalty_pct is None:
        loyalty_pct = loyalty.get("repeat_creator_share_pct")
    sub_pct = subs.get("subscribed_plays_pct") if subs.get("has_subscriptions") else None

    avg_dur = yt.get("avg_duration_min")
    avg_len_str = f"{float(avg_dur):.1f} min" if isinstance(avg_dur, (int, float)) else "-"

    return {
        "version": f"v{ver}",
        "plays": _fmt_num(yt.get("total_plays"), decimals=0),
        "wall_hours": _fmt_num(yt.get("wall_hours"), " h"),
        "content_1x_hours": _fmt_num(yt.get("content_1x_hours"), " h"),
        "avg_len": avg_len_str,
        "top_channel": str(top_ch or "-"),
        "top_artist": str(top_ar or "-"),
        "topics": _fmt_num(len(topics), decimals=0),
        "loyalty_pct": _fmt_num(loyalty_pct, "%") if loyalty_pct is not None else "-",
        "subscribed_pct": _fmt_num(sub_pct, "%") if sub_pct is not None else "-",
    }


def render_versions_html(out_dir: Path) -> str:
    """Scan out_dir for wrapped*.html and rewind_v*.json and render a dark ocean-blue index."""
    html_files = sorted(
        (
            p for p in out_dir.glob("wrapped*.html")
            if p.is_file() and p.name != "versions.html"
        ),
        key=_html_sort_key,
    )
    json_files = []
    for p in out_dir.glob("rewind_v*.json"):
        if not p.is_file():
            continue
        m = _JSON_VER_RE.match(p.name)
        if m:
            json_files.append((m.group(1), p))
    json_files.sort(key=lambda item: (_version_sort_key(item[0]), item[0]), reverse=True)

    cards_html = []
    for path in html_files:
        stat = path.stat()
        size_mb = stat.st_size / (1024 * 1024)
        mtime = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")
        label, _ = _html_label(path.name)
        is_latest = path.name == "wrapped_latest.html"
        badge_cls = "badge badge-latest" if is_latest else "badge"
        cards_html.append(
            f'<a class="card" href="{html.escape(path.name)}">'
            f'<div class="card-top">'
            f'<span class="{badge_cls}">{html.escape(label)}</span>'
            f'<span class="size">{size_mb:.2f} MB</span>'
            f'</div>'
            f'<div class="fname">{html.escape(path.name)}</div>'
            f'<div class="meta">Updated {html.escape(mtime)}</div>'
            f'</a>'
        )
    if not cards_html:
        cards_html.append('<div class="empty">No wrapped*.html files found in this folder yet.</div>')

    rows_html = []
    for ver, path in json_files:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        row = _extract_metrics_row(ver, data)
        rows_html.append(
            "<tr>"
            f'<td class="col-ver">{html.escape(row["version"])}</td>'
            f'<td class="num">{html.escape(row["plays"])}</td>'
            f'<td class="num">{html.escape(row["wall_hours"])}</td>'
            f'<td class="num">{html.escape(row["content_1x_hours"])}</td>'
            f'<td class="num">{html.escape(row["avg_len"])}</td>'
            f'<td>{html.escape(row["top_channel"])}</td>'
            f'<td>{html.escape(row["top_artist"])}</td>'
            f'<td class="num">{html.escape(row["topics"])}</td>'
            f'<td class="num">{html.escape(row["loyalty_pct"])}</td>'
            f'<td class="num">{html.escape(row["subscribed_pct"])}</td>'
            "</tr>"
        )
    if not rows_html:
        rows_html.append(
            '<tr><td colspan="10" class="empty-cell">No rewind_v*.json snapshots found yet.</td></tr>'
        )

    generated = datetime.now().strftime("%Y-%m-%d %H:%M")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>yt-takeout-rewind local versions</title>
<style>
  :root {{
    --bg: #090c12;
    --card: #111622;
    --card-hover: #171f30;
    --line: rgba(124, 196, 250, 0.16);
    --ink: #edf2f8;
    --muted: #98abc4;
    --accent: #3b9ae1;
    --accent-soft: #7cc4fa;
    --cyan: #64d2e8;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    padding: 36px 20px 64px;
    background: radial-gradient(circle at 18% 0%, rgba(59, 154, 225, 0.14), transparent 46%), var(--bg);
    color: var(--ink);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
    line-height: 1.5;
  }}
  main {{
    max-width: 1120px;
    margin: 0 auto;
  }}
  header {{
    margin-bottom: 28px;
  }}
  .eyebrow {{
    color: var(--cyan);
    font-size: 12px;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    margin-bottom: 6px;
  }}
  h1 {{
    margin: 0 0 6px;
    font-size: 28px;
    font-weight: 700;
    letter-spacing: -0.02em;
  }}
  .sub {{
    margin: 0;
    color: var(--muted);
    font-size: 14px;
  }}
  h2 {{
    margin: 34px 0 12px;
    font-size: 18px;
    font-weight: 600;
    color: var(--accent-soft);
  }}
  .grid {{
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
    gap: 14px;
  }}
  .card {{
    display: block;
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 14px;
    padding: 16px 18px;
    color: inherit;
    text-decoration: none;
    transition: background 140ms ease, border-color 140ms ease, transform 140ms ease;
  }}
  .card:hover {{
    background: var(--card-hover);
    border-color: var(--accent);
    transform: translateY(-1px);
  }}
  .card-top {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-bottom: 10px;
  }}
  .badge {{
    display: inline-block;
    padding: 3px 9px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 600;
    color: var(--accent-soft);
    background: rgba(59, 154, 225, 0.14);
    border: 1px solid rgba(124, 196, 250, 0.25);
  }}
  .badge-latest {{
    color: #090c12;
    background: var(--cyan);
    border-color: var(--cyan);
  }}
  .size {{
    color: var(--muted);
    font-size: 12px;
    font-variant-numeric: tabular-nums;
  }}
  .fname {{
    font-size: 15px;
    font-weight: 600;
    word-break: break-word;
    margin-bottom: 4px;
  }}
  .meta {{
    color: var(--muted);
    font-size: 12px;
    font-variant-numeric: tabular-nums;
  }}
  .empty {{
    grid-column: 1 / -1;
    background: var(--card);
    border: 1px dashed var(--line);
    border-radius: 12px;
    padding: 18px;
    color: var(--muted);
  }}
  .table-wrap {{
    overflow-x: auto;
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 14px;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
  }}
  th, td {{
    padding: 11px 14px;
    text-align: left;
    border-bottom: 1px solid rgba(124, 196, 250, 0.1);
    white-space: nowrap;
  }}
  thead th {{
    background: var(--card-hover);
    color: var(--accent-soft);
    font-weight: 600;
    font-size: 12px;
  }}
  tbody tr:last-child td {{
    border-bottom: none;
  }}
  tbody tr:hover {{
    background: rgba(23, 31, 48, 0.72);
  }}
  .col-ver {{
    color: var(--cyan);
    font-weight: 600;
  }}
  .num {{
    text-align: right;
    font-variant-numeric: tabular-nums;
  }}
  .empty-cell {{
    text-align: center;
    color: var(--muted);
    padding: 20px;
  }}
</style>
</head>
<body>
<main>
  <header>
    <div class="eyebrow">yt-takeout-rewind</div>
    <h1>Local Version Archive</h1>
    <p class="sub">Saved HTML reports and no-Shorts JSON snapshots in this folder. Generated {html.escape(generated)}.</p>
  </header>

  <h2>HTML Builds</h2>
  <div class="grid">
    {"".join(cards_html)}
  </div>

  <h2>Snapshot Comparison (No Shorts)</h2>
  <div class="table-wrap">
    <table>
      <thead>
        <tr>
          <th>Version</th>
          <th class="num">Plays</th>
          <th class="num">Wall hours</th>
          <th class="num">1x hours</th>
          <th class="num">Avg video length</th>
          <th>Top channel</th>
          <th>Top artist</th>
          <th class="num">Topics</th>
          <th class="num">Loyalty %</th>
          <th class="num">Subscribed %</th>
        </tr>
      </thead>
      <tbody>
        {"".join(rows_html)}
      </tbody>
    </table>
  </div>
</main>
</body>
</html>
"""


def _build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="Generate versioned HTML/JSON snapshots in output/ and refresh output/versions.html.",
    )
    ap.add_argument(
        "sources",
        nargs="+",
        help="Path(s) to Google Takeout .zip, extracted directory, or watch-history.json/.html",
    )
    ap.add_argument("--tz", default="UTC", help="IANA timezone (default: UTC)")
    ap.add_argument(
        "--speeds",
        default="en=1.0,pl=1.0,de=1.0",
        help="Per-language playback speed multipliers, e.g. en=1.5,pl=1.0",
    )
    ap.add_argument("--lang", default="en", help="Report language code (default: en)")
    ap.add_argument(
        "--exclude-channels",
        default="",
        help="Comma-separated channel names to hide manually (case-insensitive)",
    )
    ap.add_argument(
        "--offline",
        action="store_true",
        help="Skip online album cover, thumbnail, avatar, and Wikipedia bio resolution",
    )
    ap.add_argument(
        "--no-compact",
        action="store_true",
        help="Keep full-resolution covers instead of compact resized images",
    )
    ap.add_argument(
        "--out-dir",
        default="output",
        help="Output directory for snapshots and versions.html (default: output)",
    )
    return ap


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    excl_ch = {c.strip() for c in (args.exclude_channels or "").split(",") if c.strip()} or None
    source_arg: Any = args.sources[0] if len(args.sources) == 1 else args.sources

    analyze_kwargs: dict[str, Any] = {
        "tz_name": args.tz,
        "speeds_spec": args.speeds,
        "granularity": "month",
        "exclude_channels": excl_ch,
    }
    if "lang" in inspect.signature(analyze_takeout).parameters:
        analyze_kwargs["lang"] = args.lang

    rep_all = analyze_takeout(source_arg, exclude_shorts=False, **analyze_kwargs)
    rep_ns = analyze_takeout(source_arg, exclude_shorts=True, **analyze_kwargs)

    if not args.offline:
        enrich_reports_with_covers_and_bios(rep_all, rep_ns, compact=(not args.no_compact))

    ver = __version__
    full_path = out_dir / f"wrapped_v{ver}.html"
    share_path = out_dir / f"wrapped_v{ver}_shareable.html"
    json_path = out_dir / f"rewind_v{ver}.json"
    latest_path = out_dir / "wrapped_latest.html"
    versions_path = out_dir / "versions.html"

    full_html = render_standalone_html(rep_all, rep_ns, shareable=False)
    share_html = render_standalone_html(rep_all, rep_ns, shareable=True)
    snapshot = build_snapshot(rep_ns)

    full_path.write_text(full_html, encoding="utf-8")
    share_path.write_text(share_html, encoding="utf-8")
    json_path.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    shutil.copyfile(full_path, latest_path)
    versions_path.write_text(render_versions_html(out_dir), encoding="utf-8")

    for p in (full_path, share_path, json_path, latest_path, versions_path):
        size_mb = p.stat().st_size / (1024 * 1024)
        print(f"Wrote {p} ({size_mb:.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
