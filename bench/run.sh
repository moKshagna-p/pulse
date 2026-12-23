#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
if ! command -v blood >/dev/null 2>&1; then
    export PATH="$PATH:$PWD/../.codex/blood/bin"
fi
blood build viewer.main --release -o pulse
if [ "${1:-}" = "--pages" ]; then
    exec uv run bench/pages.py
fi
if [ "${1:-}" = "--compact" ] || [ "${1:-}" = "--releases" ] || [ "${1:-}" = "--async" ]; then
    PYTHONDONTWRITEBYTECODE=1 exec uv run bench/run.py "$@"
fi
blood build official.main --release -o bench/official/official
if [ "${1:-}" = "--kit" ] || [ "${1:-}" = "--blood" ]; then
    PYTHONDONTWRITEBYTECODE=1 exec uv run bench/run.py "$1"
fi
(cd bench/rat && cargo build --locked --release)
(cd bench/tea && go build -mod=readonly -o tea .)
PYTHONDONTWRITEBYTECODE=1 exec uv run bench/run.py "$@"
