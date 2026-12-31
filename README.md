# EasyBuild book

An interactive book describing EasyBuild internals for readers who read code
and have not installed EasyBuild.

EasyBuild maintains reference documentation and a workshop series that lead to
a working installation. Those guides leave open why an easyconfig uses Python
syntax, why a toolchain forms a hierarchy rather than a flat label, and why a
dependency version pins an exact build target. Every chapter here answers those
structural questions.

The browser samples execute tables exported from
[eb-stack](https://eb-stack.rgoswami.me) when the book compiles: easyblock name
encoding, template constants, and Free and Open Source Software (`foss`)
toolchain hierarchies. The `eb-stack` engine reads foreign and EasyBuild
recipes, resolves dependency graphs with Resolvo, writes standard `.eb` files,
and runs campaigns through EasyBuild. Interactive pages avoid compiling C or
Fortran in the browser; compiler runs appear as recorded transcripts.

## Status

Four chapters open the draft with live exercises up front.

The in-page engine runs as a table-backed interpreter covering `parse`,
`template`, `easyblock`, `hierarchy`, `modname`, `solve`, `lint`, and `emit`.
Press Escape on any page to open the playground. Native `eb-stack` crates depend
on `ureq` and `fs2`, while the browser pages keep a drop-in contract ready for a
future `wasm32` build.

## Build

Book builds require Emacs and Sphinx inside a `pixi` environment rather than
system packages on `PATH`.

```sh
pixi run -e docs all
```

One command builds all three outputs from the same Org source:

| Task | Output | Widgets |
|---|---|---|
| `pixi run -e docs html` | `build/html`, page per chapter | live |
| `pixi run -e docs singlehtml` | `build/singlehtml`, one page | live |
| `pixi run -e docs epub` | `build/epub` | code listings only |

Run `pixi run -e docs mkrst` for Org export, `pixi run -e docs engine-data` to
refresh the exported tables, and `pixi run -e docs clean` to remove generated
`.rst` files and `build/`.

Table refresh calls `eb-stack`. Set `EB_STACK` to the binary path when the
binary sits outside `PATH`.

### Browser scoring kernel

`scripts/build-vangrail.sh` compiles `scripts/vangrail_kernel.rs` into
`source/_static/vangrail_kernel.wasm` with remapped paths and stripped symbols,
and `node scripts/test-vangrail-kernel.js` verifies bucket and score parity
against the Vangrail rules.

### Updating the search index

`pixi run -e docs ask-ingest` fetches the Git remotes in
`source/ask-sources.toml` into the gitignored cache named by `.ask-cache`. Pass
`--offline` to reuse existing clones. The HTML build combines external passages
with book chapters, and `pixi run -e docs python scripts/merge_ask_pack.py`
refreshes an existing HTML search pack while preserving full-chapter word
counts.

## Layout

```
orgmode/            book prose in Org format (the sole editable source)
export.el           Emacs batch export from orgmode/ to source/*.rst
source/conf.py      Sphinx configuration for HTML, single-HTML, and EPUB
source/_ext/        Sphinx extensions for widgets, knowls, lessons, and Ask
source/_static/     stylesheets, browser scripts, diagrams, and exported tables
source/*.rst        generated files, excluded from version control
```

Authors edit Org files under `orgmode/` and leave generated `.rst` files
untouched. Custom `eb` blocks mount widgets:

```org
#+begin_src easyconfig :widget parse
name = 'zlib'
version = '1.3.1'
#+end_src
```

Widget definitions use `src` blocks rather than special blocks so Org markup
leaves characters such as `_` in `source_urls` verbatim. Each `:widget` value
names a registered widget in `source/_ext/eb_widget.py`, so typos fail the
build.

## Why Sphinx builds all three formats

Sphinx provides native HTML, single-HTML, and Electronic Publication (EPUB)
builders, pairs cleanly with the existing Org-to-reStructuredText export
pipeline, and mounts interactive widgets through plain `div` directives without
a frontend framework.

Sphinx avoids heavy Python runtimes such as `jupyterlite-sphinx` and
`sphinx-thebe` since the browser engine uses compact JavaScript and WebAssembly
modules.

## License

Prose carries the Creative Commons Attribution 4.0 International license; code
carries the Massachusetts Institute of Technology (MIT) license.
