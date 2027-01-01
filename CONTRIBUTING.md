# Developing bcloc

## Build and test

Use Blood 0.0.30 with its matching standard library and Clang. ARM64 builds need Apple Clang 17 or LLVM Clang 18, or newer. The [CI setup](scripts/toolchain.sh) pins the compiler downloads for all three platforms. The [package lock](package.lock) pins Blood’s regular expression library.

Run these commands from the project root.

```sh
blood pkg fetch
blood load .
blood check
blood lint --dead --entry bcloc.main
python3 tests/proofs.py
blood test --engine vm --skip-tag property --skip-tag native
blood test --engine vm --tag property --seeds 256
blood test --release --skip-tag property
blood build --release -o bcloc
python3 tests/cli.py ./bcloc
python3 tests/correctness.py ./bcloc
python3 tests/features.py ./bcloc
python3 tests/interactions.py ./bcloc
```

Git and Python 3.10 or later are required for the command-line tests. The standalone executable only needs Git for Git operations.

## Profile a change

Run `blood guide perf` for the profiler reference. After building the release executable, create the 1,200-file [benchmark](BENCHMARKS.md) once and keep a copy of the baseline.

```sh
work=$(mktemp -d)
mkdir "$work/files"
PYTHONPATH=scripts python3 -c 'import benchmark, pathlib, sys; benchmark.populate(pathlib.Path(sys.argv[1]), 1200, 25)' "$work/files"
cp ./bcloc "$work/before"
```

Make one change, rebuild and compare both executables on the same files.

```sh
blood build --release -o bcloc
blood profile --bin ./bcloc --against "$work/before" --runs 20 --warmup 3 -- --quiet --hide-rate "$work/files"
```

Blood alternates the executables and checks stdout. Treat an inconclusive result as noise. For sampling, use `blood profile --bin ./bcloc --lines -- --quiet --hide-rate PATH` on a tree that takes long enough to collect samples. Check all three input sizes before changing defaults.

## Counting rules

Code and a comment on the same line count as code. Whitespace-only lines count as blank, including those inside block comments. Standalone Python docstrings count as comments unless you use `--docstring-as-code`.

The [language detector](src/language.blood) uses file names, extensions, file contents and your overrides. To refresh the suffix tables, put cloc 2.10 on `PATH` and run `python3 scripts/extensions.py`.

- The scanner skips empty files, nonregular files, unknown languages and binary data. It replaces invalid UTF-8 after the binary check. Use `--unicode` for UTF-16 files with a byte-order mark.
- A directory scan skips files over 100 MiB by default. `--max-file-size` changes the limit. An explicit file argument bypasses this limit.
- The scanner follows links to files. Use `--follow-links` to follow directory links. It skips cycles and broken links.
- By default, the scanner respects `.gitignore` files (including ancestor `.gitignore` files up to `.git`) and skips `.git`, `.hg`, `.svn`, `.bzr`, `.cvs`, `.snapshot`, `.metadata_cache` and `.venv`. Use `--no-ignore` to disable `.gitignore` filtering (disabled automatically under `--format cloc`), and `--exclude-dir` to add directory names.
- Duplicate files count once. The scanner hashes the original bytes and compares the source text on a hash match. The last matching path in lexical order wins. Use `--skip-uniqueness` to count each copy.

`--format cloc` uses cloc 2.10 report headings and version fields. `bcloc --version` always reports the installed bcloc version. The default table sorts equal code counts by name. Use `--sum-one` to show a total for a single row.

For a JSON summary, read `SUM.code`. With no recognised files, bcloc prints `{}` for JSON and no text table. Exit status 0 means success, 1 means an I/O error and 2 means invalid arguments.

### Compare inputs

`--diff` reports unchanged, modified, added and removed lines. Add `--by-file` to see the paths. A directory comparison pairs files by relative path and can also match a unique basename. Use `--diff-list-file` for explicit pairs, one `old/path | new/path` per line.

`--vcs=git` reads the current contents of tracked files. `--git HEAD` reads the committed versions without changing the checkout. `--git --diff` reads changed paths from Git. Add `--git-diff-all` to include unchanged files.

bcloc reads ZIP, Python wheels, TAR and gzip-compressed TAR archives in memory. It skips symlinks and unsafe paths. Nested archives share a 256 MiB expansion limit. Names such as `lib.zip!/main.c` distinguish members of different archives. Repeated paths get a suffix such as `#2`.

### Define a language

For semicolon comments and `(* ... *)` blocks, save this definition in `languages.txt`.

```text
Widget
    filter remove_matches ^\s*;
    filter remove_between_general (* *)
    extension wid
    3rd_gen_scale 1.00
```

Use `bcloc --read-lang-def=languages.txt src` to add the language. Use `--force-lang-def=languages.txt` to use only the definitions in the file. The same choice applies to `--show-lang`, `--show-ext`, `--explain` and `--write-lang-def`. For example, `bcloc --read-lang-def=languages.txt --explain=Widget` shows the filters and extensions for Widget.

## Correctness tests

The [scanner examples](tests/correctness.py) mark each physical line as code, a comment or a blank. The test recounts each file up to each successive line. This prevents two errors from cancelling each other out.

[Blood tests](src/count_tests.blood) compare the fast scanner with the stateful scanner at all 16 byte offsets. [scc’s differential tests](https://github.com/boyter/scc/blob/339835b9e693b873a6fea9eafddda9e45bb715ba/processor/counters_fuzz_test.go) use a similar approach.

[Input tests](tests/interactions.py) compare counts across files, standard input, Git and archives. They reject duplicate JSON keys. They also compare each side of a diff with its direct count, including embedded languages.

### Proofs and property tests

[The proof check](tests/proofs.py) runs `blood --json profile --prove` on 20 production functions. Blood proves 153 operations in these functions, including every checked index and slice. Eight additions to running totals retain runtime overflow checks. CI fails if a required proof disappears or an unproved access appears.

[Six properties](src/properties_tests.blood) use Blood’s `std.Tape` generator.

- The fast and stateful scanners agree on blank, comment and code counts.
- The per-line classifications used in a diff reproduce the direct counts after language filters.
- A diff accounts for both inputs. Reversing the inputs preserves the number of unchanged lines.
- Pairing additions and removals preserves both counts across the full unsigned 64-bit range.
- UTF-16 output matches the standard library in both byte orders and decodes to the original text.
- Summing modern and cloc tables preserves file and line counts.

CI runs seeds 0 to 255 for each property in the VM. The deterministic tests run in the VM and in a native release build. The simulated clock test runs only in the native build.

For an independent alignment check, the tests enumerate 961 pairs of sequences. Each sequence has up to four lines over two symbols. The tests compare the number of unchanged lines with the longest common subsequence found by exhaustive search.

For a broader search, run `blood test --engine vm --tag property --fuzz 5000`. On failure, Blood shrinks the input and prints a replay command. Save the example as a regression test. Run the replay command and the full suite after the fix.

### LineJudge

Run `bash scripts/linejudge.sh` with Rust 1.88 or later. It builds a pinned [LineJudge](https://github.com/loc-conformance/linejudge/tree/a6c7e59fa6be63a67aa1fcf93f04bdff055e2bac/cases) and checks the annotations against [our counting rules](.linejudge/dialects/bcloc).

`--syntax-aware` passes all 114 active cases. Upstream disables three more. The cloc modes can differ from the annotations. For example, case 1237 treats GNU assembly preprocessor directives as code. Both cloc 2.10 and bcloc count these lines as comments.

CI checks for changes in each mode. After you verify a change against cloc or change the version, run `bash scripts/linejudge.sh record`. Review the [record](.linejudge/recorded/bcloc.toml). The adapter and dialects use LineJudge’s cloc declarations under its [MIT license](.linejudge/LICENSE-MIT).

### Compare with cloc 2.10

Run `bash scripts/compat.sh --live`. The script checks the archive checksum and downloads a separate Git fixture. CI compares the following results with cloc 2.10.

| Test | Check |
| --- | --- |
| [331 language cases](tests/compat.py) | Full JSON reports with timing disabled |
| [132 option and 14 Git cases](tests/upstream.py) | Full JSON reports, or exact bytes for YAML and custom CSV delimiters |
| [337 report cases](tests/reports.py) | Exact bytes with `--format cloc --hide-rate` |
| [11,821 generated files](tests/generated.py) | Language and counts across extensions, delimiters, continuations and line endings. Both exports also run against 11,341 of these files. |

The Git tests use a temporary checkout of [cloc’s test repository](https://github.com/AlDanial/cloc_submodule_test/tree/f647093e8be34e337366457005cfb8056b847ebb). For output files, the tests compare the file name and ignore the temporary directory. Without `--live`, the language tests use stored counts when the reference identifies a single case. They run cloc when several inputs share the same reference.

The suite compares 4,928 counted files from cloc, seven other counters and LineJudge. The table shows the test fixtures within those source trees. Both tools run with `--by-file --json --hide-rate --quiet --skip-uniqueness --timeout=0`. A match requires the same language and the same blank, comment and code counts.

| Source | Match | Both skip |
| --- | ---: | ---: |
| [loc](https://github.com/cgag/loc/tree/3f8b6e1d2001d8c520752235623275de9ce01aac/tests/data) | 41 | 3 |
| [tokei](https://github.com/XAMPPRocky/tokei/tree/c14f744716272fadeb27a74443cdffa0af35f82f/tests/data) | 131 | 75 |
| [mezura](https://github.com/subamanis/mezura/tree/502930fb0d38b465a6eaf0e238bff59706c39b7a/mezura-core/tests/fixtures/lang) | 89 | 0 |
| [scc](https://github.com/boyter/scc/tree/339835b9e693b873a6fea9eafddda9e45bb715ba/examples/language) | 101 | 77 |
| [gcloc](https://github.com/JoaoDanielRufino/gcloc/tree/09ccbeea2f52f6afd65e73fe7c4e29c5faef0b75/test/fixtures/code_samples) | 19 | 0 |
| [gocloc](https://github.com/hhatto/gocloc/tree/338db72fa02203dd93559d4418bc60ddef7c12b7/examples) | 2 | 0 |
| [Ohcount](https://github.com/blackducksoftware/ohcount/tree/24b1e53db41d65de8d2e3f4f5d4657c4b6b862ee/test/src_dir) | 127 | 36 |
| [LineJudge](https://github.com/loc-conformance/linejudge/tree/a6c7e59fa6be63a67aa1fcf93f04bdff055e2bac/cases) | 117 | 0 |
| **Total** | **627** | **191** |

[The runner](tests/corpora.py) checks the archive digests and reads regular files into a temporary directory. It compares all 117 LineJudge inputs with the default options, `--strip-str-comments` and `--docstring-as-code`. Release packages exclude the samples and the cloc executable.

## Release

The [GitHub Actions workflow](.github/workflows/release.yml) builds macOS ARM64, Linux ARM64 and Linux x86-64 packages. Pull requests, pushes to `main` and manual runs produce a `release` artifact. A matching version tag also publishes a GitHub Release.

1. Enable Actions in the GitHub repository. Check access to the `macos-15`, `ubuntu-24.04` and `ubuntu-24.04-arm` runners.
2. For automatic Homebrew updates, create a tap repository with a default branch. Set `HOMEBREW_TAP` to `OWNER/homebrew-tap` in the Actions variables. Add a write-enabled deploy key to that tap and store its private key in the `HOMEBREW_TAP_DEPLOY_KEY` Actions secret. Leave the variable unset to skip this step.
3. Set the same version in [src/bcloc.blood](src/bcloc.blood) and [package.blood](package.blood). Review the license and run the tests.
4. Inspect the `release` artifact. It contains three tarballs, two DEBs, two RPMs, two Arch packages, `install.sh`, `bcloc.rb` and `SHA256SUMS`.
5. Tag the tested commit with its version, for example `git tag v0.1.0`. Push the tag with `git push origin v0.1.0`.

The assemble job runs [makepkg](packaging/arch/build.sh) in an offline Arch container. It uses the two Linux tarballs from the build matrix and updates the version and checksums in a temporary copy of the [PKGBUILD](packaging/arch/PKGBUILD). To refresh the standalone recipe after publishing, update `pkgver` and both checksums from the release, then run `makepkg --printsrcinfo > .SRCINFO` in `packaging/arch`.

After publication, the optional tap job writes `Formula/bcloc.rb`. It requires a tap that accepts direct pushes. A public release permits unauthenticated Homebrew downloads. For a tap named `OWNER/homebrew-tap`, use `brew install OWNER/tap/bcloc`.

The packages include the [MIT license](LICENSE) and [Blood notices](licenses/blood/THIRD-PARTY-NOTICES.md). They are unsigned.
