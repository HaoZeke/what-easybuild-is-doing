#!/usr/bin/env python3
"""Replace external passages without rebuilding the chapters in Sphinx."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "source" / "_ext"))

from eb_ask_index import external_chunks, pack_chunks  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--book", type=Path, default=ROOT / "build/html/_static/eb-ask-pack.json")
    parser.add_argument(
        "--external",
        type=Path,
        default=ROOT / "source/_static/eb-ask-external.json",
    )
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    book = json.loads(args.book.read_text(encoding="utf-8"))
    ext = json.loads(args.external.read_text(encoding="utf-8"))
    raw = ext["chunks"] if isinstance(ext, dict) else ext
    if not isinstance(raw, list):
        parser.error("expected a list of external passages")
    pack = pack_chunks(external_chunks(raw), book["chunks"])
    out = args.out or args.book
    stage = out.with_suffix(out.suffix + ".tmp")
    stage.write_text(json.dumps(pack, sort_keys=False) + "\n", encoding="utf-8")
    stage.replace(out)
    print(
        f"{pack['n']} chunks, {len(pack['idf'])} terms, {out.stat().st_size / 1024:.0f} kB -> {out}",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
