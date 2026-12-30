#!/usr/bin/env bash
# Install the pinned compiler and expose it to subsequent GitHub Actions steps.
set -euo pipefail
host=$1
case $host in
  macos-arm64) digest=d057a989731a975d68da322a5cee546b72dff5a0553ae9a7df0bf3cdbe2bf028 ;;
  linux-arm64) digest=5dfb7513c951b806aa32caf6c2bfedefd07e509571634624f5f27062ad219870 ;;
  linux-x86_64) digest=48d8559540831112ae35d5699db990eec5176566eee8e3ac29505fd34e62c1e6 ;;
  *) exit 1 ;;
esac
cd "$RUNNER_TEMP"
fetch() {
  curl --fail --location --retry 3 --silent --show-error "$1" -o "$2"
  echo "$3  $2" | shasum -a 256 -c -
}
fetch "https://github.com/anomalyco/blood/releases/download/v0.0.26/blood-0.0.26-$host.tar.gz" compiler.tgz "$digest"
mkdir compiler
tar -xzf compiler.tgz -C compiler
echo "$PWD/compiler" >> "$GITHUB_PATH"

if [[ $host == macos-arm64 ]]; then
  # Provide libLLVM 23 for native macOS builds.
  rust=rustc-nightly-aarch64-apple-darwin
  fetch "https://static.rust-lang.org/dist/2026-11-19/$rust.tar.xz" llvm.tar.xz \
    5f1c552c080a991839223b9466021de44ab63c53990374ed6170e513ce917346
  tar -xf llvm.tar.xz "$rust/rustc/lib/libLLVM.dylib"
  echo "BLOOD_LIBLLVM=$PWD/$rust/rustc/lib/libLLVM.dylib" >> "$GITHUB_ENV"
  echo "BLOOD_TEST_CC=libllvm" >> "$GITHUB_ENV"
fi
