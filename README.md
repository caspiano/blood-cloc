<div align="center">

# `bcloc`

**Fast, standalone source line counter written in [Blood](https://github.com/anomalyco/blood).**

[![Release](https://img.shields.io/github/v/release/caspiano/blood-cloc)](https://github.com/caspiano/blood-cloc/releases/latest)
[![CI](https://img.shields.io/github/actions/workflow/status/caspiano/blood-cloc/release.yml?branch=main&label=CI)](https://github.com/caspiano/blood-cloc/actions/workflows/release.yml)
[![Verified on Blood](https://awesome-blood.pages.dev/badges/caspiano/blood-cloc.svg)](https://awesome-blood.pages.dev/projects/caspiano/blood-cloc)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

[Install](#install) · [Usage](#usage) · [Examples](#examples) · [Benchmarks](#benchmarks) · [Compatibility](#compatibility) · [Releases](https://github.com/caspiano/blood-cloc/releases/latest)

</div>

`bcloc` counts code, comments and blank lines by language as a single native executable. It supports [cloc 2.10](https://github.com/AlDanial/cloc) output via `--format cloc`, diffs across directories, Git revisions and archives, and syntax-aware scanning.

```sh
bcloc src scripts
```

```text
Language      Files  Code  Comments  Blank  Lines
Blood            42  7289        92    342   7723
Python            4   329        46     52    427
Bourne Shell      5   192         6     14    212

Total            51  7810       144    408   8362
```

## Install

**Shell installer**

```sh
curl -fsSL https://github.com/caspiano/blood-cloc/releases/latest/download/install.sh | sh
```

**Homebrew**

```sh
brew install caspiano/tap/bcloc
```

**Arch Linux**

Download the `.pkg.tar.zst` for your CPU from [Releases](https://github.com/caspiano/blood-cloc/releases/latest) and verify it against `SHA256SUMS`.

```sh
sudo pacman -U ./bcloc-bin-*-$(uname -m).pkg.tar.zst
```

**Prebuilt packages** (`.deb`, `.rpm`, `.pkg.tar.zst`, tarballs and `SHA256SUMS`) are published on **[GitHub Releases](https://github.com/caspiano/blood-cloc/releases/latest)**.

| Platform | Architecture | Packages |
| --- | --- | --- |
| macOS 15+ | Apple Silicon (`arm64`) | Shell installer, Homebrew, Tarball |
| Linux (Ubuntu 24.04+ / glibc 2.39+) | `x86_64` (x86-64-v3), `arm64` | Shell installer, Homebrew, `.deb`, `.rpm`, `.pkg.tar.zst`, Tarball |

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
| Include files ignored by `.gitignore` | `bcloc --no-ignore .` |
| Count `.inc` files as C | `bcloc --force-lang=C,inc src` |
| List Python extensions | `bcloc --show-lang=Python` |
| Read standard input | `bcloc --stdin-name=app.py - < app.py` |
| Print a repeatable cloc table | `bcloc --format cloc --hide-rate src` |

For more options, run `bcloc --help` or `bcloc --help-all`. See [counting rules and examples](CONTRIBUTING.md#counting-rules) for details.

### Output formats

Choose a format with `--format` or use a shortcut.

| Report | Format | Shortcut |
| --- | --- | --- |
| Terminal table | `modern` (default) | |
| cloc table | `cloc` | |
| JSON | `json` | `--json` |
| CSV | `csv` | `--csv` |
| YAML | `yaml` | `--yaml` |
| XML | `xml` | `--xml` |
| Markdown | `md` | `--md` |
| SQLite statements | `sql` | |

Use `--format cloc --json` to keep cloc’s headings and metadata in JSON. Add `--hide-rate` to omit timings.

### Save a report

Use `--out FILE` with any format. This command saves SQLite statements to `counts.sql`.

```sh
bcloc --format sql --out counts.sql src
```

The cloc shorthand is `bcloc --sql=counts.sql src`.

### Syntax-aware counting

Use `--syntax-aware` for language-specific rules such as nested Rust comments.

```sh
bcloc --syntax-aware --json index.html
```

For HTML, the `regions` field shows embedded JavaScript and CSS separately. The file total includes both.

## Examples

### Count lines per file

```sh
bcloc --by-file scripts/*.py
```

```text
File                        Code  Comments  Blank  Lines
scripts/extensions.py        131        12     23    166
scripts/benchmark.py         120         3      9    132
scripts/sonar_benchmark.py    44         1      8     53
scripts/release.py            34        30     12     76

Total                        329        46     52    427
```

### Export counts as JSON

Use `--hide-rate` to omit timings. The JSON below is reformatted for readability.

```sh
bcloc --json --hide-rate scripts
```

```json
{
  "header": {"cloc_url": "bcloc", "cloc_version": "0.2.0", "n_files": 9, "n_lines": 639},
  "Python": {"nFiles": 4, "blank": 52, "comment": 46, "code": 329},
  "Bourne Shell": {"nFiles": 5, "blank": 14, "comment": 6, "code": 192},
  "SUM": {"blank": 66, "comment": 52, "code": 521, "nFiles": 9}
}
```

## Benchmarks

Median time over seven runs relative to [loc 0.5.0](https://github.com/cgag/loc) on the same input. **Lower is better.**

| Counter | 1,200 lines | 120,000 lines | 1,200,000 lines |
| --- | ---: | ---: | ---: |
| **bcloc 0.2.0** | **0.87×** | **0.70×** | **0.62×** |
| [loc 0.5.0](https://github.com/cgag/loc) | 1.00× | 1.00× | 1.00× |
| [tokei 15.0.0](https://github.com/Aaronepower/tokei) | 1.27× | 0.95× | 0.97× |
| [mezura 3.5.0](https://github.com/subamanis/mezura) | 2.42× | 1.58× | 1.41× |
| [scc 4.1.0](https://github.com/boyter/scc) | 2.50× | 1.06× | 1.57× |
| [gcloc 1.2.1](https://github.com/JoaoDanielRufino/gcloc) | 2.88× | 2.98× | 5.86× |
| [gocloc 0.7.1](https://github.com/hhatto/gocloc) | 4.60× | 2.44× | 9.50× |
| [SLOCCount 2.26](https://dwheeler.com/sloccount/) | 25.86× | 65.80× | 49.48× |
| [Ohcount 4.0.0](https://github.com/blackducksoftware/ohcount) | 1.03× | 2.48× | 49.29× |
| [cloc 2.10](https://github.com/AlDanial/cloc) | 20.77× | 14.51× | 183.31× |
| [Unified Code Count 2018.07](https://github.com/cl0ne/Unified-Code-Counter) | 5.29× | 32.70× | 786.89× |
| [sclc (trunk)](https://code.google.com/archive/p/sclc/) | 11.91× | 65.22× | 1656.54× |

Inputs contain 12, 1,200 and 120 files respectively, split evenly across C, Python and JavaScript (SLOCCount skipped JavaScript). See [BENCHMARKS.md](BENCHMARKS.md) for raw timings, reproduction steps, a [31-run comparison with loc](BENCHMARKS.md#bcloc-and-loc), [worker counts](BENCHMARKS.md#worker-count) and a [SonarQube test](BENCHMARKS.md#sonarqube).

## Compatibility

CI verifies `bcloc` on every build:

| Suite | Coverage |
| --- | --- |
| **cloc 2.10 parity** | [331 language cases](https://github.com/AlDanial/cloc/blob/v2.10/Unix/t/00_C.t), [132 option cases and 14 Git cases](tests/upstream.py) |
| **Report formatting** | [337 byte-for-byte checks](tests/reports.py) across text, JSON, CSV, YAML, XML and Markdown with `--format cloc --hide-rate` |
| **Correctness & proofs** | Fixtures from seven other counters, LineJudge annotations and [Blood proofs and property tests](CONTRIBUTING.md#proofs-and-property-tests) |

## External programs

`bcloc` runs these programs only for the inputs and options listed.

| Program | Used for |
| --- | --- |
| `git` | Git scans and comparisons |
| `svn` | `--vcs=svn`, or `--vcs=auto` in a Subversion checkout |
| `xz`, `bzip2`, `gzip` | `.tar.xz`, `.tar.bz2` and `.tar.Z` archives |
| `iconv` | `--encoding` and `--file-encoding` conversions that `bcloc` does not handle itself |
| SLOCCount counters | `--use-sloccount` |
| `sh` | Commands you pass to `--extract-with` or `--vcs` |

---

[MIT License](LICENSE) · [Contributing & releasing](CONTRIBUTING.md)
