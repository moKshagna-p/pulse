#!/bin/sh
# Build both renderers from the same MIT-licensed fzf sources.
set -eu
cd "$(dirname "$0")/../.."
if ! command -v blood >/dev/null 2>&1; then
    export PATH="$PATH:$PWD/../.codex/blood/bin"
fi
src=$(mktemp -d)
trap 'rm -rf "$src"' EXIT
version=0.71.0
curl -fsSL --retry 2 "https://codeload.github.com/junegunn/fzf/tar.gz/refs/tags/v$version" -o "$src/fzf.tar.gz"
(cd "$src" && echo '2420f4df1e7c3207a5a74b30c32ff3f3fa88ab6e2eb9e0da92cb27905271a525  fzf.tar.gz' | shasum -a 256 -c -)
tar -xzf "$src/fzf.tar.gz" -C "$src" --strip-components=1
out="$PWD/examples/fzf/bin"
mkdir -p "$out"
export CGO_ENABLED=1 GOWORK=off
flags="-X main.version=$version -X main.revision=release"
(cd "$src" && go build -mod=readonly -ldflags "$flags" -o "$out/upstream" .)
patch -s -d "$src" -p1 < examples/fzf/light.patch
cp examples/fzf/pulse.go "$src/src/tui/"
blood build fzfrender --release --emit staticlib --emit-header "$src/src/tui/pulse.h" -o "$src/src/tui/libpulse.a"
(cd "$src" && go build -mod=readonly -ldflags "$flags" -o "$out/fzf" .)
