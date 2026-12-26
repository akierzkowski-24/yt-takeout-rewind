"""CLI entrypoint for yt-takeout-rewind."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .covers import enrich_reports_with_covers_and_bios
from .engine import (
    SUPPORTED_LANGS,
    __version__,
    analyze_takeout,
    compare_reports,
    render_compare_markdown,
    render_markdown,
    render_standalone_html,
    sanitize_takeout,
)


def _load_or_analyze(
    path_str: str,
    tz_name: str,
    speeds_spec: str,
    exclude_shorts: bool,
    lang: str,
) -> dict:
    p = Path(path_str)
    if p.suffix.lower() == ".json" and p.is_file():
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, dict) and "youtube" in data and "youtube_music" in data:
            return data
    return analyze_takeout(
        path_str,
        tz_name=tz_name,
        speeds_spec=speeds_spec,
        exclude_shorts=exclude_shorts,
        granularity="year",
        lang=lang,
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="yt-rewind",
        description="Zero-dependency YouTube & YouTube Music Google Takeout Multi-Year Rewind, OSINT Auditor & Sanitizer",
    )
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    for cmd_name, desc in (
        ("analyze", "Generate Markdown or JSON multi-year Rewind & Music Recap"),
        ("html", "Generate a zero-CDN interactive dark HTML dashboard (includes live Exclude-Shorts toggle)"),
        ("audit", "Run a Privacy, OSINT, Circadian & Schedule forensic audit"),
    ):
        p = sub.add_parser(cmd_name, help=desc)
        p.add_argument("source", nargs="+", help="One or more paths to Google Takeout .zip, extracted directory, or watch-history.json/.html")
        p.add_argument("--tz", default="UTC", help="IANA timezone (default: UTC, e.g. America/New_York, Europe/Berlin)")
        p.add_argument(
            "--lang",
            choices=SUPPORTED_LANGS,
            default="en",
            help="Report and dashboard language (default: en)",
        )
        p.add_argument(
            "--speeds",
            default="en=1.0,pl=1.0,de=1.0",
            help="Per-language playback speed multipliers, e.g. en=1.5,es=1.0",
        )
        p.add_argument(
            "--exclude-shorts",
            action="store_true",
            help="Filter out YouTube Shorts (#shorts, /shorts/, <=75s rapid swipes, end-of-session swipes, and Shorts-first channels)",
        )
        p.add_argument(
            "--exclude-channels",
            default="",
            help="Comma-separated channel names to hide manually (case-insensitive), e.g. 'ChannelOne,ChannelTwo'",
        )
        p.add_argument(
            "--granularity",
            choices=("year", "quarter", "month"),
            default="year",
            help="Breakdown granularity for analyze output: year (default), quarter, or month",
        )
        if cmd_name == "html":
            p.add_argument(
                "--shareable",
                action="store_true",
                help="Strip privacy_audit, raw searches, and sleep-hour metadata from HTML payload so the file is safe to send to friends",
            )
            p.add_argument(
                "--offline",
                action="store_true",
                help="Skip online album-cover & Wikipedia bio embedding (uses client-side browser fallback instead)",
            )
            p.add_argument(
                "--compact-images",
                action="store_true",
                help="Request smaller embedded thumbnails/covers to reduce output HTML size",
            )
        p.add_argument("-o", "--out", help="Output file path (prints to stdout if omitted)")

    pc = sub.add_parser("compare", help="Compare two Takeout archives or JSON reports side by side")
    pc.add_argument("source_a", help="First Takeout archive/folder or JSON report")
    pc.add_argument("source_b", help="Second Takeout archive/folder or JSON report")
    pc.add_argument("--label-a", default="Person A", help="Display label for the first report")
    pc.add_argument("--label-b", default="Person B", help="Display label for the second report")
    pc.add_argument("--lang", choices=SUPPORTED_LANGS, default="en", help="Output language (default: en)")
    pc.add_argument("--tz", default="UTC", help="IANA timezone (default: UTC)")
    pc.add_argument("--speeds", default="en=1.0,pl=1.0,de=1.0", help="Per-language playback speed multipliers")
    pc.add_argument("--exclude-shorts", action="store_true", help="Exclude YouTube Shorts when analyzing Takeout archives")
    pc.add_argument("-o", "--out", help="Output file path (Markdown by default, JSON if ending in .json)")

    ps = sub.add_parser("sanitize", help="Export a privacy-sanitized Takeout .zip safe to share")
    ps.add_argument("source", help="Path to original Google Takeout .zip or extracted folder")
    ps.add_argument("-o", "--out", required=True, help="Output sanitized .zip path")
    ps.add_argument("--only-music", action="store_true", help="Keep only YouTube Music plays")
    ps.add_argument("--exclude-shorts", action="store_true", help="Strip #shorts and /shorts/ entries")
    ps.add_argument("--since-year", type=int, help="Drop plays older than this calendar year")
    ps.add_argument("--keep-searches", action="store_true", help="Keep search-history.json (dropped by default)")
    ps.add_argument("--blur-hours", action="store_true", help="Round timestamps to the nearest hour to hide exact routines")

    args = ap.parse_args(argv)
    if args.cmd == "sanitize":
        res = sanitize_takeout(
            args.source,
            args.out,
            only_music=args.only_music,
            exclude_shorts=args.exclude_shorts,
            since_year=args.since_year,
            keep_searches=args.keep_searches,
            blur_timestamps_to_hour=args.blur_hours,
        )
        print(json.dumps(res, indent=2))
        return 0

    if args.cmd == "compare":
        rep_a = _load_or_analyze(args.source_a, args.tz, args.speeds, args.exclude_shorts, args.lang)
        rep_b = _load_or_analyze(args.source_b, args.tz, args.speeds, args.exclude_shorts, args.lang)
        blend = compare_reports(rep_a, rep_b, label_a=args.label_a, label_b=args.label_b)
        if args.out and args.out.lower().endswith(".json"):
            out = json.dumps(blend, indent=2, ensure_ascii=False) + "\n"
        else:
            out = render_compare_markdown(blend, lang=args.lang)
        if args.out:
            Path(args.out).parent.mkdir(parents=True, exist_ok=True)
            Path(args.out).write_text(out, encoding="utf-8")
            print(f"Wrote compare output to {args.out}")
        else:
            sys.stdout.write(out)
        return 0

    src_arg = args.source[0] if len(args.source) == 1 else args.source
    excl_ch = {c.strip() for c in (getattr(args, "exclude_channels", "") or "").split(",") if c.strip()} or None
    if args.cmd == "html":
        rep_all = analyze_takeout(
            src_arg, tz_name=args.tz, speeds_spec=args.speeds,
            exclude_shorts=False, granularity="month", exclude_channels=excl_ch, lang=args.lang,
        )
        rep_ns = analyze_takeout(
            src_arg, tz_name=args.tz, speeds_spec=args.speeds,
            exclude_shorts=True, granularity="month", exclude_channels=excl_ch, lang=args.lang,
        )
        if not getattr(args, "offline", False):
            if getattr(args, "compact_images", False):
                enrich_reports_with_covers_and_bios(rep_all, rep_ns, compact=True)
            else:
                enrich_reports_with_covers_and_bios(rep_all, rep_ns)
        out = render_standalone_html(rep_all, rep_ns, shareable=getattr(args, "shareable", False), lang=args.lang)
    else:
        report = analyze_takeout(
            src_arg,
            tz_name=args.tz,
            speeds_spec=args.speeds,
            exclude_shorts=args.exclude_shorts,
            granularity=args.granularity,
            exclude_channels=excl_ch,
            lang=args.lang,
        )
        if args.cmd == "audit":
            out = json.dumps(
                {
                    "meta": report["meta"],
                    "privacy_audit": report["privacy_audit"],
                    "circadian": report["circadian"],
                    "top_late_night_months": sorted(report["sonic_palette_monthly"], key=lambda m: -m["late_2am_5am_pct"])[:6],
                },
                indent=2,
                ensure_ascii=False,
            ) + "\n"
        elif args.out and args.out.lower().endswith(".json"):
            out = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
        else:
            out = render_markdown(report, lang=args.lang)

    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(out, encoding="utf-8")
        print(f"Wrote {args.cmd} output to {args.out}")
    else:
        sys.stdout.write(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
