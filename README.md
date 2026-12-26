<div align="center">

# `bcloc`

**Fast, standalone source line counter written in [Blood](https://github.com/anomalyco/blood).**

[![Release](https://img.shields.io/github/v/release/caspiano/blood-cloc)](https://github.com/caspiano/blood-cloc/releases/latest)
[![CI](https://img.shields.io/github/actions/workflow/status/caspiano/blood-cloc/release.yml?branch=main&label=CI)](https://github.com/caspiano/blood-cloc/actions/workflows/release.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

[Install](#install) · [Usage](#usage) · [Benchmarks](#benchmarks) · [Compatibility](#compatibility) · [Releases](https://github.com/caspiano/blood-cloc/releases/latest)

</div>

`bcloc` counts code, comments and blank lines by language as a single native executable, with no Blood or Perl runtime required. It supports [cloc 2.10](https://github.com/AlDanial/cloc) output via `--format cloc`, diffs across directories, Git revisions and archives, and syntax-aware scanning.

```text
$ bcloc src scripts
Language      Files  Code  Comments  Blank  Lines
Blood            40  6989        88    326   7403
Python            4   327        46     52    425
Bourne Shell      5   192         6     14    212

Total            49  7508       140    392   8040
```

## Install

**Shell installer** (macOS and Linux):

```sh
curl -fsSL https://github.com/caspiano/blood-cloc/releases/latest/download/install.sh | sh
```

**Homebrew** (macOS and Linux):

```sh
brew install caspiano/tap/bcloc
```

**Prebuilt packages** (`.deb`, `.rpm`, tarballs and `SHA256SUMS`) are published on **[GitHub Releases](https://github.com/caspiano/blood-cloc/releases/latest)**.

| Platform | Architecture | Packages |
| --- | --- | --- |
| macOS 15+ | Apple Silicon (`arm64`) | Shell installer, Homebrew, Tarball |
| Linux (Ubuntu 24.04+ / glibc 2.39+) | `x86_64` (x86-64-v3), `arm64` | Shell installer, Homebrew, `.deb`, `.rpm`, Tarball |

To build from source, see [CONTRIBUTING.md](CONTRIBUTING.md#build-and-test).

## Usage

Run `bcloc` to scan the current directory, or pass files and directories to limit the scan.

| Task | Command |
| --- | --- |
| Count tracked files in the working tree | `bcloc --vcs=git` |
| Compare two local revisions | `bcloc --git --diff HEAD~1 HEAD` |
| Compare two archives | `bcloc --diff old.tar.gz new.zip` |
| Save counts by file | `bcloc --by-file --json --hide-rate --out=counts.json src` |
| Skip generated directories | `bcloc --exclude-dir=vendor,build,target .` |
| Include `.gitignore`d files | `bcloc --no-ignore .` |
| Count `.inc` files as C | `bcloc --force-lang=C,inc src` |
| List Python extensions | `bcloc --show-lang=Python` |
| Read standard input | `bcloc --stdin-name=app.py - < app.py` |
| Print a repeatable cloc table | `bcloc --format cloc --hide-rate src` |

Count individual files with `--by-file`:

```text
$ bcloc --by-file scripts
File                        Code  Comments  Blank  Lines
scripts/extensions.py        131        12     23    166
scripts/benchmark.py         120         3      9    132
scripts/package.sh            69         0      3     72
scripts/install.sh            58         0      9     67
scripts/sonar_benchmark.py    44         1      8     53
scripts/release.py            32        30     12     74
scripts/toolchain.sh          26         2      1     29
scripts/linejudge.sh          22         1      1     24
scripts/compat.sh             17         3      0     20

Total                        519        52     66    637
```

Emit machine-readable output with `--json` (or `--csv`, `--yaml`, `--xml`, `--md`, `--format sql`):

```text
$ bcloc --json --hide-rate scripts
{"header" : {
  "cloc_url"           : "bcloc",
  "cloc_version"       : "0.1.0",
  "n_files"            : 9,
  "n_lines"            : 637},
"Python" :{
  "nFiles": 4,
  "blank": 52,
  "comment": 46,
  "code": 327},
"Bourne Shell" :{
  "nFiles": 5,
  "blank": 14,
  "comment": 6,
  "code": 192},
"SUM": {
  "blank": 66,
  "comment": 52,
  "code": 519,
  "nFiles": 9} }
```

- **Output formats**: Pass `--format` (`modern`, `cloc`, `json`, `csv`, `yaml`, `xml`, `md`, `sql`) or shortcuts like `--json` and `--csv`. Combine `--format cloc` with a shortcut (such as `--format cloc --json`) to keep cloc's headings and metadata. Add `--hide-rate` to omit timings.
- **Writing files**: Pass `--out FILE` to save any report (for example `bcloc --format sql --out counts.sql src` for SQLite). The cloc spelling `--sql=counts.sql` also works.
- **Syntax-aware mode**: `--syntax-aware` handles language rules such as nested Rust comments. For HTML, `--syntax-aware --json` also lists embedded JavaScript and CSS in `regions` (included in the file total).
- **More options**: Run `bcloc --help` or `bcloc --help-all`, or read [counting rules and examples](CONTRIBUTING.md#counting-rules).

## Benchmarks

Median time relative to [loc](https://github.com/cgag/loc) on the same input. **Lower is better.**

| Counter | 1,200 lines | 120,000 lines | 1,200,000 lines |
| --- | ---: | ---: | ---: |
| **bcloc 0.1.0** | **0.87×** | **0.36×** | **0.70×** |
| [loc 0.4.1](https://github.com/cgag/loc) | 1.00× | 1.00× | 1.00× |
| [tokei 15.0.0](https://github.com/Aaronepower/tokei) | 1.46× | 1.22× | 1.01× |
| [mezura 3.5.0](https://github.com/subamanis/mezura) | 2.45× | 1.70× | 1.49× |
| [scc 4.1.0](https://github.com/boyter/scc) | 2.66× | 1.33× | 2.86× |
| [gcloc 1.2.1](https://github.com/JoaoDanielRufino/gcloc) | 2.85× | 1.48× | 6.08× |
| [gocloc 0.7.1](https://github.com/hhatto/gocloc) | 5.39× | 1.66× | 8.62× |
| [SLOCCount 2.26](https://dwheeler.com/sloccount/) | 28.31× | 44.37× | 40.33× |
| [Ohcount 4.0.0](https://github.com/blackducksoftware/ohcount) | 1.83× | 1.87× | 36.80× |
| [cloc 2.10](https://github.com/AlDanial/cloc) | 23.44× | 9.88× | 136.73× |
| [Unified Code Count 2018.07](https://github.com/cl0ne/Unified-Code-Counter) | 6.53× | 23.76× | 604.90× |
| [sclc (trunk)](https://code.google.com/archive/p/sclc/) | 14.95× | 44.31× | 1265.62× |

Inputs contain 12, 1,200 and 120 files respectively, split evenly across C, Python and JavaScript (SLOCCount skipped JavaScript). See [BENCHMARKS.md](BENCHMARKS.md) for raw timings, reproduction steps, a 31-run comparison with [loc](https://github.com/cgag/loc), [worker counts](BENCHMARKS.md#worker-count) and a [SonarQube test](BENCHMARKS.md#sonarqube).

## Compatibility

CI verifies `bcloc` on every build:

| Suite | Coverage |
| --- | --- |
| **cloc 2.10 parity** | [331 language cases](https://github.com/AlDanial/cloc/blob/v2.10/Unix/t/00_C.t), [132 option cases and 14 Git cases](tests/upstream.py) |
| **Report formatting** | [337 byte-for-byte checks](tests/reports.py) across text, JSON, CSV, YAML, XML and Markdown with `--format cloc --hide-rate` |
| **Correctness & proofs** | Fixtures from seven other counters, LineJudge annotations and [Blood proofs and property tests](CONTRIBUTING.md#proofs-and-property-tests) |

---

[MIT License](LICENSE) · [Contributing & releasing](CONTRIBUTING.md)
