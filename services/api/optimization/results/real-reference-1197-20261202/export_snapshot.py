"""Rebuild the PR #13 public reference snapshot, never the verified-meal pool."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT))
from services.api import campus_menu


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True)
    args = cli.parse_args()
    source = ROOT / "services/api/campus_data/zjut-20261202.csv"
    sources = ROOT / "services/api/campus_data/zjut-20261202-sources.csv"
    with TemporaryDirectory() as temp:
        db = Path(temp) / "campus.sqlite3"
        stats = campus_menu.import_catalog(source, sources, path=db)
        with patch.dict(os.environ, {"NUTRICAMPUS_CAMPUS_DB": str(db)}):
            rows = campus_menu.menu()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps({"dishes": rows}, ensure_ascii=False))
    normalized = json.dumps(rows, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    print(json.dumps({"mode": "campus_reference", "supply": "unknown",
                      "review_state": "needs_review", "import": stats,
                      "normalized_sha256": hashlib.sha256(normalized).hexdigest(),
                      "csv_sha256": hashlib.sha256(source.read_bytes()).hexdigest()}, ensure_ascii=False))


if __name__ == "__main__":
    main()
