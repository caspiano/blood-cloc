#!/usr/bin/env bash
set -euo pipefail

# Build the judge and its embedded cases from the same pinned revision.
revision=a6c7e59fa6be63a67aa1fcf93f04bdff055e2bac
digest=6f6603e04bf54e2af41edef0da162109e4b8e5743bf75d49e9abb9cc46caaf2d
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
curl -fsSL --retry 3 "https://codeload.github.com/loc-conformance/linejudge/tar.gz/$revision" -o "$tmp/source.tgz"
echo "$digest  $tmp/source.tgz" | shasum -a 256 -c -
tar -xzf "$tmp/source.tgz" -C "$tmp"
src="$tmp/linejudge-$revision"
cargo build --locked --release --manifest-path "$src/Cargo.toml" --bin linejudge
judge="$src/target/release/linejudge"
case ${1:-check} in
    record) "$judge" record --counter bcloc --bin "$PWD/bcloc" ;;
    check)
        if ! grep -Fxq "version = \"$(./bcloc --version)\"" .linejudge/recorded/bcloc.toml; then
            echo "Review and update the LineJudge record for this version." >&2
            exit 1
        fi
        "$judge" check --counter bcloc --bin "$PWD/bcloc" ;;
    *) echo "usage: bash scripts/linejudge.sh [check|record]" >&2; exit 2 ;;
esac
