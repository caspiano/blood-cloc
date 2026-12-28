#!/usr/bin/env bash
# Install the pinned compiler and expose it to subsequent GitHub Actions steps.
set -euo pipefail
host=$1
case $host in
  macos-arm64) digest=d480f13c805a11a829297fd5dcc9cb0cef71fbcbbacae87725dd3edaabdbe566 ;;
  linux-arm64) digest=68a0dd09f4386ee8a39c4120857e015fc94afa1830ca98341bb7a0fb294b2249 ;;
  linux-x86_64) digest=0c5e90877eda2a174500dbe02f37b35b0c5e771a7e60919b3eb42cb517fd7e84 ;;
  *) exit 1 ;;
esac
cd "$RUNNER_TEMP"
fetch() {
  curl --fail --location --retry 3 --silent --show-error "$1" -o "$2"
  echo "$3  $2" | shasum -a 256 -c -
}
fetch "https://github.com/anomalyco/blood/releases/download/v0.0.25/blood-0.0.25-$host.tar.gz" compiler.tgz "$digest"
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
