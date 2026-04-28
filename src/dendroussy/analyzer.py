from __future__ import annotations

import statistics
from collections import Counter, defaultdict
from typing import Dict, Iterable, List, Tuple

from .models import CrossDateEvidence, Entry, RingYear

EARLY_KEYWORDS = {
    "start", "started", "begin", "began", "new", "learn", "learned", "launch", "launched",
    "move", "moved", "growth", "opportunity", "creative", "build", "built", "habit", "energy",
}
LATE_KEYWORDS = {
    "reflect", "reflection", "rest", "settle", "settled", "consolidate", "integrate", "finish",
    "finished", "quiet", "maintain", "maintenance", "practice", "wisdom", "stable", "routine",
}
POSITIVE_KEYWORDS = {
    "joy", "happy", "proud", "love", "win", "won", "success", "strong", "healthy", "grateful",
    "breakthrough", "promotion", "friend", "friends", "healed", "calm", "confident", "meaning",
}
NEGATIVE_KEYWORDS = {
    "loss", "lost", "grief", "burnout", "burned", "sad", "sick", "illness", "pain", "fear",
    "lonely", "stress", "anxious", "failed", "breakup", "layoff", "laid", "crisis", "trauma",
}
FROST_KEYWORDS = {"trauma", "death", "divorce", "breakup", "hospital", "illness", "surgery", "layoff", "lost job", "grief"}
FALSE_KEYWORDS = {"burnout", "hustle", "overwork", "fake", "deceptive", "unsustainable", "exhausted", "crunch"}
POINTER_KEYWORDS = {"moved", "birth", "married", "wedding", "graduated", "promotion", "breakthrough", "first", "last", "changed everything"}


def tokenize(text: str) -> List[str]:
    cleaned = "".join(ch.lower() if ch.isalnum() else " " for ch in text)
    return [part for part in cleaned.split() if part]


def contains_phrase(text: str, phrase: str) -> bool:
    return phrase in text.lower()


def classify_entry(entry: Entry) -> Entry:
    """Fill missing growth_type, intensity, and event markers from keyword rules."""
    text = f"{entry.title} {entry.text} {' '.join(entry.tags)}".lower()
    words = tokenize(text)
    counts = Counter(words)

    early = sum(counts[k] for k in EARLY_KEYWORDS)
    late = sum(counts[k] for k in LATE_KEYWORDS)
    growth_type = entry.growth_type or ("early" if early > late else "late" if late > early else "mixed")

    positive = sum(counts[k] for k in POSITIVE_KEYWORDS)
    negative = sum(counts[k] for k in NEGATIVE_KEYWORDS)
    raw = 3 + positive - negative
    if early or late:
        raw += min(2, early + late)
    intensity = entry.intensity if entry.intensity is not None else max(1, min(5, raw))

    events = set(entry.events)
    if any(contains_phrase(text, k) for k in FROST_KEYWORDS):
        events.add("frost")
    if any(contains_phrase(text, k) for k in FALSE_KEYWORDS):
        events.add("false")
    if any(contains_phrase(text, k) for k in POINTER_KEYWORDS):
        events.add("pointer")

    entry.growth_type = growth_type
    entry.intensity = intensity
    entry.events = sorted(events)
    return entry


def build_rings(entries: Iterable[Entry], evidence: Iterable[CrossDateEvidence] = ()) -> List[RingYear]:
    classified = [classify_entry(e) for e in entries]
    by_year: Dict[int, List[Entry]] = defaultdict(list)
    for entry in classified:
        by_year[entry.year].append(entry)
    evidence_by_year: Dict[int, int] = defaultdict(int)
    for item in evidence:
        evidence_by_year[item.year] += 1

    rings: List[RingYear] = []
    for year in sorted(set(by_year) | set(evidence_by_year)):
        es = sorted(by_year.get(year, []), key=lambda e: e.date)
        if es:
            avg = sum(e.intensity or 1 for e in es) / len(es)
            width = max(1, min(10, round(avg + min(4, len(es) / 2))))
            growth_type = Counter(e.growth_type or "mixed" for e in es).most_common(1)[0][0]
            events = sorted({ev for e in es for ev in e.events})
        else:
            avg = 0.0
            width = 1
            growth_type = "evidence-only"
            events = []
        rings.append(RingYear(year=year, entries=es, intensity=round(avg, 2), width=width, growth_type=growth_type, events=events, evidence_count=evidence_by_year[year]))

    if rings:
        widths = [r.width for r in rings]
        if len(widths) > 1:
            mean = statistics.mean(widths)
            stdev = statistics.pstdev(widths) or 1
            for ring in rings:
                if abs(ring.width - mean) >= stdev * 1.0 or "pointer" in ring.events:
                    ring.pointer = True
                    if "pointer" not in ring.events:
                        ring.events.append("pointer")
        else:
            rings[0].pointer = "pointer" in rings[0].events
    return rings


def crossdate(entries: Iterable[Entry], evidence: Iterable[CrossDateEvidence]) -> List[Dict[str, object]]:
    """Match memories with external evidence by exact date first, then shared year."""
    es = list(entries)
    evs = list(evidence)
    matches: List[Dict[str, object]] = []
    for entry in es:
        exact = [ev for ev in evs if ev.date == entry.date]
        year = [ev for ev in evs if ev.year == entry.year and ev.date != entry.date]
        if exact or year:
            confidence = "high" if exact else "medium"
            matched = exact or year[:3]
            matches.append({
                "entry_id": entry.id,
                "entry_date": entry.date,
                "entry_title": entry.title,
                "confidence": confidence,
                "evidence": [m.to_dict() for m in matched],
            })
    return sorted(matches, key=lambda m: (m["entry_date"], m["entry_title"]))


def retrospective_summary(rings: List[RingYear]) -> Dict[str, object]:
    if not rings:
        return {"years": 0, "widest": None, "narrowest": None, "frost_years": [], "false_years": [], "pointer_years": []}
    widest = max(rings, key=lambda r: (r.width, len(r.entries)))
    narrowest = min(rings, key=lambda r: (r.width, -len(r.entries)))
    return {
        "years": len(rings),
        "entries": sum(len(r.entries) for r in rings),
        "widest": widest.year,
        "narrowest": narrowest.year,
        "frost_years": [r.year for r in rings if "frost" in r.events],
        "false_years": [r.year for r in rings if "false" in r.events],
        "pointer_years": [r.year for r in rings if r.pointer],
    }
