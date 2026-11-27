#!/bin/bash
# Build o1-netconfd-rs, start it on 127.0.0.1:8831 with a clean state file,
# run o1demo.py against TARGET=rust, and cleanly stop o1-netconfd-rs on exit.
set -euo pipefail

cd "$(dirname "$0")"

RUST_DIR="${RUST_DIR:-/Users/milanjali/o1-netconfd-rs}"
RUST_BIN="${RUST_NETCONFD_BIN:-$RUST_DIR/target/release/o1-netconfd-rs}"
STATE_FILE="${RUST_STATE_FILE:-/tmp/o1-netconfd-rs/state.json}"
STATE_DIR="$(dirname "$STATE_FILE")"
HOST="${NC_HOST:-127.0.0.1}"
PORT="${NC_PORT:-8831}"
SERVER_PID=""

cleanup() {
    if [[ -n "$SERVER_PID" ]] && kill -0 "$SERVER_PID" 2>/dev/null; then
        kill "$SERVER_PID" 2>/dev/null || true
        wait "$SERVER_PID" 2>/dev/null || true
    fi
    # Also stop any restarted o1-netconfd-rs spawned by o1demo.py (T3a/T3b/T3c).
    pkill -x o1-netconfd-rs 2>/dev/null || true
}
trap cleanup EXIT INT TERM

cargo build --release --manifest-path "$RUST_DIR/Cargo.toml"

if pgrep -x o1-netconfd-rs >/dev/null 2>&1; then
    pkill -x o1-netconfd-rs 2>/dev/null || true
    sleep 0.2
fi

mkdir -p "$STATE_DIR"
rm -f "$STATE_FILE" "${STATE_FILE}.tmp"

"$RUST_BIN" --listen "${HOST}:${PORT}" --state-file "$STATE_FILE" >"$STATE_DIR/server.log" 2>&1 &
SERVER_PID=$!

if [[ -x ".venv/bin/python" ]]; then
    PYTHON_BIN=".venv/bin/python"
else
    PYTHON_BIN="python3"
fi

TARGET=rust NC_HOST="$HOST" NC_PORT="$PORT" \
    RUST_NETCONFD_BIN="$RUST_BIN" RUST_STATE_FILE="$STATE_FILE" \
    "$PYTHON_BIN" o1demo.py ${@+"$@"}
