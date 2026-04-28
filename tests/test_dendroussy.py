import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest

from dendroussy.analyzer import build_rings, classify_entry, crossdate, retrospective_summary, tokenize
from dendroussy.cli import main, split_values
from dendroussy.models import CrossDateEvidence, Entry, parse_date
from dendroussy.renderer import export_csv, export_json, marker_text, render_crossdate, render_report, render_rings, render_timeline
from dendroussy.storage import add_entry, add_evidence, init_store, journal_file, list_entries, list_evidence, load_data


def test_parse_date_accepts_iso():
    assert parse_date("2024-02-03").year == 2024


def test_parse_date_rejects_bad():
    with pytest.raises(ValueError):
        parse_date("03/02/2024")


def test_entry_create_defaults():
    entry = Entry.create("2024-01-01", "hello")
    assert entry.title == "2024-01-01"
    assert entry.year == 2024
    assert entry.id


def test_evidence_create():
    ev = CrossDateEvidence.create("2023-05-02", "photo", "album")
    assert ev.year == 2023
    assert ev.source == "photo"


def test_storage_init_and_load(tmp_path):
    path = init_store(tmp_path)
    assert path == journal_file(tmp_path)
    assert load_data(tmp_path)["schema_version"] == 1


def test_storage_add_entry_and_evidence(tmp_path):
    init_store(tmp_path)
    add_entry(tmp_path, Entry.create("2020-01-01", "started new habit"))
    add_evidence(tmp_path, CrossDateEvidence.create("2020-01-01", "calendar", "habit start"))
    assert len(list_entries(tmp_path)) == 1
    assert len(list_evidence(tmp_path)) == 1


def test_classify_early_positive_pointer():
    entry = classify_entry(Entry.create("2022-01-01", "Moved and learned a new creative habit with joy"))
    assert entry.growth_type == "early"
    assert entry.intensity >= 4
    assert "pointer" in entry.events


def test_classify_late_reflection():
    entry = classify_entry(Entry.create("2023-01-01", "Quiet reflection and stable routine"))
    assert entry.growth_type == "late"


def test_classify_frost_and_false():
    entry = classify_entry(Entry.create("2021-01-01", "Burnout after illness and overwork"))
    assert "frost" in entry.events
    assert "false" in entry.events


def test_tokenize():
    assert tokenize("Hello, Tree-Ring!") == ["hello", "tree", "ring"]


def test_build_rings_groups_years():
    entries = [Entry.create("2020-01-01", "joy new"), Entry.create("2020-02-01", "rest"), Entry.create("2021-01-01", "loss grief")]
    rings = build_rings(entries)
    assert [r.year for r in rings] == [2020, 2021]
    assert rings[0].width >= 1
    assert "frost" in rings[1].events


def test_build_rings_includes_evidence_only_year():
    rings = build_rings([], [CrossDateEvidence.create("2019-01-01", "photo", "x")])
    assert rings[0].year == 2019
    assert rings[0].growth_type == "evidence-only"


def test_crossdate_exact_high():
    e = Entry.create("2024-05-01", "win")
    ev = CrossDateEvidence.create("2024-05-01", "email", "confirmed")
    matches = crossdate([e], [ev])
    assert matches[0]["confidence"] == "high"


def test_crossdate_year_medium():
    e = Entry.create("2024-05-01", "win")
    ev = CrossDateEvidence.create("2024-06-01", "photo", "same year")
    assert crossdate([e], [ev])[0]["confidence"] == "medium"


def test_retrospective_empty():
    assert retrospective_summary([])["years"] == 0


def test_retrospective_summary_values():
    rings = build_rings([Entry.create("2020-01-01", "illness grief"), Entry.create("2021-01-01", "joy success breakthrough")])
    summary = retrospective_summary(rings)
    assert summary["years"] == 2
    assert 2020 in summary["frost_years"]


def test_marker_text():
    assert marker_text(["frost", "false"]) == "*!"
    assert marker_text([]) == "·"


def test_render_rings_empty():
    assert "No rings" in render_rings([])


def test_render_rings_contains_legend():
    out = render_rings(build_rings([Entry.create("2024-01-01", "joy success")]))
    assert "Legend" in out and "2024" in out


def test_render_timeline():
    entry = classify_entry(Entry.create("2024-01-01", "joy", title="A"))
    out = render_timeline([entry])
    assert "Dendro timeline" in out and "A" in out


def test_render_crossdate_no_matches():
    assert "No cross-dating" in render_crossdate([Entry.create("2020-01-01", "x")], [])


def test_render_report():
    entries = [classify_entry(Entry.create("2024-01-01", "joy success"))]
    evidence = [CrossDateEvidence.create("2024-01-01", "email", "ok")]
    out = render_report(build_rings(entries, evidence), entries, evidence)
    assert "Dendro retrospective report" in out
    assert "Corroboration rate" in out


def test_export_json_and_csv():
    entries = [classify_entry(Entry.create("2024-01-01", "joy", title="T"))]
    rings = build_rings(entries)
    assert json.loads(export_json(entries, [], rings))["rings"][0]["year"] == 2024
    csv_out = export_csv(entries)
    assert "date,title,text" in csv_out


def test_split_values():
    assert split_values("a,b; c") == ["a", "b", "c"]


def test_cli_init_add_rings(tmp_path, capsys):
    assert main(["init", "--path", str(tmp_path)]) == 0
    assert main(["add-entry", "--path", str(tmp_path), "--date", "2024-01-01", "--title", "T", "--text", "joy success"]) == 0
    assert main(["rings", "--path", str(tmp_path)]) == 0
    assert "2024" in capsys.readouterr().out


def test_cli_timeline_crossdate_report_export(tmp_path, capsys):
    main(["init", "--path", str(tmp_path)])
    main(["add-entry", "--path", str(tmp_path), "--date", "2024-01-01", "--title", "T", "--text", "joy success"])
    add_evidence(tmp_path, CrossDateEvidence.create("2024-01-01", "email", "confirmed"))
    assert main(["timeline", "--path", str(tmp_path)]) == 0
    assert main(["crossdate", "--path", str(tmp_path)]) == 0
    assert main(["report", "--path", str(tmp_path)]) == 0
    assert main(["export", "--path", str(tmp_path), "--format", "json"]) == 0
    out = capsys.readouterr().out
    assert "Cross-dating matches" in out
    assert '"rings"' in out


def test_cli_import_csv_entries_and_evidence(tmp_path):
    init_store(tmp_path)
    entries_csv = tmp_path / "entries.csv"
    entries_csv.write_text("date,title,text,tags\n2020-01-01,A,new joy,growth\n", encoding="utf-8")
    evidence_csv = tmp_path / "evidence.csv"
    evidence_csv.write_text("date,source,description\n2020-01-01,email,ok\n", encoding="utf-8")
    assert main(["import-csv", "--path", str(tmp_path), str(entries_csv), "--kind", "entries"]) == 0
    assert main(["import-csv", "--path", str(tmp_path), str(evidence_csv), "--kind", "evidence"]) == 0
    assert len(list_entries(tmp_path)) == 1
    assert len(list_evidence(tmp_path)) == 1


def test_cli_missing_store_returns_error(tmp_path, capsys):
    assert main(["rings", "--path", str(tmp_path)]) == 2
    assert "No Dendro journal" in capsys.readouterr().err


def test_module_help_smoke():
    result = subprocess.run([sys.executable, "-m", "dendroussy", "--help"], text=True, capture_output=True, env={"PYTHONPATH": "src"}, cwd=Path(__file__).resolve().parents[1])
    assert result.returncode == 0
    assert "Tree-ring journaling" in result.stdout


def test_examples_demo_files_exist_and_import(tmp_path):
    root = Path(__file__).resolve().parents[1]
    entries = root / "examples" / "five_year_entries.csv"
    evidence = root / "examples" / "five_year_evidence.csv"
    assert entries.exists() and evidence.exists()
    init_store(tmp_path)
    assert main(["import-csv", "--path", str(tmp_path), str(entries), "--kind", "entries"]) == 0
    assert main(["import-csv", "--path", str(tmp_path), str(evidence), "--kind", "evidence"]) == 0
    rings = build_rings(list_entries(tmp_path), list_evidence(tmp_path))
    assert len(rings) == 5
    assert len(crossdate(list_entries(tmp_path), list_evidence(tmp_path))) >= 4
