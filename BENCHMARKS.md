# Benchmarks

The [README](README.md#benchmarks) gives median times relative to [loc](https://github.com/cgag/loc). These tables show the measurements behind that comparison. **Bold** marks the shortest time for each input.

## Standalone counters

The [runner](scripts/benchmark.py) tested bcloc, cloc and the command-line tools on [cloc’s list of counters](https://github.com/AlDanial/cloc#other-counters). Each tool ran seven times after one warmup.

| Counter | 1,200 lines | 120,000 lines | 1,200,000 lines |
| --- | ---: | ---: | ---: |
| bcloc 0.2.0 | **3.66 ms** | **22.27 ms** | **6.72 ms** |
| [loc 0.5.0](https://github.com/cgag/loc) | 4.19 ms | 31.61 ms | 10.87 ms |
| [tokei 15.0.0](https://github.com/Aaronepower/tokei) | 5.34 ms | 29.93 ms | 10.59 ms |
| [mezura 3.5.0](https://github.com/subamanis/mezura) | 10.15 ms | 49.94 ms | 15.35 ms |
| [scc 4.1.0](https://github.com/boyter/scc) | 10.48 ms | 33.57 ms | 17.08 ms |
| [gcloc 1.2.1](https://github.com/JoaoDanielRufino/gcloc) | 12.05 ms | 94.36 ms | 63.70 ms |
| [gocloc 0.7.1](https://github.com/hhatto/gocloc) | 19.27 ms | 77.25 ms | 103.20 ms |
| [SLOCCount 2.26](https://dwheeler.com/sloccount/) | 108.36 ms | 2,080.12 ms | 537.67 ms |
| [Ohcount 4.0.0](https://github.com/blackducksoftware/ohcount) | 4.30 ms | 78.46 ms | 535.66 ms |
| [cloc 2.10](https://github.com/AlDanial/cloc) | 87.00 ms | 458.74 ms | 1,992.12 ms |
| [Unified Code Count 2018.07](https://github.com/cl0ne/Unified-Code-Counter) | 22.16 ms | 1,033.74 ms | 8,551.36 ms |
| [sclc (trunk)](https://code.google.com/archive/p/sclc/) | 49.90 ms | 2,061.72 ms | 18,002.07 ms |

All counters reported 600, 60,000 and 600,000 lines of code, except SLOCCount. It skipped JavaScript and reported 400, 40,000 and 400,000.

Data generated using David A. Wheeler's 'SLOCCount'.

## bcloc and loc

This comparison used 31 timed runs per tool after five warmups. Both counters reported the same code counts.

| Counter | 1,200 lines | 120,000 lines | 1,200,000 lines |
| --- | ---: | ---: | ---: |
| bcloc 0.2.0 | **4.23 ms** | **19.42 ms** | **8.17 ms** |
| [loc 0.5.0](https://github.com/cgag/loc) | 4.54 ms | 28.30 ms | 13.28 ms |

The middle input has ten times as many files as the largest input. Both tools spend more time processing those files despite reading fewer lines.

### Worker count

A separate 31-run comparison varied only bcloc’s worker limit after five warmups. Times are relative to [loc](https://github.com/cgag/loc) in that run.

| Workers | 12 files | 1,200 files | 120 files |
| --- | ---: | ---: | ---: |
| 1 | **0.92×** | 0.86× | 1.35× |
| 2 | 0.95× | 0.63× | 0.90× |
| 3 | 0.95× | **0.62×** | 0.79× |
| 4 | 0.96× | 0.67× | 0.72× |
| 5 | 0.95× | 0.73× | 0.66× |
| 6 (default) | 0.99× | 0.78× | 0.65× |
| 8 | 1.00× | 0.91× | **0.61×** |

With 1,200 small files, `bcloc --processes=3` reduced the median from 23.60 to 19.00 ms. With 120 large files, eight workers were fastest at 7.22 ms.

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
