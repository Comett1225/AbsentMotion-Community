#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ "${1:-}" = "--rust" ]; then
    cargo build --release --target wasm32-unknown-unknown --manifest-path rust/Cargo.toml
    cp rust/target/wasm32-unknown-unknown/release/physics.wasm ../src/physics.wasm
else
    clang --target=wasm32 -O2 -nostdlib -fno-builtin -Wl,--no-entry -Wl,--export-dynamic -Wl,--allow-undefined -Wl,--strip-all -o ../src/physics.wasm physics.c
fi
