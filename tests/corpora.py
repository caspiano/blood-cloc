"""Compare cloc and bcloc on pinned source trees. Never run or package their code."""
import argparse
import hashlib
from pathlib import Path, PurePosixPath
import json
import subprocess
import tarfile
import tempfile

SOURCES = [
    ("cgag/loc", "tests/data", 44, "3f8b6e1d2001d8c520752235623275de9ce01aac",
     "f35582505fb604859217b4deeadb95ef3c48aadded99273adb915e1eeea31fd8"),
    ("XAMPPRocky/tokei", "tests/data", 206, "c14f744716272fadeb27a74443cdffa0af35f82f",
     "28fc333e9d81f26e29796ebdfdb3f56e44af6e592e3ff40df7836491f024e29c"),
    ("subamanis/mezura", "mezura-core/tests/fixtures/lang", 89, "502930fb0d38b465a6eaf0e238bff59706c39b7a",
     "a7b11f50ddcefbc441d3db7d056f4ec0286c7885223b6d0d3a0980d448f4a8b4"),
    ("boyter/scc", "examples/language", 178, "339835b9e693b873a6fea9eafddda9e45bb715ba",
     "cbdc5e932372d90708332fe4e46b9794191cda65394d7795e9e2cbe35f5d7cc0"),
    ("JoaoDanielRufino/gcloc", "test/fixtures/code_samples", 19, "09ccbeea2f52f6afd65e73fe7c4e29c5faef0b75",
     "44a93597ccc18cb546c739d292878f4e15165b113065eb45b204a424b54e290d"),
    ("blackducksoftware/ohcount", "test/src_dir", 163, "24b1e53db41d65de8d2e3f4f5d4657c4b6b862ee",
     "4a8b8224bbc86bceeece263c0a3968a6a13b8bc388a6c42f0754f537ac5546b3"),
    ("hhatto/gocloc", "examples", 2, "338db72fa02203dd93559d4418bc60ddef7c12b7",
     "a0d6f7220c4f30f71711ccac8bb7d406e7b80a843611edea93cfdb5fc0865e29"),
    ("loc-conformance/linejudge", "cases", 117, "a6c7e59fa6be63a67aa1fcf93f04bdff055e2bac",
     "6f6603e04bf54e2af41edef0da162109e4b8e5743bf75d49e9abb9cc46caaf2d"),
]
FIELDS = ("language", "blank", "comment", "code")


def samples(root, archives, repo, folder, size, commit, digest):
    name = repo.split("/")[1]
    archive = (archives or root) / f"{name}.tgz"
    if not archives:
        subprocess.run(["curl", "-fsSL", "--retry", "3", "-o", archive,
                        f"https://codeload.github.com/{repo}/tar.gz/{commit}"], check=True)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != digest:
        raise ValueError(f"checksum mismatch for {archive}")
    base = PurePosixPath(f"{name}-{commit}")
    prefix = base / folder
    paths = set()
    with tarfile.open(archive) as tar:
        for item in tar:
            path = PurePosixPath(item.name)
            if not item.isfile() or not path.is_relative_to(base) or ".." in path.parts:
                continue
            dest = root / name / path.relative_to(base)
            # Ohcount has two files whose names differ only in case.
            if dest.exists():
                dest = root / name / "case-variant" / path.relative_to(base)
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as out:
                out.write(tar.extractfile(item).read())
            if path.is_relative_to(prefix) and (name != "linejudge" or path.name.startswith("input.")):
                paths.add(str(dest.relative_to(root)))
    if len(paths) != size:
        raise ValueError(f"{repo} expected {size} samples, found {len(paths)}")
    return name, paths


def counts(binary, root, name, flags):
    data = json.loads(subprocess.check_output(
        [binary, *flags, "--timeout=0", "--quiet", "--by-file", "--json", "--hide-rate", "--skip-uniqueness", name],
        cwd=root, timeout=120))
    header = data.pop("header")
    data.pop("SUM")
    if len(data) != header["n_files"] or not data:
        raise ValueError(f"incomplete report for {name} from {binary}")
    return {path: tuple(row[k] for k in FIELDS) for path, row in data.items()}


def compare(reference, root, name, samples=(), flags=()):
    ref = counts(reference, root, name, flags)
    got = counts(Path("bcloc").resolve(), root, name, ("--format", "cloc", *flags))
    seen = ref.keys() | got.keys()
    mismatches = sorted(path for path in seen if ref.get(path) != got.get(path))
    if mismatches:
        raise AssertionError("\n".join(
            f"{path} {flags}: cloc {ref.get(path)}, bcloc {got.get(path)}" for path in mismatches))
    print(f"{' '.join((name, *flags))}: {len(seen)} counted files match", end="")
    if samples:
        counted = len(samples & seen)
        print(f", {counted}/{len(samples)} samples counted, {len(samples)-counted} ignored by both", end="")
    print()
    return len(seen)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cloc", type=Path)
    parser.add_argument("--archives", type=Path, help="read local NAME.tgz files instead of downloading")
    args = parser.parse_args()
    reference = args.cloc.resolve()
    total = 0
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        for source in SOURCES:
            name, paths = samples(root, args.archives, *source)
            total += compare(reference, root, name, paths)
            if name == "linejudge":
                for option in ("--strip-str-comments", "--docstring-as-code"):
                    compare(reference, root, name + "/cases", paths, (option, "--match-f=^input\\."))
    if (reference.parent / "Unix/t/00_C.t").is_file():
        total += compare(reference, reference.parent, ".")
    print(f"{total} counted files agree across the source trees")


if __name__ == "__main__":
    main()
