from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path
from typing import Iterable, List, Optional

from . import __version__
from .analyzer import build_rings, classify_entry
from .models import CrossDateEvidence, Entry
from .renderer import export_csv, export_json, render_crossdate, render_report, render_rings, render_timeline
from .storage import add_entry, add_evidence, init_store, list_entries, list_evidence, load_data, replace_entries


def split_values(value: Optional[str]) -> List[str]:
    if not value:
        return []
    return [part.strip() for part in value.replace(";", ",").split(",") if part.strip()]


def positive_intensity(value: Optional[str]) -> Optional[int]:
    if value in (None, ""):
        return None
    number = int(value)
    if not 1 <= number <= 5:
        raise argparse.ArgumentTypeError("intensity must be 1..5")
    return number


def cmd_init(args: argparse.Namespace) -> int:
    path = init_store(args.path, force=args.force)
    print(f"Initialized Dendro journal at {path}")
    return 0


def cmd_add_entry(args: argparse.Namespace) -> int:
    load_data(args.path)  # clear error when missing
    entry = Entry.create(
        date_value=args.date,
        title=args.title or "",
        text=args.text,
        tags=split_values(args.tags),
        growth_type=args.growth_type,
        intensity=args.intensity,
        events=split_values(args.events),
    )
    classify_entry(entry)
    add_entry(args.path, entry)
    print(f"Added entry {entry.id} for {entry.date}: {entry.title}")
    print(f"classified growth={entry.growth_type} intensity={entry.intensity} events={','.join(entry.events) or 'none'}")
    return 0


def import_entries(path: str, rows: Iterable[dict]) -> int:
    count = 0
    for row in rows:
        text = row.get("text") or row.get("body") or row.get("entry") or row.get("description") or ""
        if not (row.get("date") and text):
            continue
        entry = Entry.create(
            date_value=row["date"],
            title=row.get("title") or row.get("summary") or row["date"],
            text=text,
            tags=split_values(row.get("tags")),
            growth_type=row.get("growth_type") or None,
            intensity=positive_intensity(row.get("intensity")),
            events=split_values(row.get("events")),
        )
        classify_entry(entry)
        add_entry(path, entry)
        count += 1
    return count


def import_evidence(path: str, rows: Iterable[dict]) -> int:
    count = 0
    for row in rows:
        if not row.get("date"):
            continue
        source = row.get("source") or row.get("kind") or "manual"
        description = row.get("description") or row.get("text") or row.get("title") or ""
        add_evidence(path, CrossDateEvidence.create(row["date"], source, description))
        count += 1
    return count


def cmd_import_csv(args: argparse.Namespace) -> int:
    load_data(args.path)
    with Path(args.csv_file).expanduser().open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        rows = list(reader)
        headers = {h.lower() for h in (reader.fieldnames or [])}
    kind = args.kind
    if kind == "auto":
        kind = "evidence" if {"source", "description"} <= headers and "text" not in headers else "entries"
    count = import_evidence(args.path, rows) if kind == "evidence" else import_entries(args.path, rows)
    print(f"Imported {count} {kind} records from {args.csv_file}")
    return 0


def analyzed(path: str):
    entries = [classify_entry(e) for e in list_entries(path)]
    evidence = list_evidence(path)
    rings = build_rings(entries, evidence)
    return entries, evidence, rings


def cmd_rings(args: argparse.Namespace) -> int:
    entries, evidence, rings = analyzed(args.path)
    print(render_rings(rings))
    return 0


def cmd_timeline(args: argparse.Namespace) -> int:
    entries, _, _ = analyzed(args.path)
    print(render_timeline(entries))
    return 0


def cmd_crossdate(args: argparse.Namespace) -> int:
    entries, evidence, _ = analyzed(args.path)
    print(render_crossdate(entries, evidence))
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    entries, evidence, rings = analyzed(args.path)
    print(render_report(rings, entries, evidence))
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    entries, evidence, rings = analyzed(args.path)
    output = export_csv(entries) if args.format == "csv" else export_json(entries, evidence, rings)
    if args.output:
        Path(args.output).expanduser().write_text(output, encoding="utf-8")
        print(f"Exported {args.format} to {args.output}")
    else:
        print(output, end="")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="dendro", description="Tree-ring journaling CLI: turn years into growth rings.")
    parser.add_argument("--version", action="version", version=f"dendroussy {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    def add_path(p: argparse.ArgumentParser) -> None:
        p.add_argument("--path", default=".", help="journal root path containing .dendro/dendro.json (default: current directory)")

    p = sub.add_parser("init", help="initialize JSON journal storage")
    add_path(p)
    p.add_argument("--force", action="store_true", help="overwrite existing journal")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("add-entry", help="add a dated memory entry")
    add_path(p)
    p.add_argument("--date", required=True, help="ISO date YYYY-MM-DD")
    p.add_argument("--title", default="")
    p.add_argument("--text", required=True)
    p.add_argument("--tags", default="", help="comma or semicolon separated")
    p.add_argument("--growth-type", choices=["early", "late", "mixed"])
    p.add_argument("--intensity", type=positive_intensity)
    p.add_argument("--events", default="", help="comma separated event markers: frost,false,pointer")
    p.set_defaults(func=cmd_add_entry)

    p = sub.add_parser("import-csv", help="import entries or cross-date evidence from CSV")
    add_path(p)
    p.add_argument("csv_file")
    p.add_argument("--kind", choices=["auto", "entries", "evidence"], default="auto")
    p.set_defaults(func=cmd_import_csv)

    for name, help_text, func in [
        ("rings", "render ASCII ring visualization", cmd_rings),
        ("timeline", "render linear annotated timeline", cmd_timeline),
        ("crossdate", "match entries to imported evidence", cmd_crossdate),
        ("report", "render retrospective report", cmd_report),
    ]:
        p = sub.add_parser(name, help=help_text)
        add_path(p)
        p.set_defaults(func=func)

    p = sub.add_parser("export", help="export analyzed journal")
    add_path(p)
    p.add_argument("--format", choices=["json", "csv"], default="json")
    p.add_argument("--output", help="write to file instead of stdout")
    p.set_defaults(func=cmd_export)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (FileNotFoundError, ValueError, OSError, csv.Error) as exc:
        print(f"dendro: error: {exc}", file=sys.stderr)
        return 2
