"""Build the BM25 index for a fresh book or a refresh of its references."""

from __future__ import annotations

import math
import re
from collections import Counter

K1 = 1.2
B = 0.75
VERSION = "0.1.0"
TOKEN_RE = re.compile(r"[a-z0-9_]{2,}")


def tokenize(text: str) -> list[str]:
    out: list[str] = []
    for raw in TOKEN_RE.findall(text.lower()):
        out.append(raw)
        if "_" in raw:
            out.extend(part for part in raw.split("_") if len(part) >= 2)
    return out


def external_chunks(raw: list[dict]) -> list[dict]:
    """Keep the source and link of each passage in the search results."""
    out: list[dict] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        text = str(item.get("text") or "")
        if len(text.strip()) < 40:
            continue
        out.append(
            {
                "doc": str(item.get("doc") or item.get("source") or "external"),
                "anchor": str(item.get("anchor") or ""),
                "title": str(item.get("title") or ""),
                "crumb": str(item.get("crumb") or item.get("origin") or ""),
                "kind": str(item.get("kind") or "docs"),
                "origin": str(item.get("origin") or ""),
                "source": str(item.get("source") or "external"),
                "name": str(item.get("name") or ""),
                "text": text,
                "url": str(item.get("url") or ""),
            }
        )
    return out


def pack_chunks(raw: list[dict], book: list[dict] | None = None) -> dict:
    """Keep counts from the full book text when only the excerpt survives."""
    chunks = []
    df: Counter = Counter()
    for item in book or []:
        if item.get("source") not in (None, "", "book"):
            continue
        saved = dict(item, id=f"c{len(chunks)}", source="book")
        if not saved.get("origin"):
            saved["origin"] = "this book"
        chunks.append(saved)
        df.update(saved["tf"].keys())
    for i, c in enumerate(raw, start=len(chunks)):
        # The title and the identifier each carry twice the weight of the body.
        body = tokenize(c["text"])
        title = tokenize(c.get("title", "")) + tokenize(c.get("name", ""))
        toks = body + title + title
        tf = Counter(toks)
        for term in tf:
            df[term] += 1
        chunks.append(
            {
                "id": f"c{i}",
                "doc": c.get("doc", ""),
                "url": c.get("url", ""),
                "anchor": c.get("anchor", ""),
                "title": c.get("title", ""),
                "crumb": c.get("crumb", ""),
                "kind": c.get("kind", "prose"),
                "origin": c.get("origin", ""),
                "source": c.get("source", ""),
                "name": c.get("name", ""),
                "text": c["text"][:1400],
                "dl": len(toks),
                "tf": dict(sorted(tf.items())),
            }
        )
    n = len(chunks)
    avgdl = sum(c["dl"] for c in chunks) / max(n, 1)
    idf = {
        term: math.log(1.0 + (n - freq + 0.5) / (freq + 0.5))
        for term, freq in sorted(df.items())
    }
    return {
        "version": VERSION,
        "k1": K1,
        "b": B,
        "n": n,
        "avgdl": avgdl,
        "idf": idf,
        "chunks": chunks,
    }
