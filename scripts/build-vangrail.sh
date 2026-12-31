#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
SYSROOT="$(rustc --print sysroot)"
rustc --edition 2024 --crate-type cdylib --target wasm32-unknown-unknown \
    --remap-path-prefix "$PWD"=. \
    --remap-path-prefix "$HOME"=/src \
    --remap-path-prefix "$SYSROOT"=/rust \
    -C debuginfo=0 -C opt-level=s -C panic=abort -C strip=symbols \
    -o source/_static/vangrail_kernel.wasm scripts/vangrail_kernel.rs
