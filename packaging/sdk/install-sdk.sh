#!/bin/sh
# Optional SDK-only install; never touches the simulator's user files.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
prefix=/usr/local
if [ "$#" -gt 0 ]; then
    [ "$#" = 2 ] && [ "$1" = --prefix ] || { echo "Usage: $0 [--prefix /usr/local]" >&2; exit 2; }
    prefix=$2
fi
case "$prefix" in /*) ;; *) echo "Use an absolute prefix" >&2; exit 2;; esac
version=$(cat "$here/VERSION")
printf '%s\n' "$version" | grep -Eq '^v[0-9]+\.[0-9]+\.[0-9]+(-rc[0-9]+)?$' || exit 2
destination="${DESTDIR:-}$prefix/lib/marketforge/sdk/$version"
headers="${DESTDIR:-}$prefix/include/marketforge/$version"
if [ -e "$destination" ] || [ -L "$destination" ] || [ -e "$headers" ] || [ -L "$headers" ]; then
    echo "SDK destination already exists; choose a fresh version/prefix, do not overwrite." >&2
    exit 1
fi
case "$(realpath -m "$destination")/" in "$here"/*) echo "Cannot install within the extracted SDK" >&2; exit 2;; esac
mkdir -p "$(dirname "$destination")" "$(dirname "$headers")"
mkdir "$destination"
cp -a "$here/." "$destination/"
ln -s "../../lib/marketforge/sdk/$version/include" "$headers"
printf 'SDK installed: %s\nHeaders: %s\n' "$destination" "$headers"
