# Benchmarks

The [README](README.md#benchmarks) gives median times relative to [loc](https://github.com/cgag/loc). These tables show the measurements behind that comparison. **Bold** marks the shortest time for each input.

## Standalone counters

The [runner](scripts/benchmark.py) tested bcloc, cloc and the command-line tools on [cloc’s list of counters](https://github.com/AlDanial/cloc#other-counters). Each tool ran seven times after one warmup.

| Counter | 1,200 lines | 120,000 lines | 1,200,000 lines |
| --- | ---: | ---: | ---: |
| bcloc 0.1.0 | **2.52 ms** | **14.48 ms** | **9.94 ms** |
| [loc 0.4.1](https://github.com/cgag/loc) | 2.89 ms | 40.28 ms | 14.14 ms |
| [tokei 15.0.0](https://github.com/Aaronepower/tokei) | 4.23 ms | 49.22 ms | 14.21 ms |
| [mezura 3.5.0](https://github.com/subamanis/mezura) | 7.09 ms | 68.42 ms | 21.09 ms |
| [scc 4.1.0](https://github.com/boyter/scc) | 7.70 ms | 53.73 ms | 40.41 ms |
| [gcloc 1.2.1](https://github.com/JoaoDanielRufino/gcloc) | 8.22 ms | 59.43 ms | 85.95 ms |
| [gocloc 0.7.1](https://github.com/hhatto/gocloc) | 15.58 ms | 67.04 ms | 121.85 ms |
| [SLOCCount 2.26](https://dwheeler.com/sloccount/) | 81.79 ms | 1,787.20 ms | 570.24 ms |
| [Ohcount 4.0.0](https://github.com/blackducksoftware/ohcount) | 5.30 ms | 75.16 ms | 520.23 ms |
| [cloc 2.10](https://github.com/AlDanial/cloc) | 67.74 ms | 397.90 ms | 1,933.16 ms |
| [Unified Code Count 2018.07](https://github.com/cl0ne/Unified-Code-Counter) | 18.86 ms | 957.18 ms | 8,552.26 ms |
| [sclc (trunk)](https://code.google.com/archive/p/sclc/) | 43.19 ms | 1,784.69 ms | 17,893.68 ms |

All counters reported 600, 60,000 and 600,000 lines of code, except SLOCCount. It skipped JavaScript and reported 400, 40,000 and 400,000.

Data generated using David A. Wheeler's 'SLOCCount'.

## bcloc and loc

This comparison used 31 timed runs per tool after five warmups. Both counters reported the same code counts.

| Counter | 1,200 lines | 120,000 lines | 1,200,000 lines |
| --- | ---: | ---: | ---: |
| bcloc 0.1.0 | **2.31 ms** | **16.91 ms** | **4.70 ms** |
| [loc 0.4.1](https://github.com/cgag/loc) | 2.58 ms | 42.74 ms | 7.21 ms |

The middle input has ten times as many files as the largest input. Both tools spend more time processing those files despite reading fewer lines.

### Worker count

A separate 31-run comparison varied only bcloc’s worker limit after five warmups. Times are relative to [loc](https://github.com/cgag/loc) in that run.

| Workers | 12 files | 1,200 files | 120 files |
| --- | ---: | ---: | ---: |
| 1 | **0.75×** | 0.45× | 1.80× |
| 2 | **0.75×** | 0.29× | 1.12× |
| 3 | 0.77× | 0.24× | 0.88× |
| 4 | 0.77× | **0.23×** | 0.75× |
| 5 | 0.78× | 0.26× | 0.67× |
| 6 (default) | 0.80× | 0.32× | **0.64×** |
| 8 | 0.82× | 0.56× | **0.64×** |

For trees with many small files, try `bcloc --processes=4`. On the middle input this reduced the median from 14.18 to 10.17 ms. On the largest input it increased the median from 4.60 to 5.43 ms.

## Method

The machine was a 12-core Apple M3 Pro with 36 GiB of memory and macOS 14.6.1. The bcloc release build used Blood 0.0.23. Duplicate detection stayed on.

Each tree has equal numbers of unique C, Python and JavaScript files. Each four-line block contains one comment, one blank line and two code lines.

| Input | Files | Lines per file | Code | Comments | Blank |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1,200 | 12 | 100 | 600 | 300 | 300 |
| 120,000 | 1,200 | 100 | 60,000 | 30,000 | 30,000 |
| 1,200,000 | 120 | 10,000 | 600,000 | 300,000 | 300,000 |

The runner reverses the order of tools after each round. Timing includes process startup, directory traversal, counting and output capture. File generation and result checks happen outside the timed interval.

The runner checks that each tool reports the same code count on each run. It checks bcloc and cloc against the expected counts for each language. The inputs contain simple comments. Languages with multiline strings and nested comments can take different paths through the scanner.

## Reproduce the comparison

[Build the release executable](CONTRIBUTING.md#build-and-test) as `./bcloc`. Put the other counters on `PATH`. The runner lists missing tools and runs the ones it finds.

```sh
python3 scripts/benchmark.py --runs 7 --warmups 1
python3 scripts/benchmark.py --tools bcloc loc --runs 31 --warmups 5
python3 scripts/benchmark.py --tools bcloc loc --workers 1 2 3 4 5 8 --runs 31 --warmups 5
```

The UCC build used the [USC source mirror](https://github.com/cl0ne/Unified-Code-Counter) with its Unix compiler flags. The sclc trunk script has SHA-256 prefix `86b2f01a0c70`. The runner disables duplicate detection and complexity analysis in UCC. Some other tools calculate additional metrics.

## SonarQube

[SonarQube Community Build](https://www.sonarsource.com/products/sonarqube/) 26.12.0.136340 ran in Docker on the same Mac. SonarScanner CLI 7.2.0.5079 analysed Python and JavaScript and skipped C. The times include scanner startup, rule execution, local upload and server processing.

| Input | Files analysed | Non-comment lines | Median time |
| ---: | ---: | ---: | ---: |
| 1,200 | 8 | 400 | 10.57 s |
| 120,000 | 800 | 40,000 | 21.19 s |
| 1,200,000 | 80 | 400,000 | 36.92 s |

The [SonarQube runner](scripts/sonar_benchmark.py) uses three timed runs after one warmup. It checks for completion every 250 ms.

1. Start a disposable local server on port 19731.
2. Put `sonar-scanner` on `PATH`.
3. Set `SONAR_TOKEN` to a token that can create and analyse three test projects.
4. Run `python3 scripts/sonar_benchmark.py`.
