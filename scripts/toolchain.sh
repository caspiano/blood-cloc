#!/usr/bin/env bash
# Install the pinned compiler and expose it to subsequent GitHub Actions steps.
set -euo pipefail
host=$1
case $host in
  macos-arm64) digest=302e8fa1c7cdf15822870f8c4577eb7fd1f4796f06beedba6f545f2ac55007ed ;;
  linux-arm64) digest=db755c912a1de54152ba1cb7bebcc0cf7266356416df4f29e650df3bae96a387 ;;
  linux-x86_64) digest=634709a5df3dcea0b6922ad6d48c426cfe92987f1457c4a13e678ab4915cf1ab ;;
  *) exit 1 ;;
esac
cd "$RUNNER_TEMP"
fetch() {
  curl --fail --location --retry 3 --silent --show-error "$1" -o "$2"
  echo "$3  $2" | shasum -a 256 -c -
}
fetch "https://github.com/anomalyco/blood/releases/download/v0.0.30/blood-0.0.30-$host.tar.gz" compiler.tgz "$digest"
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
