#!/bin/bash
# Build o1-netconfd-rs (if needed), start an isolated per-run server instance with
# its own temp state file, PID tracker, and localhost port, run o1demo.py against
# TARGET=rust, and clean up ONLY this invocation's process and temporary state.
set -euo pipefail

cd "$(dirname "$0")"

if [[ -x ".venv/bin/python" ]]; then
    PYTHON_BIN=".venv/bin/python"
else
    PYTHON_BIN="python3"
fi

RUST_DIR="${RUST_DIR:-$(cd .. && pwd)/o1-netconfd-rs}"
RUST_BIN="${RUST_NETCONFD_BIN:-$RUST_DIR/target/release/o1-netconfd-rs}"

if [[ ! -x "$RUST_BIN" ]]; then
    if [[ -f "$RUST_DIR/Cargo.toml" ]]; then
        cargo build --release --manifest-path "$RUST_DIR/Cargo.toml"
    else
        echo "ERROR: o1-netconfd-rs binary not found at $RUST_BIN and checkout not found at $RUST_DIR" >&2
        exit 1
    fi
elif [[ -f "$RUST_DIR/Cargo.toml" && "${SKIP_RUST_BUILD:-0}" != "1" ]]; then
    cargo build --release --manifest-path "$RUST_DIR/Cargo.toml"
fi

HOST="${NC_HOST:-127.0.0.1}"
if [[ -n "${NC_PORT:-}" ]]; then
    PORT="$NC_PORT"
else
    PORT="$("$PYTHON_BIN" -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()')"
fi

OWN_RUN_DIR=0
if [[ -n "${RUST_RUN_DIR:-}" ]]; then
    RUN_DIR="$RUST_RUN_DIR"
    mkdir -p "$RUN_DIR"
else
    RUN_DIR="$(mktemp -d "${TMPDIR:-/tmp}/o1-netconfd-rs.XXXXXX")"
    OWN_RUN_DIR=1
fi

STATE_FILE="${RUST_STATE_FILE:-$RUN_DIR/state.json}"
PID_FILE="${RUST_PID_FILE:-$RUN_DIR/server.pid}"
LOG_FILE="${RUST_LOG_FILE:-$RUN_DIR/server.log}"

cleanup() {
    if [[ -f "$PID_FILE" ]]; then
        local pid
        pid="$(cat "$PID_FILE" 2>/dev/null || true)"
        if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
            kill "$pid" 2>/dev/null || true
            wait "$pid" 2>/dev/null || true
        fi
    fi
    if [[ "$OWN_RUN_DIR" == "1" && -d "$RUN_DIR" ]]; then
        rm -rf "$RUN_DIR"
    fi
}
trap cleanup EXIT INT TERM

rm -f "$STATE_FILE" "${STATE_FILE}.tmp" "${RUN_DIR}/state.redb" "$PID_FILE"

"$RUST_BIN" --listen "${HOST}:${PORT}" --state-file "$STATE_FILE" >"$LOG_FILE" 2>&1 &
echo "$!" >"$PID_FILE"

TARGET=rust NC_HOST="$HOST" NC_PORT="$PORT" \
    RUST_NETCONFD_BIN="$RUST_BIN" \
    RUST_STATE_FILE="$STATE_FILE" \
    RUST_PID_FILE="$PID_FILE" \
    RUST_LOG_FILE="$LOG_FILE" \
    "$PYTHON_BIN" o1demo.py ${@+"$@"}
