# Changelog

All notable changes to this repository appear in this file.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-12-30

### Added

- Build and serve the Vangrail WebAssembly browser kernel from
  `scripts/vangrail_kernel.rs` with reproducible path remapping and parity
  tests.
- Name every section permalink on page load for keyboard and screen-reader
  navigation.
- Expose `pixi run -e docs ask-ingest` and `scripts/merge_ask_pack.py` so
  external Ask references refresh without losing chapter word counts or storing
  local cache paths.
- Add Open Graph and Twitter image dimensions and alternative text on every
  generated chapter page.
- Add repository standards files (`.editorconfig`, `cog.toml`, `SECURITY.md`,
  and `.github/ttech-public-actions`).

### Changed

- Trace patch selection, test failures, and cross-stack comparisons to their
  build inputs in chapters 17, 23, and 26.
