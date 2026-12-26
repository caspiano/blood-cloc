#!/usr/bin/env bash
# Install the pinned compiler and expose it to subsequent GitHub Actions steps.
set -euo pipefail
host=$1
case $host in
  macos-arm64) digest=f211878a859e2c230a952092a10b07979783afc18d68ab321f4ea927c3e34355 ;;
  linux-arm64) digest=d91624e00ac7560d213b17b6e0e44bd147710971a15a4fbd6985bf6efb506d7e ;;
  linux-x86_64) digest=22bc7b4896607dfc0d69dab91db54416b94367b81646e77d12054f682866ec9a ;;
  *) exit 1 ;;
esac
cd "$RUNNER_TEMP"
fetch() {
  curl --fail --location --retry 3 --silent --show-error "$1" -o "$2"
  echo "$3  $2" | shasum -a 256 -c -
}
fetch "https://github.com/anomalyco/blood/releases/download/v0.0.23/blood-0.0.23-$host.tar.gz" compiler.tgz "$digest"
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
