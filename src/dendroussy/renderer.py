from __future__ import annotations

import json
from typing import Iterable, List

from .analyzer import crossdate, retrospective_summary
from .models import CrossDateEvidence, Entry, RingYear

MARKERS = {"frost": "*", "false": "!", "pointer": "^"}


def marker_text(events: Iterable[str], pointer: bool = False) -> str:
    values = [MARKERS[e] for e in ("frost", "false", "pointer") if e in set(events)]
    if pointer and "^" not in values:
        values.append("^")
    return "".join(values) or "·"


def ring_bar(ring: RingYear) -> str:
    char = "█" if ring.width >= 5 else "▓" if ring.width >= 3 else "░"
    return char * ring.width


def render_rings(rings: List[RingYear]) -> str:
    if not rings:
        return "No rings yet. Add entries with: dendro add-entry"
    lines = ["Dendro ring cross-section (width = growth intensity)", "Legend: *=frost !=false ring ^=pointer ·=ordinary"]
    max_width = max(r.width for r in rings) if rings else 1
    for ring in rings:
        bar = ring_bar(ring).ljust(max_width)
        lines.append(f"{ring.year} |{bar}| {marker_text(ring.events, ring.pointer)} {ring.growth_type} entries={len(ring.entries)} evidence={ring.evidence_count}")
    return "\n".join(lines)


def render_timeline(entries: List[Entry]) -> str:
    if not entries:
        return "No timeline entries yet."
    lines = ["Dendro timeline"]
    current_year = None
    for entry in sorted(entries, key=lambda e: (e.date, e.title)):
        if entry.year != current_year:
            current_year = entry.year
            lines.append(f"\n{current_year}")
        events = marker_text(entry.events)
        tags = f" tags={','.join(entry.tags)}" if entry.tags else ""
        lines.append(f"  {entry.date} {events} [{entry.growth_type}/{entry.intensity}] {entry.title}{tags}")
    return "\n".join(lines).strip()


def render_crossdate(entries: List[Entry], evidence: List[CrossDateEvidence]) -> str:
    matches = crossdate(entries, evidence)
    if not matches:
        return "No cross-dating matches. Import evidence CSV with date,source,description."
    lines = ["Cross-dating matches"]
    for match in matches:
        lines.append(f"{match['entry_date']} {match['entry_title']} confidence={match['confidence']}")
        for ev in match["evidence"]:
            lines.append(f"  - {ev['date']} {ev['source']}: {ev['description']}")
    rate = len(matches) / len(entries) * 100 if entries else 0
    lines.append(f"Corroboration rate: {len(matches)}/{len(entries)} entries ({rate:.0f}%)")
    return "\n".join(lines)


def render_report(rings: List[RingYear], entries: List[Entry], evidence: List[CrossDateEvidence]) -> str:
    summary = retrospective_summary(rings)
    lines = [
        "Dendro retrospective report",
        "===========================",
        f"Years observed: {summary.get('years', 0)}",
        f"Entries: {summary.get('entries', 0)}",
        f"Evidence records: {len(evidence)}",
        f"Widest ring year: {summary.get('widest')}",
        f"Narrowest ring year: {summary.get('narrowest')}",
        f"Frost years: {', '.join(map(str, summary.get('frost_years', []))) or 'none'}",
        f"False-ring years: {', '.join(map(str, summary.get('false_years', []))) or 'none'}",
        f"Pointer years: {', '.join(map(str, summary.get('pointer_years', []))) or 'none'}",
        "",
        render_rings(rings),
        "",
        render_crossdate(entries, evidence),
    ]
    return "\n".join(lines)


def export_json(entries: List[Entry], evidence: List[CrossDateEvidence], rings: List[RingYear]) -> str:
    return json.dumps({
        "entries": [e.to_dict() for e in entries],
        "evidence": [e.to_dict() for e in evidence],
        "rings": [r.to_dict() for r in rings],
    }, indent=2, sort_keys=True) + "\n"


def export_csv(entries: List[Entry]) -> str:
    import csv
    import io
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=["date", "title", "text", "tags", "growth_type", "intensity", "events"])
    writer.writeheader()
    for e in entries:
        writer.writerow({
            "date": e.date,
            "title": e.title,
            "text": e.text,
            "tags": ";".join(e.tags),
            "growth_type": e.growth_type or "",
            "intensity": e.intensity or "",
            "events": ";".join(e.events),
        })
    return buf.getvalue()
