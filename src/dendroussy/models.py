from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import UTC, date, datetime
from typing import Any, Dict, List, Optional
from uuid import uuid4


def parse_date(value: str) -> date:
    """Parse an ISO date or datetime string to a date."""
    if not value:
        raise ValueError("date is required")
    text = value.strip()
    try:
        return date.fromisoformat(text[:10])
    except ValueError as exc:
        raise ValueError(f"expected ISO date YYYY-MM-DD, got {value!r}") from exc


@dataclass
class Entry:
    id: str
    date: str
    title: str
    text: str
    tags: List[str] = field(default_factory=list)
    growth_type: Optional[str] = None
    intensity: Optional[int] = None
    events: List[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"))

    @property
    def year(self) -> int:
        return parse_date(self.date).year

    @classmethod
    def create(
        cls,
        date_value: str,
        text: str,
        title: str = "",
        tags: Optional[List[str]] = None,
        growth_type: Optional[str] = None,
        intensity: Optional[int] = None,
        events: Optional[List[str]] = None,
    ) -> "Entry":
        parse_date(date_value)
        return cls(
            id=str(uuid4()),
            date=date_value[:10],
            title=title.strip() or date_value[:10],
            text=text.strip(),
            tags=tags or [],
            growth_type=growth_type,
            intensity=intensity,
            events=events or [],
        )

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Entry":
        return cls(
            id=data.get("id") or str(uuid4()),
            date=data["date"][:10],
            title=data.get("title") or data["date"][:10],
            text=data.get("text", ""),
            tags=list(data.get("tags") or []),
            growth_type=data.get("growth_type"),
            intensity=data.get("intensity"),
            events=list(data.get("events") or []),
            created_at=data.get("created_at") or datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class CrossDateEvidence:
    id: str
    date: str
    source: str
    description: str
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"))

    @property
    def year(self) -> int:
        return parse_date(self.date).year

    @classmethod
    def create(cls, date_value: str, source: str, description: str) -> "CrossDateEvidence":
        parse_date(date_value)
        return cls(id=str(uuid4()), date=date_value[:10], source=source.strip(), description=description.strip())

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CrossDateEvidence":
        return cls(
            id=data.get("id") or str(uuid4()),
            date=data["date"][:10],
            source=data.get("source", "manual"),
            description=data.get("description", ""),
            created_at=data.get("created_at") or datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class RingYear:
    year: int
    entries: List[Entry] = field(default_factory=list)
    intensity: float = 0.0
    width: int = 1
    growth_type: str = "mixed"
    events: List[str] = field(default_factory=list)
    evidence_count: int = 0
    pointer: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "year": self.year,
            "entry_count": len(self.entries),
            "intensity": self.intensity,
            "width": self.width,
            "growth_type": self.growth_type,
            "events": self.events,
            "evidence_count": self.evidence_count,
            "pointer": self.pointer,
        }
