from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from .models import CrossDateEvidence, Entry

STORE_DIR = ".dendro"
STORE_FILE = "dendro.json"
SCHEMA_VERSION = 1


def journal_file(root: str | Path) -> Path:
    return Path(root).expanduser().resolve() / STORE_DIR / STORE_FILE


def default_data() -> Dict[str, Any]:
    return {"schema_version": SCHEMA_VERSION, "entries": [], "evidence": [], "meta": {"app": "dendroussy"}}


def init_store(root: str | Path, force: bool = False) -> Path:
    path = journal_file(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not force:
        return path
    save_data(root, default_data())
    return path


def load_data(root: str | Path) -> Dict[str, Any]:
    path = journal_file(root)
    if not path.exists():
        raise FileNotFoundError(f"No Dendro journal at {path}. Run: dendro init --path {Path(root).expanduser()}")
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    data.setdefault("schema_version", SCHEMA_VERSION)
    data.setdefault("entries", [])
    data.setdefault("evidence", [])
    data.setdefault("meta", {})
    return data


def save_data(root: str | Path, data: Dict[str, Any]) -> None:
    path = journal_file(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, sort_keys=True)
        fh.write("\n")
    tmp.replace(path)


def list_entries(root: str | Path) -> List[Entry]:
    return sorted((Entry.from_dict(x) for x in load_data(root)["entries"]), key=lambda e: (e.date, e.created_at, e.id))


def list_evidence(root: str | Path) -> List[CrossDateEvidence]:
    return sorted((CrossDateEvidence.from_dict(x) for x in load_data(root)["evidence"]), key=lambda e: (e.date, e.source, e.id))


def add_entry(root: str | Path, entry: Entry) -> Entry:
    data = load_data(root)
    data["entries"].append(entry.to_dict())
    save_data(root, data)
    return entry


def add_evidence(root: str | Path, evidence: CrossDateEvidence) -> CrossDateEvidence:
    data = load_data(root)
    data["evidence"].append(evidence.to_dict())
    save_data(root, data)
    return evidence


def replace_entries(root: str | Path, entries: List[Entry]) -> None:
    data = load_data(root)
    data["entries"] = [e.to_dict() for e in entries]
    save_data(root, data)
