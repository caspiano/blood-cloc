"""Run the option and Git tables from a disposable cloc 2.10 checkout."""
import argparse
import glob
import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile

GIT_REVISION = "f647093e8be34e337366457005cfb8056b847ebb"


def git(cwd, *args):
    subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *args],
                   cwd=cwd, check=True, timeout=60)


def setup(checkout, fixture, root):
    shutil.copytree(checkout, root, symlinks=True, ignore=shutil.ignore_patterns(".git"))
    git(root, "init", "-q")
    git(root, "add", "-f", "tests/inputs")
    inputs = root / "tests/inputs"
    issues = inputs / "issues"
    ignored = issues / "132/ignore_git"
    ignored.mkdir(exist_ok=True)
    shutil.copy(inputs / "hi.py", ignored)
    (issues / "482/B").mkdir(exist_ok=True)
    link = issues / "540/hello.f"
    if not link.exists():
        link.symlink_to("Hello.f")
    suite = (root / "Unix/t/01_opts.t").read_text()
    content = suite.split("my $content = <<'EOF';\n")[1].split("\nEOF\n")[0]
    (issues / '898/irregular"file2.md').write_text(content + "\n")
    project = root / "Unix/cloc_submodule_test"
    git(root, "clone", "--quiet", "--no-checkout", str(fixture), str(project))
    git(project, "checkout", "--quiet", "-b", "bcloc-fixture", GIT_REVISION)


def cases(root, suite):
    text = (root / "Unix/t" / suite).read_text().split("my $Verbose")[0]
    text = re.sub(r"^ *#.*$", "", text, flags=re.M)
    # Only read the test tables. Expand globs without running a Perl or shell program.
    blocks = re.findall(r"^ *\{\s*'name'\s*=>.*?^ *\},", text, re.M | re.S)
    for block in blocks:
        fields = {key: value for key, _, value in
                  re.findall(r"'(\w+)'\s*=>\s*(['\"])(.*?)\2,", block, re.S)}
        cwd = root / "Unix" / fields.get("cd", ".")
        command = fields["args"].replace("\\\\", "\\").replace("\\$", "$")
        args = []
        for word in shlex.split(command):
            args.extend(sorted(glob.glob(word, root_dir=cwd)) or [word])
        yield fields["name"], cwd, args, fields.get("results")


def result(binary, args, cwd, filename, classic):
    cmd = [binary, "--quiet", "--hide-rate"]
    if classic:
        cmd.extend(["--format", "cloc"])
    structured = "--yaml" not in args and not any(a.startswith("--csv-delimiter") for a in args)
    if structured:
        cmd.append("--json")
    with tempfile.TemporaryDirectory() as temp:
        if filename:
            cmd.extend(["--out", Path(temp) / "results.yaml"])
        data = subprocess.check_output([*cmd, *args], cwd=cwd, timeout=60, stdin=subprocess.DEVNULL)
        if filename:
            data = (Path(temp) / filename).read_bytes()
    if not structured:
        return data
    report = json.loads(data or b"{}")
    # The two commands write into separate temporary directories.
    header = report.get("header", {})
    if "report_file" in header:
        header["report_file"] = Path(header["report_file"]).name
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("git_fixture", type=Path)
    parser.add_argument("--binary", type=Path, default=Path("./bcloc"))
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp) / "cloc"
        setup(args.checkout, args.git_fixture.resolve(), root)
        for suite, expected_count in [("01_opts.t", 132), ("02_git.t", 14)]:
            tests = list(cases(root, suite))
            assert len(tests) == expected_count, (suite, len(tests))
            for name, cwd, flags, filename in tests:
                expected = result(root / "cloc", flags, cwd, filename, False)
                actual = result(args.binary.resolve(), flags, cwd, filename, True)
                if expected != actual:
                    raise AssertionError((name, flags, expected, actual))
            print(f"{suite}: {len(tests)} cloc 2.10 comparisons passed")


if __name__ == "__main__":
    main()
