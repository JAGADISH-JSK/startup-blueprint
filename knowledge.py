"""Locally curated sources and dates on which the referenced pages were checked."""
import json
from pathlib import Path

REFERENCES = json.loads(Path(__file__).with_name("references.json").read_text(encoding="utf-8"))
SOURCES = [(r["category"], r["title"], r["url"], r["keywords"], r["body"]) for r in REFERENCES]
CHECKED = {r["title"]: r.get("checked") for r in REFERENCES}
