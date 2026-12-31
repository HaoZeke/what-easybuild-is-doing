"""Collect the book's sections, examples and exercises for local search.

The builder knows the target for a section in each edition. It resolves
chapter links here and keeps the original URLs for external sources.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from docutils import nodes
from sphinx.util import logging

from eb_ask_index import VERSION, external_chunks, pack_chunks, tokenize

__version__ = VERSION
logger = logging.getLogger(__name__)

#: Words a question is asked with rather than answered from.
STOP = frozenset(
    """
    the and for that this with what how why when where which are was were
    does did doing have has had been being from into out not but can could
    should would will you your our its their them they it is be of in on to
    at by as or if do about over under than then there here all any some
    """.split()
)


def query_tokens(text: str) -> list[str]:
    return [t for t in tokenize(text) if t not in STOP]


def _section_title(section: nodes.Element) -> str:
    for child in section.children:
        if isinstance(child, nodes.title):
            return child.astext()
    return ""


def _own_text(section: nodes.Element) -> str:
    """A section's own text, excluding the sections nested inside it."""
    parts = []
    for child in section.children:
        if isinstance(child, nodes.section):
            continue
        if isinstance(child, nodes.title):
            continue
        parts.append(child.astext())
    return "\n".join(parts)


def _anchor(node: nodes.Element) -> str:
    ids = node.get("ids") or []
    return ids[0] if ids else ""


def _enclosing_anchor(node: nodes.Element) -> str:
    """The nearest anchor a link can actually reach.

    Transcripts and lesson blocks do not all carry ids of their own, and a
    result that cannot be linked to is a result a reader cannot open. So the
    nearest ancestor with an id decides where the reader lands.
    """
    cur = node
    while cur is not None:
        anchor = _anchor(cur)
        if anchor:
            return anchor
        cur = cur.parent
    return ""


def _is_transcript(node) -> bool:
    return isinstance(node, nodes.container) and "eb-transcript" in (
        node.get("classes") or []
    )


def _external_chunks(app) -> list[dict]:
    """Chunks from EasyBuild / EESSI / eb-stack, written by ingest_ask_sources.

    The file is optional. A book built without the trees still ranks its own
    pages; a book built after ingest ranks those pages too.
    """
    src = Path(app.srcdir) / "_static" / "eb-ask-external.json"
    if not src.is_file():
        return []
    try:
        data = json.loads(src.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as err:
        logger.warning("ask: could not read %s (%s)", src, err)
        return []
    raw = data.get("chunks") if isinstance(data, dict) else data
    if not isinstance(raw, list):
        logger.warning("ask: %s is not a chunk list", src)
        return []
    out = external_chunks(raw)
    logger.info("eb_ask: %d external chunks from %s", len(out), src.name)
    return out


def _chunks_for_doc(env, docname: str, doctree: nodes.document) -> list[dict]:
    chunks: list[dict] = []
    doc_title = env.titles.get(docname)
    crumb = doc_title.astext() if doc_title is not None else docname

    for section in doctree.findall(nodes.section):
        text = _own_text(section)
        if len(text.strip()) >= 40:
            chunks.append(
                {
                    "doc": docname,
                    "anchor": _anchor(section),
                    "title": _section_title(section) or crumb,
                    "crumb": crumb,
                    "kind": "prose",
                    "origin": "this book",
                    "source": "book",
                    "text": text,
                }
            )

    # The finer grain. A definition, an exercise and an error message are
    # things a reader asks for by name, and folding them into whichever
    # section is longest makes them unreachable: BM25 divides by length, so
    # a two-line definition inside a long chapter loses to the chapter.
    for node in doctree.findall():
        tag = node.__class__.__name__
        if tag == "eb_detail":
            chunks.append(
                {
                    "doc": docname,
                    "anchor": _anchor(node) or _enclosing_anchor(node),
                    "title": node.get("eb_title", ""),
                    "crumb": crumb,
                    "kind": node.get("eb_kind", "reference"),
                    "origin": "this book",
                    "source": "book",
                    "name": node.get("eb_name", ""),
                    "text": node.astext(),
                }
            )
        elif tag == "exercise_node":
            chunks.append(
                {
                    "doc": docname,
                    "anchor": node.get("target_id", "")
                    or _enclosing_anchor(node),
                    "title": node.get("title", "") or "exercise",
                    "crumb": crumb,
                    "kind": "exercise",
                    "origin": "this book",
                    "source": "book",
                    "name": node.get("ident", ""),
                    "text": node.astext(),
                }
            )
        elif _is_transcript(node):
            caption = ""
            for child in node.children:
                if isinstance(child, nodes.paragraph) and "eb-transcript-caption" in (
                    child.get("classes") or []
                ):
                    caption = child.astext()
                    break
            chunks.append(
                {
                    "doc": docname,
                    "anchor": _enclosing_anchor(node),
                    "title": caption or "a recording",
                    "crumb": crumb,
                    "kind": "transcript",
                    "origin": "this book",
                    "source": "book",
                    "text": node.astext(),
                }
            )
    return chunks


def _build_pack(app) -> dict:
    env = app.env
    raw: list[dict] = []
    for docname in sorted(env.all_docs):
        try:
            doctree = env.get_doctree(docname)
        except Exception as err:  # a document Sphinx could not give us
            logger.warning("ask: no doctree for %s (%s)", docname, err)
            continue
        raw.extend(_chunks_for_doc(env, docname, doctree))
    for chunk in raw:
        try:
            page = app.builder.get_target_uri(chunk["doc"]).split("#")[0]
        except Exception:
            page = chunk["doc"]
        anchor = chunk["anchor"]
        chunk["url"] = f"{page}#{anchor}" if anchor else page
    raw.extend(_external_chunks(app))
    return pack_chunks(raw)


def _write_pack(app, exc):
    if exc is not None or app.builder.name.startswith("epub"):
        return
    if not app.builder.name.startswith(("html", "dirhtml", "singlehtml")):
        return
    pack = _build_pack(app)
    out = Path(app.builder.outdir) / "_static" / "eb-ask-pack.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(pack, sort_keys=False) + "\n", encoding="utf-8")
    kinds = Counter(c["kind"] for c in pack["chunks"])
    logger.info(
        "eb_ask: %d chunks (%s), %d terms, pack %.0f kB",
        len(pack["chunks"]),
        ", ".join(f"{k} {v}" for k, v in sorted(kinds.items())),
        len(pack["idf"]),
        out.stat().st_size / 1024.0,
    )


def _register_assets(app):
    if app.builder.name.startswith("epub"):
        return
    app.add_css_file("eb-ask.css")
    app.add_js_file("eb-ask.js", loading_method="defer")


def setup(app):
    app.connect("builder-inited", _register_assets)
    app.connect("build-finished", _write_pack)
    return {
        "version": __version__,
        "parallel_read_safe": True,
        "parallel_write_safe": True,
    }
