"""CLI regression tests for input sources, language maps and diffs."""
import io
import json
import os
from pathlib import Path
import random
import re
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
import zipfile

binary = Path(sys.argv[1]).resolve()
cloc = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else None


def run(*args, stdin=None, status=0, tool=binary):
    result = subprocess.run([tool, *args], cwd=root, input=stdin, capture_output=True, timeout=30)
    assert result.returncode == status, (args, result)
    return result.stdout


def report(*args, stdin=None):
    return json.loads(run("--quiet", "--json", "--hide-rate", *args, stdin=stdin))


def compare(*args):
    if cloc:
        options = ["--quiet", "--hide-rate", "--json", *args]
        actual = json.loads(run("--format=cloc", *options))
        expected = json.loads(run(*options, tool=cloc))
        assert actual == expected, (args, actual, expected)


def sql_rows(script):
    # cloc uses wall-clock IDs, local timestamps, elapsed seconds and unordered inserts.
    text = re.sub(r"values\(\d+, ", "values(ID, ", script.decode())
    text = re.sub(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", "TIME", text)
    text = re.sub(r"('sample', )\d+\.\d+\);", r"\1SECONDS);", text)
    fixed, inserts = [], []
    for line in text.splitlines():
        (inserts if line.startswith("insert into t") else fixed).append(line)
    return fixed, sorted(inserts)


def git(*args):
    subprocess.run(["git", "-c", "user.name=Tester", "-c", "user.email=test@example.org",
                    "-c", "commit.gpgsign=false", "-c", "tag.gpgSign=false", "-c", "core.hooksPath=/dev/null", *args],
                   check=True, cwd=root, capture_output=True, timeout=15)


with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    code = b"# note\n\nx = 42\n"
    totals = dict(nFiles=1, code=1, blank=1, comment=1)
    assert report("--stdin-name=x.py", "-", stdin=code)["SUM"] == totals
    assert report("--force-lang=Python", "-", stdin=code)["SUM"] == totals
    run("-", stdin=code, status=2)
    (root / "input.data").write_bytes(code)
    (root / "🐙.py").write_bytes(code)
    output = run("--by-file", "--csv", "--hide-rate", "🐙.py")
    assert "🐙.py" in output.decode()
    for encoding in ("utf-8", "utf-16le", "utf-16be", "utf-32le", "utf-32be"):
        flags = ("--by-file", "--csv", "--hide-rate", f"--file-encoding={encoding}", "🐙.py")
        assert run(*flags) == output
        run("--out=saved", *flags)
        assert (root / "saved").read_bytes() == output.decode().encode(encoding)
    (root / "tiny.py").write_bytes(code)
    for encoding in ("iso-8859-1", "utf-16le", "utf-16be", "utf-32le"):
        src = "print('é')\n# hello\n\n"
        (root / "legacy.py").write_bytes(src.encode(encoding))
        assert report("--encoding=" + encoding, "legacy.py")["SUM"] == totals
    config = root / ".config/cloc/options.txt"
    config.parent.mkdir(parents=True)
    config.write_text("csv\nby_file\n")
    default_config = subprocess.check_output(
        [binary, "--format=cloc", "--hide-rate", "tiny.py"], cwd=root,
        env=dict(os.environ, HOME=str(root)), timeout=15)
    assert b"Python,tiny.py,1,1,1" in default_config
    for workers in [0, 1, 2, 4, 64]:
        assert report(f"--processes={workers}", "--timeout=0", "--progress-rate=1", "tiny.py")["SUM"] == totals
    if cloc:
        args = ["--quiet", "--hide-rate", "--show-errors", "--progress-rate=0", "missing.c", "tiny.py", "absent.py"]
        actual = subprocess.run([binary, "--format=cloc", *args], cwd=root, capture_output=True, check=True)
        expected = subprocess.run([cloc, *args], cwd=root, capture_output=True, check=True)
        assert (actual.stdout, actual.stderr) == (expected.stdout, expected.stderr)
    assert report("--force-lang=Python,data", "input.data")["SUM"] == totals
    compare("--force-lang=Python,data", "input.data")
    (root / "lang").write_text("Widget\n    filter remove_matches ^\\s*;\n"
                               "    filter remove_between_general (* *)\n"
                               "    extension wid\n    3rd_gen_scale 1.00\n")
    (root / "test.wid").write_text("; note\n(* long\n*)\nx\n")
    assert report("--read-lang-def=lang", "test.wid")["Widget"]["comment"] == 3
    compare("--read-lang-def=lang", "test.wid")
    for flag in ("--read-lang-def=lang", "--force-lang-def=lang"):
        for query in ("--show-lang=Widget", "--show-ext=^wid$", "--explain=Widget", "--show-lang=Python"):
            args = (flag, query)
            data = run("--format=cloc", *args)
            if cloc:
                assert data == run(*args, tool=cloc), args
            if "Python" not in query:
                assert b"Widget" in data and b"wid" in data
    assert b"Python" not in run("--force-lang-def=lang", "--show-lang")
    if cloc:
        for flag in ("--show-lang", "--show-ext"):
            for mode in ("--read-lang-def=lang", "--force-lang-def=lang"):
                assert run("--format=cloc", mode, flag) == run(mode, flag, tool=cloc)
    run("--force-lang-def=lang", "--write-lang-def=exported")
    assert (root / "exported").read_text() == (root / "lang").read_text()
    assert report("--force-lang-def=exported", "test.wid")["Widget"]["comment"] == 3
    (root / "override").write_text("Python\n    filter remove_matches ^;\n    extension py\n    3rd_gen_scale 1.00\n")
    compare("--read-lang-def=override", "tiny.py")
    compare("--force-lang-def=override", "tiny.py")
    assert report("--read-lang-def=override", "tiny.py")["Python"]["comment"] == 1
    assert report("--force-lang-def=override", "tiny.py")["Python"]["comment"] == 0
    (root / "compound").write_text(
        "Widget\n    filter remove_matches ^;\n    extension wid\n    3rd_gen_scale 1.00\n"
        "Table\n    filter remove_inline //.*$\n    extension data.wid\n    3rd_gen_scale 1.00\n")
    (root / "query.data.wid").write_text("// note\nselect 1;\n")
    for flags, commented in [([], 0), (["--inline"], 1)]:
        args = ("--read-lang-def=compound", *flags, "query.data.wid")
        assert report(*args)["Table"]["comment"] == commented
        compare(*args)
    (root / "collision").write_text("Widget\n    filter remove_matches ^;\n    extension py\n    3rd_gen_scale 1.00\n")
    run("--read-lang-def=collision", "tiny.py", status=2)
    compare("--force-lang-def=collision", "tiny.py")
    (root / "continuation").write_text(
        "Widget\n    filter remove_matches ^;\n    filter call_regexp_common C++\n"
        "    end_of_line_continuation \\\\$\n    extension wid\n    3rd_gen_scale 1.00\n")
    for filename, line, comments in [("line.wid", "// comment", 2), ("code.wid", "int x;", 1)]:
        (root / filename).write_text(line + " \\\n; note\n")
        flags = ("--read-lang-def=continuation", filename)
        assert report(*flags)["SUM"] == dict(nFiles=1, code=2-comments, comment=comments, blank=0)
        compare(*flags)
    filtered = report("--read-lang-def=continuation", "--diff", "line.wid", "code.wid")
    assert filtered["SUM"]["same"]["comment"] == 1
    (root / "bad").write_text("Widget\n    filter unknown\n    extension wid\n")
    run("--read-lang-def=bad", "test.wid", status=2)
    (root / "excess").write_text("Python 1 0 0 18446744073709551615\n")
    run("--sum-reports", "excess", status=2)
    (root / "large").write_text("Python 1 0 0 9223372036854775808\n")
    run("--sum-reports", "large", "large", status=2)
    (root / "a b.py").write_bytes(code)
    limited = report("--force-lang-def=lang", "test.wid", "a b.py")
    assert limited["SUM"]["nFiles"] == 1 and "Python" not in limited
    compare("--force-lang-def=lang", "test.wid", "a b.py")
    (root / "info").write_text("#!/usr/bin/env runme\n# about\nrun\n")
    (root / "exe").write_text("Widget\n    filter remove_matches ^#\n    script_exe runme\n"
                              "    3rd_gen_scale 1.00\n")
    compare("--force-lang-def=exe", "info")
    assert report("--force-lang-def=exe", "info")["Widget"]["code"] == 2
    for option in ("--write-lang-def", "--write-lang-def-incl-dup"):
        run(f"{option}=ours")
        native = (root / "ours").read_bytes()
        if cloc:
            run(f"{option}=theirs", tool=cloc)
            other = (root / "theirs").read_bytes()
            # The exports use each scanner's filter expressions.
            def mappings(data):
                return [line for line in data.splitlines() if not line.startswith(b"    filter ")]

            assert mappings(native) == mappings(other)
        if option.endswith("-dup"):
            run("--force-lang-def=ours", "tiny.py", status=2)
            continue
        (root / "query.c").write_text("/* header */\nint main() {}\n")
        (root / "script.js").write_text("// hello\nrun();\n")
        (root / "exe").write_text("#!/usr/bin/python\n# doc\nprint(1)\n")
        for definitions in (["ours", "theirs"] if cloc else ["ours"]):
            flags = (f"--force-lang-def={definitions}", "tiny.py", "query.c", "script.js", "exe")
            assert report(*flags)["SUM"] == dict(nFiles=4, code=5, blank=1, comment=4)
            compare(*flags)
    (root / "files").write_text("a b.py\n")
    assert report("--list-file=files")["SUM"] == totals
    assert report("--list-file=-", stdin=b"a b.py\n")["SUM"] == totals
    assert report("--list-file=-", stdin=b"") == {}
    compare("--list-file=files")

    entries = {"lib/main.py": code, "lib/unused.bin": b"abc", "lib/empty.py": b""}
    compression_modes = {"tar": "w", "tgz": "w:gz", "tar.gz": "w:gz", "tar.Z": "w:gz",
                         "tar.bz2": "w:bz2", "tar.xz": "w:xz"}
    for ext in ("zip", "whl", *compression_modes):
        name = "bundle." + ext
        if ext in ("zip", "whl"):
            compression = zipfile.ZIP_DEFLATED if ext == "whl" else zipfile.ZIP_STORED
            with zipfile.ZipFile(root / name, "w", compression=compression) as archive:
                for path, data in entries.items():
                    archive.writestr(path, data)
        else:
            with tarfile.open(root / name, compression_modes[ext]) as archive:
                for path, data in entries.items():
                    info = tarfile.TarInfo(path)
                    info.size = len(data)
                    archive.addfile(info, io.BytesIO(data))
        assert report(name)["SUM"] == totals
        assert report("--exclude-dir=lib", name) == {}
        assert report("--by-file", name)["lib/main.py"]["language"] == "Python"
        compare(name)
    for ext in ("tar.xz", "tar.bz2", "tar.Z"):
        with zipfile.ZipFile(root / "nested.zip", "w") as outer:
            outer.write(root / f"bundle.{ext}", f"package.{ext}")
        assert report("nested.zip")["SUM"] == totals
        (root / f"broken.{ext}").write_text("invalid")
        run(f"broken.{ext}", status=1)
    assert report("--sdir=keep", "bundle.tar")["SUM"] == totals
    assert [f.read_bytes() for f in (root / "keep").rglob("main.py")] == [code]
    archive = "it's here.tgz"
    (root / archive).write_bytes((root / "bundle.tgz").read_bytes())
    for command in ("tar -xzf >FILE<", "gzip -dc >FILE< | tar xf -"):
        assert report("--extract-with=" + command, archive)["SUM"] == totals
        compare("--extract-with=" + command, "bundle.tgz")
    flags = ("--sdir=extracted", "--extract-with=tar -xf '>FILE<'")
    assert report(*flags, "bundle.tar")["SUM"] == totals
    assert [f.read_bytes() for f in (root / "extracted").rglob("main.py")] == [code]
    run("--extract-with=false >FILE<", "bundle.tar", status=1)
    run("--extract-with=tar xf", "bundle.tar", status=2)
    assert report("--skip-archive=zip", "bundle.zip") == {}
    compare("--skip-archive=zip", "bundle.zip", "bundle.tar")
    for style in (tarfile.PAX_FORMAT, tarfile.GNU_FORMAT):
        path = "folder/" + "long-" * 30 + "name.py"
        with tarfile.open(root / "long.tar", "w", format=style) as archive:
            for member in [path, "../" + path]:
                info = tarfile.TarInfo(member)
                info.size = len(code)
                archive.addfile(info, io.BytesIO(code))
        by_path = report("--by-file", "--skip-uniqueness", "long.tar")
        assert by_path[path]["code"] == 1 and by_path["SUM"] == totals
    with zipfile.ZipFile(root / "nested.zip", "w") as archive:
        archive.write(root / "bundle.tgz", "src/bundle.tgz")
    assert report("nested.zip")["SUM"] == totals
    assert report("--exclude-dir=src", "nested.zip") == {}

    page = b"<html>\n<script>\n// note\nrun();\n</script>\n</html>\n"
    result = report("--syntax-aware", "--stdin-name=index.html", "-", stdin=page)
    assert result["regions"] == [dict(file="index.html", language="JavaScript",
                                      lines=2, comment=1, code=1, blank=0)]
    assert result["SUM"] == dict(nFiles=1, code=5, blank=0, comment=1)
    assert "regions" not in report("--stdin-name=index.html", "-", stdin=page)
    for name in ("Gemfile", "config.jsonc"):
        assert report("--syntax-aware", "--stdin-name=" + name, "-", stdin=b"{}\n")["SUM"]["code"] == 1

    with zipfile.ZipFile(root / "paths.zip", "w") as archive:
        archive.writestr("../escape.py", code)
        archive.writestr("/absolute.py", code)
    assert report("--sdir=unsafe", "paths.zip") == {}
    assert not list((root / "unsafe").rglob("*.py"))
    damaged = (root / "bundle.zip").read_bytes().replace(code, b"!" + code[1:])
    (root / "crc.zip").write_bytes(damaged)
    run("crc.zip", status=1)
    for name in ("bad.zip", "bad.tgz", "bad.tar"):
        (root / name).write_bytes(b"broken")
        run(name, status=1)

    for folder in ("old", "new"):
        (root / folder).mkdir()
        (root / folder / "keep.py").write_bytes(code)
    (root / "old/edit.py").write_text("one\ntwo\n# c\n\nlast\n")
    (root / "new/edit.py").write_text("one\nthree\n# d\n\nlast\n\n")
    (root / "new/extra.c").write_text("// a\nint xy;\n")
    (root / "old/removed.js").write_text("let a = 1;\n")
    result = report("--diff", "old", "new")
    assert result["modified"]["Python"] == dict(nFiles=1, code=1, comment=1, blank=0)
    assert result["same"]["Python"] == dict(nFiles=1, code=3, comment=1, blank=1)
    assert result["added"]["C"]["code"] == result["removed"]["JavaScript"]["code"] == 1
    assert result["SUM"]["added"]["blank"] == 1
    assert "old/edit.py" in report("--diff", "--by-file", "old", "new")["modified"]
    compare("--diff", "old", "new")
    compare("--diff", "--diff-timeout=0", "--timeout=10", "old", "new")
    assert report("--diff-alignment=pairs", "old", "new") == result
    assert report("--diff-list-file=pairs") == result
    if cloc:
        run("--quiet", "--diff-alignment=reference", "old", "new", tool=cloc)
        assert (root / "pairs").read_bytes() == (root / "reference").read_bytes()
    compare("--diff", "old/edit.py", "new/edit.py")
    if cloc:
        args = ["--quiet", "--hide-rate", "--diff", "old/edit.py", "new/edit.py"]
        assert run("--format=cloc", *args) == run(*args, tool=cloc)
    assert report("--diff", "bundle.zip", "bundle.tar")["SUM"]["same"] == totals
    run("--diff", "old", status=2)
    assert b"modified" in run("--diff", "--yaml", "old", "new")
    assert b"!= code" in run("--diff", "--csv", "old", "new")

    if cloc:
        for style in [[], ["--sql-style=Oracle"], ["--sql-style=Named_Columns"]]:
            for append in [[], ["--sql-append"]]:
                for inputs in [("a b.py", "new/extra.c"), ("--diff", "old", "new")]:
                    args = ["-q", "--sql=-", "--sql-project=sample", *style, *append, *inputs]
                    assert sql_rows(run("--format=cloc", *args)) == sql_rows(run(*args, tool=cloc)), args

    (root / "one's.py").write_bytes(code)
    for style in ["SQLite", "Named_Columns"]:
        options = ["--sql=data.sql", "--sql-style=" + style, "--sql-project=Marsh's Demo"]
        assert not run(*options, "one's.py")
        assert not run(*options, "--sql-append", "new/extra.c")
        with sqlite3.connect(":memory:") as db:
            db.executescript("pragma foreign_keys=on;\n" + (root / "data.sql").read_text())
            assert db.execute("select count(*) from metadata").fetchone() == (2,)
            assert db.execute("select Project, File, File_dirname, nCode, nScaled from t order by File").fetchall() == [
                ("Marsh's Demo", "new/extra.c", "new", 1, 0.77),
                ("Marsh's Demo", "one's.py", ".", 1, 4.2),
            ]
            assert db.execute("pragma foreign_key_check").fetchall() == []
    with sqlite3.connect(":memory:") as db:
        db.executescript(run("--diff", "--format=sql", "old", "new").decode())
        assert db.execute("select sum(nCode_added), sum(nCode_removed) from t_diff").fetchone() == (1, 1)
    run("--sql-project=test", "a b.py", status=2)
    run("--sql=-", "--sql-style=unknown", "a b.py", status=2)

    # An unchanged line in the middle separates two large edits.
    for name in ("a", "b"):
        block = (name + "\n") * 2050
        (root / f"{name}.py").write_text(block + "common\n" + block)
    large = report("--diff", "a.py", "b.py")["SUM"]
    assert large["modified"]["code"] == 4100 and large["same"]["code"] == 1

    # Repeated lines can give several valid alignments. Every alignment must
    # account for all the code and comments on both sides of each edit.
    rng = random.Random(654)
    for folder in ("before", "after"):
        (root / folder).mkdir()
        for i in range(80):
            lines = [rng.choice(["print(1)", "# note", "# a", "run(x)", "print(2)"])
                     for _ in range(rng.randrange(1, 30))]
            (root / folder / f"{i}.py").write_text("\n".join(lines) + "\n")
    flags = ["--by-file", "--skip-uniqueness"]
    diff = report(*flags, "--diff", "before", "after")
    before = report(*flags, "before")
    after = report(*flags, "after")
    for i in range(80):
        key = f"before/{i}.py"
        for field in ("code", "comment"):
            paired = diff["same"][key][field] + diff["modified"][key][field]
            assert before[key][field] == paired + diff["removed"][key][field]
            assert after[f"after/{i}.py"][field] == paired + diff["added"][key][field]

    # The optional SLOCCount adapter passes source on stdin, including for unusual names.
    (root / "a b.c").write_text("int x;\nint y;\n")
    if shutil.which("c_count"):
        compare("--use-sloccount", "a b.c", "a b.py")
    helpers = root / "helpers"
    helpers.mkdir()
    svn = helpers / "svn"
    svn.write_text("#!/bin/sh\n[ \"$*\" = 'list -R' ] || exit 2\nprintf 'a b.py\\n'\n")
    svn.chmod(0o755)
    helper_env = dict(os.environ, PATH=str(helpers) + os.pathsep + os.environ["PATH"])
    listing = subprocess.check_output([binary, "--json", "--vcs=svn"], env=helper_env, cwd=root, timeout=15)
    assert json.loads(listing)["SUM"] == totals
    counter = helpers / "c_count"
    counter.write_text("#!/bin/sh\ncat >counter-input\nprintf '1 -\\nTotal:\\n1\\n'\n")
    counter.chmod(0o755)
    external = subprocess.check_output(
        [binary, "--json", "--use-sloccount", "--skip-uniqueness", "a b.c"], cwd=root,
        env=helper_env, timeout=15)
    assert json.loads(external)["SUM"] == dict(nFiles=1, blank=0, code=1, comment=1)
    assert (root / "counter-input").read_bytes() == (root / "a b.c").read_bytes()

    git("init", "-q")
    git("add", "--", "a b.py")
    git("commit", "-qm", "first")
    assert report("--vcs=git")["SUM"] == totals
    compare("--by-file", "--vcs=git")
    compare("--by-file", "--files-from=git", "--include-submodules")
    assert report("--git", "--sdir=git-keep", "HEAD")["SUM"] == totals
    assert [f.read_bytes() for f in (root / "git-keep").rglob("a b.py")] == [code]
    (root / "a b.py").write_bytes(code + b"y = 2\n")
    git("add", "--", "a b.py")
    git("commit", "-qm", "second")
    git("branch", "base", "HEAD~1")
    git("tag", "v1", "HEAD")
    for flags in [("--git", "--diff"), ("--diff",), ("--git-diff-rel",), ("--git-diff-all",)]:
        assert report(*flags, "HEAD~1", "HEAD")["SUM"]["added"]["code"] == 1
        compare(*flags, "HEAD~1", "HEAD")
    assert report("HEAD")["SUM"]["code"] == 2
    for verbose in ("-v", "--verbose=2", "-verbose"):
        info = subprocess.run([binary, verbose, "--json", "HEAD"], cwd=root, capture_output=True, check=True)
        assert json.loads(info.stdout)["SUM"]["code"] == 2
        assert b"git ls-tree" in info.stderr and b"git cat-file" in info.stderr
        if verbose.endswith("=2"):
            assert b"sub=remove_matches" in info.stderr
    assert report("--diff", "base", "v1")["SUM"]["added"]["code"] == 1
    git("branch", "tiny.py")
    assert report("tiny.py")["SUM"]["code"] == 1
    assert report("--git", "tiny.py")["SUM"]["code"] == 1
    (root / "a b.py").unlink()
    assert report("--vcs=git") == {}
    assert report("--git", "HEAD")["SUM"]["code"] == 2
    run("--git", "invalid-ref", status=1)

    assert report("--stdin-name=frag.inc", "-", stdin=b"/* C fragment */\nstatic int f(void) { return 1; }\n")["C"]["code"] == 1
    assert report("--stdin-name=web.inc", "-", stdin=b"<?php\n$x = 1;\n")["PHP"]["code"] == 2
    assert report("--stdin-name=vars.inc", "-", stdin=b"$x = 1;\n")["PHP"]["code"] == 1
    assert report("--stdin-name=unit.inc", "-", stdin=b"x := 1;\n")["Pascal"]["code"] == 1
    assert report("--stdin-name=recipe.inc", "-", stdin=b'SRC_URI = "file://a"\n')["BitBake"]["code"] == 1

print("Input, language, archive, diff and Git checks passed")
