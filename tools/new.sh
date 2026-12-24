#!/bin/sh
set -eu
if [ "$#" -ne 1 ] || [ -z "$1" ]; then
    echo 'Usage: tools/new.sh NEW_DIRECTORY' >&2
    exit 2
fi
root=$(cd "$(dirname "$0")/.." && pwd)
case "$1" in
    /*) dest=$1 ;;
    *) dest=$PWD/$1 ;;
esac
mkdir "$dest"
mkdir "$dest/lib" "$dest/app"
(
    cd "$root/lib"
    cp LICENSE-Blood "$root/LICENSE" "$dest/lib/"
    find . -type f -name '*.blood' | while IFS= read -r file; do
        mkdir -p "$dest/lib/${file%/*}"
        cp "$file" "$dest/lib/$file"
    done
)
cp "$root"/examples/launch/*.blood "$dest/app/"
cp "$root/.gitignore" "$dest/"
printf '%s\n' 'Workspace { members: ["lib", "app"] }' > "$dest/workspace.blood"
(cd "$dest" && blood pkg lock)
echo 'In the new directory, run blood check, blood test and blood run launch.main'
