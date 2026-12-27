#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
if ! command -v blood >/dev/null 2>&1; then
    export PATH="$PATH:$PWD/../.codex/blood/bin"
fi
if [ "${1:-}" = "--yazi" ] || [ "${1:-}" = "--yazi-heavy" ] || [ "${1:-}" = "--yazi-real" ]; then
    if [ "$1" != "--yazi" ]; then
        export PATH="$PATH:$PWD/.codex/chafa-local/bin"
        command -v chafa >/dev/null || { echo "Install chafa for Yazi image previews" >&2; exit 1; }
        chafa --version
    fi
    upstream=$(command -v yazi) || { echo "Install yazi to run the benchmark" >&2; exit 1; }
    "$upstream" --version
    mkdir -p .codex
    blood build files.main --release -o .codex/files-bench
    if [ "$1" = "--yazi-real" ]; then
        exec uv run --with pillow==11.3.0 bench/run.py "$1" .codex/files-bench "$upstream"
    fi
    exec uv run bench/run.py "$1" .codex/files-bench "$upstream"
fi
if [ "${1:-}" = "--git" ]; then
    upstream=$(command -v lazygit) || { echo "Install lazygit to run the benchmark" >&2; exit 1; }
    "$upstream" --version
    mkdir -p .codex
    blood build gitui.main --release -o .codex/gitui-bench
    exec uv run bench/run.py --git .codex/gitui-bench "$upstream"
fi
if [ "${1:-}" = "--fzf-native" ] || [ "${1:-}" = "--fzf-scan" ]; then
    upstream=$(command -v fzf) || { echo "Install fzf to run the benchmark" >&2; exit 1; }
    "$upstream" --version
    mkdir -p examples/fzf/bin
    blood build finder.main --release -o examples/fzf/bin/native
    if [ "$1" = "--fzf-scan" ]; then exec python3 bench/scan.py examples/fzf/bin/native "$upstream"; fi
    exec uv run bench/run.py --fzf-native examples/fzf/bin/native "$upstream"
fi
if [ "${1:-}" = "--fzf-full" ]; then
    examples/fzf/build.sh
    exec uv run bench/run.py --fzf-full examples/fzf/bin/fzf examples/fzf/bin/upstream
fi
if [ "${1:-}" = "--perf" ]; then
    shift
    if [ "${1:-}" = "--compare" ]; then
        [ "$#" -eq 2 ] || { echo "Usage: bench/run.sh --perf --compare BASELINE.json" >&2; exit 2; }
        scratch=$(mktemp -d)
        trap 'rm -rf "$scratch"' EXIT
        blood --frozen bench -k viewer.bench_ --samples 9 --warmup-ms 250 --min-ms 50 --save "$scratch/current.json"
        python3 bench/regression.py "$2" "$scratch/current.json"
        exit 0
    fi
    exec blood --frozen bench -k viewer.bench_ --samples 9 --warmup-ms 250 --min-ms 50 "$@"
fi
if [ "${1:-}" = "--less" ] || [ "${1:-}" = "--fzf" ]; then
    entry=pager
    if [ "$1" = "--fzf" ]; then entry=finder; fi
    scratch=$(mktemp -d)
    trap 'rm -rf "$scratch"' EXIT
    blood build "$entry.main" --release -o "$scratch/$entry"
    uv run bench/run.py "$1" "$scratch/$entry"
    exit 0
fi
if [ "${1:-}" = "--bfzf" ]; then
    exec uv run bench/bfzf.py
fi
if [ "${1:-}" = "--verify" ]; then
    python3 -B -m unittest discover -s bench -p "test_*.py"
    blood --frozen check
    blood --frozen test --release
    scratch=$(mktemp -d)
    trap 'rm -rf "$scratch"' EXIT
    blood --frozen build filter.main --release --opt 2 --lto thin -o "$scratch/filter"
    printf 'abc\nab c\n' > "$scratch/expected"
    printf 'ab c\nskip abc\nabc' | "$scratch/filter" -j 1 -f 'abc !skip' > "$scratch/actual"
    cmp "$scratch/expected" "$scratch/actual"
    status=0
    "$scratch/filter" -f absent < "$scratch/expected" > "$scratch/actual" || status=$?
    [ "$status" -eq 1 ] && [ ! -s "$scratch/actual" ] || exit 1
    blood --frozen build viewer.main --release -o pulse
    output=$(./pulse --help)
    printf '%s\n' "$output" | grep -q 'Usage: pulse'
    for flag in --fast --mmap --tasks --find --outline --follow --markdown --code --diff; do
        status=0
        output=$(./pulse "$flag") || status=$?
        if [ "$status" -ne 2 ] || ! printf '%s\n' "$output" | grep -q 'Usage: pulse'; then
            echo "Expected usage and exit 2 for $flag without FILE" >&2
            exit 1
        fi
    done
    export PYTHONDONTWRITEBYTECODE=1
    uv run bench/run.py --logs
    uv run bench/run.py --compact
    uv run bench/run.py --outline
    uv run bench/run.py --async
    exit 0
fi
blood build viewer.main --release -o pulse
if [ "${1:-}" = "--pages" ]; then
    exec uv run bench/pages.py
fi
if [ "${1:-}" = "--outline" ] || [ "${1:-}" = "--compact" ] || [ "${1:-}" = "--releases" ] || [ "${1:-}" = "--async" ]; then
    PYTHONDONTWRITEBYTECODE=1 exec uv run bench/run.py "$@"
fi
blood build official.main --release -o bench/official/official
if [ "${1:-}" = "--kit" ] || [ "${1:-}" = "--blood" ]; then
    PYTHONDONTWRITEBYTECODE=1 exec uv run bench/run.py "$1"
fi
(cd bench/rat && cargo build --locked --release)
(cd bench/tea && go build -mod=readonly -o tea .)
PYTHONDONTWRITEBYTECODE=1 exec uv run bench/run.py "$@"
