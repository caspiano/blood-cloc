"""Compare per-language and total counts against the cloc 2.10 language suite."""
import argparse
from collections import Counter
import glob
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys


def cases(root):
    suite = (root / "Unix/t/00_C.t").read_text()
    for block in suite.split("'name' =>")[1:]:
        ref = re.search(r"'ref'\s*=>\s*'([^']+)'", block)[1]
        args = block.split("'args'")[1].split("},")[0].split("'ref'")[0]
        words = shlex.split("".join(re.findall("'([^']*)'", args)))
        expanded = []
        for word in words:
            expanded.extend(sorted(glob.glob(word, root_dir=root / "Unix")) or [word])
        yield root / "Unix" / ref, expanded


def expected(path):
    result = {}
    section = None
    for line in path.read_text().splitlines():
        if line.rstrip().endswith(":") and not line.startswith(" "):
            section = line.rstrip()[:-1].strip().strip("'")
        m = re.fullmatch(r"\s+(nFiles|blank|comment|code):\s*(\d+)\s*", line)
        if section != "header" and m:
            result.setdefault(section, {})[m[1]] = int(m[2])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--binary", type=Path, default=Path("./bcloc"))
    parser.add_argument("--live", action="store_true", help="compare to the checkout’s cloc executable instead of stored counts")
    opts = parser.parse_args()
    passed = 0
    total = 0
    tests = list(cases(opts.checkout))
    references = Counter(ref for ref, _ in tests)
    for ref, args in tests:
        total += 1
        # A reference used by unrelated inputs cannot identify the expected result.
        live = opts.live or references[ref] > 1
        if live:
            reference = subprocess.run([str((opts.checkout / "cloc").resolve()), "--quiet",
                                        "--json", "--hide-rate", *args],
                                       capture_output=True, cwd=opts.checkout / "Unix", timeout=30)
            reference.check_returncode()
            want = json.loads(reference.stdout)
        else:
            want = expected(ref)
            assert "SUM" in want, ref
        run = subprocess.run([opts.binary.resolve(), "--format=cloc", "--quiet",
                              "--hide-rate", "--json", *args],
                             capture_output=True, cwd=opts.checkout / "Unix", timeout=30)
        got = json.loads(run.stdout) if not run.returncode else {}
        if not live:
            got.pop("header", None)
        if not run.returncode and want == got:
            passed += 1
        else:
            print(" ".join(args), want, "got", got or run.stderr.decode().strip())
    print(f"{passed}/{total} upstream language cases matched")
    return int(total != 331 or passed != total)


if __name__ == "__main__":
    sys.exit(main())
