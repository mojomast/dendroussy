# Dendroussy

Dendroussy is a stdlib-first Python CLI journaling system that treats a life journal like a tree cross-section. Each year becomes a growth ring; entries influence ring width, growth phase, and event markers such as frost rings, false rings, and pointer years.

## Features

- Local JSON storage at `.dendro/dendro.json` under a path you choose.
- Commands: `init`, `add-entry`, `import-csv`, `rings`, `timeline`, `crossdate`, `report`, `export`.
- Dataclass models for `Entry`, `RingYear`, and `CrossDateEvidence`.
- Keyword-based classification of:
  - early wood / late wood / mixed growth
  - intensity from 1–5
  - frost, false-ring, and pointer events
- ASCII visualization where wide bars mean high growth intensity.
- Manual CSV cross-dating evidence matched by exact date or year.
- A 5-year retrospective demo in `examples/`.

## Install for development

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e . pytest
```

The package name is `dendroussy`; the console script is `dendro`.

## Quick start

```bash
dendro init --path ./my-journal

dendro add-entry --path ./my-journal \
  --date 2024-10-02 \
  --title "Breakthrough" \
  --text "Promotion and breakthrough: proud, grateful, healthy, and confident after years of healing." \
  --tags "career,pointer"

dendro rings --path ./my-journal
dendro timeline --path ./my-journal
dendro report --path ./my-journal
```

## CSV import

Entry CSVs accept headers such as:

```csv
date,title,text,tags
2022-09-03,New city,"Moved to a new city and learned routines",move;growth
```

Evidence CSVs accept:

```csv
date,source,description
2022-09-03,receipt,Moving truck receipt
```

Import them:

```bash
dendro import-csv --path ./my-journal examples/five_year_entries.csv --kind entries
dendro import-csv --path ./my-journal examples/five_year_evidence.csv --kind evidence
```

`--kind auto` detects evidence when `source` and `description` headers are present and no `text` column exists.

## Demo: 5-year retrospective

```bash
rm -rf /tmp/dendro-demo
dendro init --path /tmp/dendro-demo
dendro import-csv --path /tmp/dendro-demo examples/five_year_entries.csv --kind entries
dendro import-csv --path /tmp/dendro-demo examples/five_year_evidence.csv --kind evidence
dendro rings --path /tmp/dendro-demo
dendro crossdate --path /tmp/dendro-demo
dendro report --path /tmp/dendro-demo
```

Expected visualization markers:

- `*` frost ring: traumatic or shock events (illness, layoff, grief, crisis)
- `!` false ring: deceptive progress or burnout
- `^` pointer year: unusually important or statistically standout year
- `·` ordinary ring

## Storage format

The journal is a single JSON document:

```json
{
  "schema_version": 1,
  "entries": [],
  "evidence": [],
  "meta": {"app": "dendroussy"}
}
```

It is intentionally portable, human-readable, and cloud-free.

## Export

```bash
dendro export --path ./my-journal --format json > analyzed.json
dendro export --path ./my-journal --format csv --output entries.csv
```

JSON export includes analyzed rings; CSV export includes entries.

## Tests

```bash
pytest
```

The test suite covers models, storage, analyzer rules, rendering, CSV import, CLI commands, export, and demo data.
