#!/usr/bin/env bash
set -euo pipefail
if [ -z "${CANVAS_STUDIO_PROFILE+x}" ]; then
    studio_profile_file="${XDG_CONFIG_HOME:-$HOME/.config}/canvas-studio/profile"
    studio_owner_profile=""
    if [ -f "$studio_profile_file" ]; then read -r studio_owner_profile < "$studio_profile_file" || true; fi
    if [ "$studio_owner_profile" = personal ]; then export CANVAS_STUDIO_PROFILE=personal;
    else export CANVAS_STUDIO_PROFILE=publishing; fi
fi
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ -x "$SCRIPT_DIR/canvas-studio" ]; then
    exec "$SCRIPT_DIR/canvas-studio" "$@"
elif [ -x "$SCRIPT_DIR/target/release/canvas-studio" ]; then
    exec "$SCRIPT_DIR/target/release/canvas-studio" "$@"
elif [ -x "$SCRIPT_DIR/target/debug/canvas-studio" ]; then
    exec "$SCRIPT_DIR/target/debug/canvas-studio" "$@"
else
    if ! command -v cargo >/dev/null 2>&1 && [ -n "${HOME:-}" ]; then
        export PATH="$HOME/.cargo/bin:$PATH"
    fi
    if ! command -v cargo >/dev/null 2>&1; then
        echo "Install Rust to build from source, or download a binary from GitHub Releases." >&2
        exit 1
    fi
    cargo run --release --manifest-path "$SCRIPT_DIR/Cargo.toml" -- "$@"
fi
