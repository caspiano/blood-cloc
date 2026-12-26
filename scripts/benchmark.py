"""Time local counters on the same deterministic tree. No downloads or uploads."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import tempfile
import time

# Arguments and index of physical code lines in the summary row, starting at zero.
TOOLS = {
    "bcloc": (["./bcloc", "--quiet", "--hide-rate"], 1),
    "cloc": (["cloc", "--quiet", "--hide-rate"], 3),
    "mezura": (["mezura", "--output", "json"], None),
    "loc": (["loc"], 4),
    "gcloc": (["gcloc"], 4),
    "gocloc": (["gocloc"], 3),
    "Ohcount": (["ohcount"], 1),
    "scc": (["scc"], 4),
    "sclc": (["sclc", "-recurse"], 3),
    "SLOCCount": (["sloccount"], None),
    "tokei": (["tokei"], 2),
    "UCC": (["UCC", "-nodup", "-nocomplex", "-unified"], 1),
}
SIZES = [(12, 25), (1200, 25), (120, 2500)]


def populate(root, files, blocks):
    for i in range(files):
        ext = ("c", "py", "js")[i % 3]
        marker = "#" if ext == "py" else "//"
        with (root / f"file{i}.{ext}").open("w") as out:
            for j in range(blocks):
                name = f"x{i}_{j}"
                out.write(f"{marker} file {i}\n\n")
                if ext == "py":
                    out.write(f"{name} = 42\n{name} += 1\n")
                else:
                    kind = "int" if ext == "c" else "const"
                    out.write(f"{kind} {name} = 42;\n{kind} y{i}_{j} = 43;\n")


def measure(tool, root, work):
    cmd, index = TOOLS[tool]
    args = [*cmd, str(root)]
    if tool == "mezura":
        args = [cmd[0], str(root), *cmd[1:]]
    if tool == "SLOCCount":
        args = [*cmd, "--datadir", str(work), str(root)]
    if tool == "UCC":
        args = [*cmd, "-outdir", str(work), "-dir", str(root), "*"]
    start = time.perf_counter_ns()
    proc = subprocess.run(args, capture_output=True, timeout=180)
    ms = (time.perf_counter_ns() - start) / 1e6
    proc.check_returncode()
    text = proc.stdout.decode(errors="replace")
    if tool == "mezura":
        code = json.loads(text)["total"]["code"]
    elif tool == "SLOCCount":
        line = next(s for s in text.splitlines() if "Total Physical Source" in s)
        code = int(line.split("=")[1].replace(",", ""))
    elif tool == "sclc":
        line = next(s for s in text.splitlines() if "***** TOTAL" in s)
        code = int(line.split()[index])
    else:
        if tool == "UCC":
            text = (work / "outfile_summary.csv").read_text().replace(",", " ")
        line = next(s for s in text.splitlines() if re.match(r"^\s*(sum:|total\b)", s, re.I))
        code = int(re.findall(r"[0-9]+", line.replace(",", ""))[index])
    return ms, code


def benchmark(root, files, blocks, tools, runs, warmups):
    populate(root, files, blocks)
    times = {name: [] for name in tools}
    counts = {}
    for trial in range(runs + warmups):
        # Alternate the order so each counter runs both early and late.
        for name in (tools if trial % 2 == 0 else reversed(tools)):
            with tempfile.TemporaryDirectory() as scratch:
                ms, code = measure(name, root, Path(scratch))
            if name.startswith("bcloc") and code != files * blocks * 2:
                raise ValueError(f"unexpected code count {code} in bcloc table")
            if counts.setdefault(name, code) != code:
                raise ValueError(f"{name} changed counts between runs")
            if trial >= warmups:
                times[name].append(ms)
    expected = dict(nFiles=files, blank=files * blocks, comment=files * blocks,
                    code=files * blocks * 2)
    for name in tools:
        if name == "cloc" or name.startswith("bcloc"):
            data = subprocess.check_output([*TOOLS[name][0], "--json", root])
            report = json.loads(data)
            assert report["SUM"] == expected, report
            for lang in ("C", "Python", "JavaScript"):
                assert report[lang] == {k: v // 3 for k, v in expected.items()}, report
    medians = {name: statistics.median(values) for name, values in times.items()}
    baseline = "loc" if "loc" in medians else next(iter(medians))
    for name, ms in medians.items():
        relative = f"  {ms / medians[baseline]:.2f}× {baseline} time" if len(medians) > 1 else ""
        print(f"{name:10} {files:5} files {files*blocks*4:9} lines "
              f"{ms:9.2f} ms {counts[name]:8} code{relative}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tools", nargs="+", choices=TOOLS, default=list(TOOLS))
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--warmups", type=int, default=1)
    parser.add_argument("--workers", type=int, nargs="+", default=[],
                        help="compare additional bcloc worker counts with the default")
    args = parser.parse_args()
    if args.workers and ("bcloc" not in args.tools or min(args.workers) < 0):
        parser.error("--workers requires bcloc and nonnegative worker counts")
    for workers in dict.fromkeys(args.workers):
        name = f"bcloc/{workers}"
        cmd, index = TOOLS["bcloc"]
        TOOLS[name] = ([*cmd, f"--processes={workers}"], index)
        args.tools.append(name)
    available = [t for t in args.tools if shutil.which(TOOLS[t][0][0])]
    if missing := set(args.tools) - set(available):
        print("Unavailable:", ", ".join(sorted(missing)), flush=True)
    if not available or args.runs < 1 or args.warmups < 0:
        parser.error("need installed tools, positive runs and nonnegative warmups")
    with tempfile.TemporaryDirectory() as home:
        os.environ["HOME"] = home
        for size in SIZES:
            with tempfile.TemporaryDirectory() as directory:
                benchmark(Path(directory), *size, available, args.runs, args.warmups)
