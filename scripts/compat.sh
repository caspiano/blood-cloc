#!/usr/bin/env bash
# Keep the upstream GPL test checkout separate from the MIT release artifacts.
set -euo pipefail
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
url=https://codeload.github.com/AlDanial/cloc/tar.gz/refs/tags/v2.10
digest=a8fac35f4cf42728765580ba11afc2568ad205509a22204663f526169548436d
curl -fsSL --retry 3 "$url" -o "$tmp/cloc.tgz"
echo "$digest  $tmp/cloc.tgz" | shasum -a 256 -c -
tar -xzf "$tmp/cloc.tgz" -C "$tmp"
# Work around cloc 2.10 open_file() ignoring write mode when --encoding is set,
# which breaks self-extraction of bundled Algorithm::Diff on clean Perl installs.
perl -i -pe 's/if \(defined \$opt_encoding\)/if (defined \$opt_encoding and \$mode eq "<")/' "$tmp/cloc-2.10/cloc"
python3 tests/reports.py ./bcloc "$tmp/cloc-2.10/cloc"
python3 tests/generated.py ./bcloc "$tmp/cloc-2.10/cloc"
python3 tests/features.py ./bcloc "$tmp/cloc-2.10/cloc"
python3 tests/corpora.py "$tmp/cloc-2.10/cloc"
python3 tests/compat.py "$tmp/cloc-2.10" "$@"
git clone --quiet --no-checkout https://github.com/AlDanial/cloc_submodule_test.git "$tmp/git-fixture"
python3 tests/upstream.py "$tmp/cloc-2.10" "$tmp/git-fixture"
