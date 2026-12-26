"""Exercise the built executable using a disposable project tree."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

binary = Path(sys.argv[1]).resolve()


def run(*args, status=0):
    result = subprocess.run([binary, *args], capture_output=True, text=True, timeout=10)
    assert result.returncode == status, result
    return result.stdout


def counts(files, blank, comment, code):
    return dict(nFiles=files, blank=blank, comment=comment, code=code)


with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    assert json.loads(run("--json", root)) == {}
    assert run(root) == ""
    (root / "sub dir").mkdir()
    (root / "sub dir/app.py").write_bytes(b'# header\r\n\r\nx = "#" # ok')
    (root / "src.c").write_bytes(b"/* hello\n */\nint i; // inline\n")
    (root / "empty.py").touch()
    (root / "main.blood").write_text("// hello\n\npub fn main() {}\n")
    (root / "loop").symlink_to(root, target_is_directory=True)
    (root / "link.py").symlink_to(root / "sub dir/app.py")
    (root / "binary.c").write_bytes(b"ab\0cd")
    (root / "invalid.py").write_bytes(b"\xff")
    (root / "unknown.xyz").write_text("ignored")
    for ignore in [".git", "node_modules", "generated", "build"]:
        (root / ignore).mkdir()
        (root / ignore / "ignore.c").write_text("ignored")
    actual = json.loads(run("--json", "--exclude-dir=generated,build,node_modules", root))
    header = actual.pop("header")
    assert header["n_files"] == 4 and header["n_lines"] == 10
    for key in ("elapsed_seconds", "files_per_second", "lines_per_second"):
        assert header[key] > 0
    assert actual == {
        "Blood": counts(1, 1, 1, 1),
        "C": counts(1, 0, 2, 1),
        "Python": counts(2, 1, 1, 2),
        "SUM": counts(4, 2, 4, 4),
    }, actual
    assert run("--format=cloc", "--sum-one", root / "src.c", root / "empty.py").splitlines()[-2].split() == [
        "SUM:", "1", "0", "2", "1"
    ]
    run(root / "missing", status=1)
    run("--unknown", status=2)
    for flag in ("--processes", "--progress-rate", "--timeout", "--diff-timeout"):
        run(flag + "=-1", root, status=2)
        run(flag + "=nan", root, status=2)
    run("--strip-code=one", "--strip-comments=two", root, status=2)
    run("--strip-code=../../extension", root, status=2)
    run("--only-count-files", "--strip-comments=clean", root, status=2)
    run("--lang-no-ext=python", root, status=2)
    run("--script-lang=Python", root, status=2)
    run("--script-lang=Unknown,example", root, status=2)
    run("--lang-no-ext=SUM", root, status=2)
    run("--skip-archive=[", root, status=2)
    assert "Blood" in run("--show-ext=^blood$")
    assert "JSONC" in run("--show-lang=jsonc")
    for key in ("header", "regions", "SUM"):
        run("--force-lang=" + key, root, status=2)
    run("--json", "--csv-delimiter=|", root, status=2)
    short = run("--help")
    full = run("--help-all")
    assert short == run("-h") and "Examples" in short and "--help-all" in short
    assert "--diff-list-file" not in short and "--diff-list-file" in full
    assert "--format" in short and "--format" in full
    for args, hint in [
        (["--jsno"], "Did you mean --json?"),
        (["--jsno", root], "Did you mean --json?"),
        (["--exclude-dir"], "--exclude-dir requires a value"),
        (["--out", "--json"], "--out requires a value"),
        (["--report-file"], "--report-file requires a value"),
        (["--json=yes"], "--json does not take a value"),
        (["--format="], "--format requires a value"),
    ]:
        result = subprocess.run([binary, *args], text=True, capture_output=True, timeout=10)
        assert result.returncode == 2 and not result.stdout and hint in result.stderr, result
    for a, b in [
        ("--format=sql", "--json"), ("--sql=-", "--csv"),
        ("--fmt=1", "--json"), ("--format=json", "--format=modern"),
        ("--sql=one.sql", "--out=two.sql"), ("--sql=-", "--fmt=1"),
    ]:
        run(a, b, root, status=2)
        run(b, a, root, status=2)
    for flags in [("--format=sql", "--out"), ("--out", "--format=sql")]:
        dest = root / "counts.sql"
        args = [flag if flag != "--out" else f"--out={dest}" for flag in flags]
        assert run(*args, root / "src.c") == ""
        assert "create table metadata" in dest.read_text()
        dest.unlink()
    assert run("--format=cloc", "--json", "--hide-rate", root) == run("--json", "--format=cloc", "--hide-rate", root)
    version = run("--version").strip().split()[1]

# Golden cloc 2.10 output and the default table.
with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    (root / "sample.c").write_text("int a;\n")
    (root / "sample.py").write_text("# hello\na = 1\nb = 2\n")
    rule = "-" * 79
    modern = run(root)
    assert modern.splitlines() == [
        "Language  Files  Code  Comments  Blank  Lines",
        "Python        1     2         1      0      3",
        "C             1     1         0      0      1",
        "",
        "Total         2     3         1      0      4",
    ]
    assert run("--format=modern", "--hide-rate", root) == modern
    assert run("--format", "cloc", "--quiet", "--hide-rate", root).splitlines() == [
        "github.com/AlDanial/cloc v 2.10",
        rule,
        "Language                     files          blank        comment           code",
        rule,
        "Python                           1              0              1              2",
        "C                                1              0              0              1",
        rule,
        "SUM:                             2              0              1              3",
        rule,
    ]
    assert "Total" not in run(root / "sample.py")
    assert run("--sum-one", root / "sample.py").splitlines()[-1].split() == [
        "Total", "1", "2", "1", "0", "3"]
    for fmt in ["json", "csv", "yaml", "xml", "md"]:
        assert run("--format", fmt, "--hide-rate", root) == run("--" + fmt, "--hide-rate", root)
    run("--format", status=2)
    run("--format=none", root, status=2)
    run("--fmt=6", root, status=2)
    run("--fmt=0", root, status=2)
    combined = json.loads(run("--by-file-by-lang", "--json", root))
    assert combined["by_file"]["SUM"] == combined["by_lang"]["SUM"] == counts(2, 0, 1, 3)
    run("--format=json", "--csv", root, status=2)
    with tempfile.TemporaryDirectory() as unicode_dir:
        paths = [Path(unicode_dir) / name for name in ("中文.py", "abcd.py", "a🔥b.py", "café.py")]
        for i, path in enumerate(paths):
            path.write_text(f"x = {i}\\n")
        rows = run("--by-file", *paths).splitlines()[1:5]
        assert len(rows) == 4 and len({row.split(".py")[1] for row in rows}) == 1, rows
    by_file = run("--by-file", root).splitlines()
    assert by_file[0].split() == ["File", "Code", "Comments", "Blank", "Lines"]
    assert by_file[1].split()[-4:] == ["2", "1", "0", "3"]
    assert by_file[-1].split() == ["Total", "3", "1", "0", "4"]
    report = json.loads(run("--hide-rate", "--json", root))
    assert list(report) == ["header", "Python", "C", "SUM"]
    assert report["header"] == dict(cloc_url="bcloc", cloc_version=version,
                                    n_files=2, n_lines=4)
    assert report["SUM"] == counts(2, 0, 1, 3)
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "first\nsecond.py"
        path.write_text("x = 1\n")
        lines = run("--by-file", path).splitlines()
        assert len(lines) == 2 and lines[1].startswith(json.dumps(str(path), ensure_ascii=False))
        dest = Path(temp) / "counts.txt"
        assert not run("--format=modern", "--out", dest, root)
        assert dest.read_text() == modern
        path.write_text("x = 1\n" * 10000)
        large = run("--sum-one", path).splitlines()
        assert large[1].split() == ["Python", "1", "10000", "0", "0", "10000"]
        assert len(large[0]) == len(large[1]) == len(large[-1])
    copy = root / "copy.c"
    copy.write_bytes((root / "sample.c").read_bytes())
    assert json.loads(run("--json", root))["SUM"]["nFiles"] == 2
    assert json.loads(run("--skip-uniqueness", "--json", root))["SUM"]["nFiles"] == 3
    assert json.loads(run("--include-ext", "py", "--json", root))["SUM"] == counts(1, 0, 1, 2)
    assert json.loads(run("--exclude-lang=Python", "--json", root))["SUM"] == counts(1, 0, 0, 1)
    assert run("--hide-rate", "--csv", root).splitlines()[1:] == [
        "1,Python,0,1,2", "1,C,0,0,1", "2,SUM,0,1,3"
    ]
    assert "'Python' :\n  nFiles: 1" in run("--yaml", root)
    strange = root / 'a,b"c.py'
    strange.write_text('"""module doc"""\nprint(1)\n')
    out = root / "report.json"
    assert not run("--out", out, "--json", "--by-file", strange)
    data = json.loads(out.read_text())
    assert data[str(strange)] == dict(language="Python", code=1, comment=1, blank=0)
    assert data["header"]["report_file"] == str(out)
    assert json.loads(run("--json", "--docstring-as-code", strange))["SUM"]["code"] == 2
    run("--include-ext", status=2)

# Duplicates can span batches. cloc picks the last recognised path in lexical order.
with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    paths = [root / f"unit-{i}.c" for i in range(300)]
    for i, path in enumerate(paths):
        path.write_text(f"// {i}\n" + "int a;\n" * 20)
    duplicate = root / "copy.js"
    duplicate.write_bytes(paths[0].read_bytes())
    report = json.loads(run("--json", "--by-file", *paths, duplicate))
    assert report["SUM"] == counts(300, 0, 300, 6000)
    assert str(paths[0]) in report and str(duplicate) not in report
    reverse = json.loads(run("--json", "--by-file", duplicate, paths[0]))
    assert str(paths[0]) in reverse and str(duplicate) not in reverse
    report = json.loads(run("--json", "--skip-uniqueness", *paths, duplicate))
    assert report["SUM"] == counts(301, 0, 301, 6020)

# .gitignore files are respected by default in modern mode, disabled by --no-ignore and --format cloc.
with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    (root / ".git").mkdir()
    (root / ".gitignore").write_text("node_modules/\n*.gen.py\n!keep.gen.py\n/top.c\n")
    (root / "main.py").write_text("x = 1\n")
    (root / "skip.gen.py").write_text("y = 2\n")
    (root / "keep.gen.py").write_text("z = 3\n")
    (root / "top.c").write_text("int a;\n")
    (root / "node_modules").mkdir()
    (root / "node_modules" / "dep.js").write_text("const d = 1;\n")
    (root / "sub").mkdir()
    (root / "sub" / "top.c").write_text("int b;\n")
    (root / "sub" / ".gitignore").write_text("local.py\n")
    (root / "sub" / "local.py").write_text("w = 4\n")

    default = json.loads(run("--json", "--by-file", root))
    assert default["SUM"]["nFiles"] == 3
    assert str(root / "main.py") in default
    assert str(root / "keep.gen.py") in default
    assert str(root / "sub" / "top.c") in default
    assert str(root / "skip.gen.py") not in default
    assert str(root / "top.c") not in default
    assert str(root / "node_modules" / "dep.js") not in default
    assert str(root / "sub" / "local.py") not in default

    # Scanning a subdirectory still respects ancestor .gitignore up to .git.
    sub_only = json.loads(run("--json", "--by-file", root / "sub"))
    assert sub_only["SUM"]["nFiles"] == 1
    assert str(root / "sub" / "top.c") in sub_only

    # Explicit file arguments bypass .gitignore.
    explicit = json.loads(run("--json", "--by-file", root / "top.c"))
    assert explicit["SUM"]["nFiles"] == 1

    # --no-ignore counts everything.
    no_ignore = json.loads(run("--no-ignore", "--json", "--by-file", root))
    assert no_ignore["SUM"]["nFiles"] == 7

    # --format cloc disables .gitignore for cloc 2.10 parity.
    classic = json.loads(run("--format", "cloc", "--json", "--by-file", root))
    assert classic["SUM"]["nFiles"] == 7
