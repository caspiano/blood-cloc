#!/bin/sh
set -eu

REPO="${BCLOC_REPO:-caspiano/blood-cloc}"
INSTALL_DIR="${BCLOC_INSTALL_DIR:-$HOME/.local/bin}"

os=$(uname -s)
arch=$(uname -m)
case "$os:$arch" in
  Darwin:arm64) host="macos-arm64" ;;
  Linux:x86_64) host="linux-x86_64" ;;
  Linux:aarch64|Linux:arm64) host="linux-arm64" ;;
  *)
    echo "Unsupported platform: $os $arch" >&2
    echo "Supported: macOS arm64, Linux x86_64, Linux arm64" >&2
    exit 1
    ;;
esac

if [ -n "${BCLOC_VERSION:-}" ]; then
  version="${BCLOC_VERSION#v}"
else
  url=$(curl -fsSLI -o /dev/null -w '%{url_effective}' "https://github.com/$REPO/releases/latest")
  tag="${url##*/}"
  version="${tag#v}"
  if [ -z "$version" ] || [ "$version" = "latest" ]; then
    echo "Could not determine latest bcloc release from $REPO" >&2
    exit 1
  fi
fi

archive="bcloc-${version}-${host}.tar.gz"
base="https://github.com/$REPO/releases/download/v${version}"

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

echo "Downloading bcloc ${version} (${host})..."
curl -fsSL "$base/$archive" -o "$tmp/$archive"
curl -fsSL "$base/SHA256SUMS" -o "$tmp/SHA256SUMS"

(
  cd "$tmp"
  line=$(grep "  ${archive}\$" SHA256SUMS)
  if [ -z "$line" ]; then
    echo "Checksum entry for $archive not found in SHA256SUMS" >&2
    exit 1
  fi
  if command -v sha256sum >/dev/null 2>&1; then
    printf '%s\n' "$line" | sha256sum -c - >/dev/null
  elif command -v shasum >/dev/null 2>&1; then
    printf '%s\n' "$line" | shasum -a 256 -c - >/dev/null
  else
    echo "Neither sha256sum nor shasum found; cannot verify download" >&2
    exit 1
  fi
)

tar -xzf "$tmp/$archive" -C "$tmp" bcloc
mkdir -p "$INSTALL_DIR"
install -m 755 "$tmp/bcloc" "$INSTALL_DIR/bcloc"

echo "Installed $("$INSTALL_DIR/bcloc" --version) to $INSTALL_DIR/bcloc"
case ":${PATH}:" in
  *":$INSTALL_DIR:"*) ;;
  *) echo "Add $INSTALL_DIR to your PATH: export PATH=\"$INSTALL_DIR:\$PATH\"" ;;
esac
