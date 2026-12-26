"""Compare complete reports byte for byte with cloc 2.10."""
from pathlib import Path
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

binary = Path(sys.argv[1]).resolve()
reference = sys.argv[2] if len(sys.argv) > 2 else "cloc"
assert subprocess.check_output([reference, "--version"]).strip() == b"2.10"


def compare(root, *options, outputs=()):
    args = ["--quiet", "--hide-rate", *options]
    # cloc 2.10 warns on stderr when --fmt and --hide-rate are combined.
    res = subprocess.run([reference, *args], cwd=root, capture_output=True, timeout=30)
    if res.returncode != 0:
        err = res.stderr.decode("utf-8", "replace")
        out = res.stdout.decode("utf-8", "replace")
        raise AssertionError(
            f"{reference} {args} exited {res.returncode}\nstdout:\n{out}\nstderr:\n{err}"
        )
    want = res.stdout
    files = {root / name: (root / name).read_bytes() for name in outputs}
    for path in files:
        path.unlink()
    got = subprocess.check_output([binary, "--format", "cloc", *args], cwd=root, timeout=30)
    assert got == want, (args, want, got)
    for path, expected in files.items():
        actual = path.read_bytes()
        assert actual == expected, (args, path, expected, actual)


cases = 0
with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    (root / "app.py").write_text('# main\nprint("hello")\nprint(2)\n')
    (root / "main.c").write_text('/* hello */\n\nint i;\n')
    (root / "lib.rs").write_text('// hello\nfn example() {}\n')
    (root / "empty.py").touch()
    short = "x" * 26 + ".c"
    long = "y" * 27 + ".c"
    (root / short).write_text("int a;\n")
    (root / long).write_text("int b;\n")
    formats = [[], ["--csv"], ["--yaml"], ["--json"], ["--xml"], ["--md"]]
    for inputs in [["."], ["app.py"], ["empty.py"], ["--exclude-ext=rs", "."],
                   ["--include-lang=C", "."], ["--skip-uniqueness", "."],
                   ["--sum-one", short], ["--sum-one", long]]:
        for output in formats:
            for detail in [[], ["--by-file"]]:
                compare(root, *output, *detail, *inputs)
                cases += 1
    for options in [("--by-percent=cm",), ("--percent",), ("--summary-cutoff=c:1",),
                    ("--by-percent=cb", "--by-file"), ("--by-percent=cmb", "--by-file")]:
        for output in formats:
            compare(root, *options, *output, "main.c", "app.py")
            cases += 1
    for output in formats:
        compare(root, "--by-file-by-lang", *output, "app.py", "main.c")
        cases += 1
    for options in [("--show-lang",), ("--show-ext",), ("--show-lang=Python",),
                    ("--show-ext=^C$",), ("--show-lang=TypeScript",), ("--show-lang=C++",),
                    ("--show-lang=Perl",), ("--show-os",), ("--windows", "--show-os")]:
        compare(root, *options)
        cases += 1
    (root / "café.py").write_text("pass\\n")
    compare(root, "--by-file", "café.py", "app.py")
    cases += 1
    for encoding in ("UTF-8", "UTF-16", "utf16le", "UTF-16BE", "UTF-32", "UTF-32LE", "ascii",
                     "iso-8859-1", "euc-kr"):
        compare(root, "--by-file", "--csv", f"--file-encoding={encoding}", "--out=saved",
                "café.py", outputs=["saved"])
        cases += 1
    compare(root, "--file-encoding=UTF-16", "--found=list", "--ignored=skipped", "--unique=unique",
            "--categorized=langs", "--counted=used", "--strip-comments=txt", "café.py",
            outputs=["list", "skipped", "unique", "langs", "used", "café.py.txt"])
    cases += 1
    special = "test&<x>'a.py"
    (root / special).write_text("pass\n")
    compare(root, "--by-file", "--xml", special)
    cases += 1
    (root / "other.py").write_text('# main\nprint("welcome")\nprint(2)\nquit()\n')
    for output in [[], ["--csv"], ["--csv-delimiter=|"], ["--xml"], ["--md"], ["--by-percent=cm"]]:
        for detail in [[], ["--by-file"]]:
            compare(root, "--diff", *detail, *output, "app.py", "other.py")
            cases += 1
    compare(root, "--diff", "--by-file", long, short)
    cases += 1
    (root / "only-blanks.py").write_text("\n\n")
    (root / "many.js").write_text("// header\n" + "run();\n" * 1234)
    # Distinct values avoid cloc's random order for --fmt rows tied on code.
    for layout in range(1, 6):
        for options in [("app.py",), ("app.py", "main.c"),
                        ("--by-percent=cm", "app.py", "main.c", "only-blanks.py"),
                        ("--percent", "app.py", "main.c"),
                        ("--ksep=_", "many.js", "main.c"),
                        ("--thousands-delimiter=,", "many.js", "app.py")]:
            compare(root, f"--fmt={layout}", *options)
            cases += 1

    (root / "plain").write_text("# header\nprint(1)\n")
    (root / "Makefile").write_text("all:\n\tmake\n")
    (root / "script").write_text("#!/usr/bin/env runme\n# example\nrun()\n")
    (root / "tool").write_text("#! /usr/bin/python -u\n# example\nrun()\n")
    (root / "tool.c").write_text("#!/usr/bin/python\n# example\nrun()\n")
    (root / "tool.txt").write_text("#!/usr/bin/env runme\n# note\nrun()\n")
    (root / "binary.py").write_bytes(b"print('\x00')\n# comment\n")
    (root / "setup.c.in").write_text("// template\nint main() {}\n")
    (root / "config").write_text("# defaults\ninclude-lang Python\n--by-file\ncsv\n")
    (root / "paths").write_text("main.c\napp.py\n")
    for options in [
        ("--lang-no-ext=Python", "plain", "Makefile"),
        ("--lang-no-ext=Rust", "--script-lang=Python,runme", "script", "tool"),
        ("--script-lang=python,runme", "script", "tool.txt"),
        ("--script-lang=JavaScript,python", "tool", "tool.c"),
        ("--force-lang=python,c", "tool.c"),
        ("--read-binary-files", "binary.py"),
        ("--autoconf", "setup.c.in"),
        ("--autoconf", "--force-lang=JavaScript,c", "setup.c.in"),
        ("--autoconf", "--include-ext=in", "setup.c.in"),
        ("--skip-archive=py", "app.py", "main.c"),
        ("--files-from=cat paths",),
        ("--vcs=cat paths | grep app",),
        ("--files-from=printf '%s\\n' 'app.py'",),
        ("--stat", "--skip-win-hidden", "main.c"),
        ("-include_lang=Python", "--hide_rate", "app.py", "main.c"),
        ("--BY_FILE", "--include_ext=c", "app.py", "main.c"),
        ("--encoding=utf8", "app.py"),
    ]:
        compare(root, "--by-file", "--csv", *options)
        cases += 1
    for options in [("--config=config",), ("--config", "config", "--include-lang=C"),
                    ("--include-lang=C", "--config=config")]:
        compare(root, *options, "main.c", "app.py")
        cases += 1
    for options in [("app.py",), ("--diff", "app.py", "other.py")]:
        compare(root, "--xsl=report.xsl", *options)
        compare(root, "--xsl=1", *options)
        ET.parse(root / ("cloc-diff.xsl" if "--diff" in options else "cloc.xsl"))
        cases += 2
    scripts = root / "scripts"
    scripts.mkdir()
    for interpreter in (
        "python python2 python2.7 python3 python3.10 python3.15 perl perl5 php php5 bash sh "
        "tcsh ksh zsh fish awk nawk mawk gawk ruby lua ruby2 tclsh elixir node nodejs "
        "python3.12 deno swift scala sed wish Rscript dash csh groovy raku escript nix-shell "
        "julia dtrace ghci runhaskell runghc"
    ).split():
        (scripts / f"run_{interpreter}.unknown").write_text(
            f"#!/usr/bin/env {interpreter}\n# check\nprint(1)\n")
    compare(root, "--by-file", "--csv", "scripts")
    cases += 1

    for options in [["app.py"], ["app.py", "main.c", "lib.rs"], ["--sum-one", "only-blanks.py"],
                    ["--sum-one", long], ["--by-percent=cm", "main.c", "app.py"]]:
        for output in formats:
            for detail in [[], ["--by-file"]]:
                compare(root, "--3", *detail, *output, *options)
                cases += 1

    inputs = root / "inventory"
    inputs.mkdir()
    for file, content in {
        "a.py": "# comment\nx=1\n", "b.py": "# comment\nx=1\n",
        "hello.py": "pass\n", "same.py": "common\n", "same.txt": "common\n",
        "main.c": "int a;\n", "binary.c": "a\0b\n", "empty.py": "", "unknown.xyz": "?\n",
        "README": "#!/bin/sh\necho hello\n", ".gitignore": "build/\n",
        "template.in": "config\n", "app.o.d": "build dependency\n",
        "generated.go": "// Code generated by tool. DO NOT EDIT.\npackage main\n",
        "kept.go": "// header\n// Code generated by tool. DO NOT EDIT.\npackage main\n",
        "autogen.sh": "#!/bin/sh\nls\n", "File.cs": "// <auto-generated>\n",
    }.items():
        (inputs / file).write_text(content)
    lists = ("found", "categorized", "unique", "counted", "ignored")
    switches = [f"--{name}={name}" for name in lists]
    for options in [*formats, ["--skip-uniqueness"], ["--include-ext=py"], ["--exclude-ext=c"],
                    ["--include-lang=python"], ["--exclude-lang=Python"], ["--include-content=^x"],
                    ["--exclude-content=comment"], ["--no-autogen"]]:
        compare(root, *options, *switches, "inventory", outputs=lists)
        cases += 1
    compare(root, "--no-autogen", "list")
    cases += 1

    sources = {
        "hello.c": "// about\n\nint i; // note\n/* block */ int j;\n// end\n",
        "multiline.c": "int i; /* start\n end */ int j;\n/* more\n */ int k;\n",
        "main.js": 'let url = "http://x"; // url\n/* ignored */\nrun();\n',
        "app.py": '#!/usr/bin/python\n"""doc"""\n# header\nprint(2)  # inline\n',
        "all.rs": "// only comments\n\n",
        "demo.sh": '#!/bin/sh\r\n# note\r\necho "hi" # hello\r\n',
        "test.java": 'String url = "http://x"; // note\n',
        "demo.sql": "select 1; -- inline\n-- hi\n/* header */ select 2; /* end */\n",
        "only.py": "x = 2 # inline",
        "demo.html": "hello\n<!-- comment -->\n<p>hello</p> <!-- hi -->\n",
    }
    (root / "source").mkdir()
    for name, content in sources.items():
        (root / "source" / name).write_bytes(content.encode())
    for flag, options in [("strip-code", []), ("strip-comments", []),
                          ("strip-comments", ["--strip-str-comments"]),
                          ("strip-comments", ["--original-dir", "--skip-uniqueness"])]:
        prefix = "source/" if "--original-dir" in options else ""
        outputs = [f"{prefix}{name}.out" for name in sources]
        compare(root, f"--{flag}=out", *options, "--by-file", "--csv", "source", outputs=outputs)
        cases += 1

    for language in ("C", "C++", "Python", "Go", "JavaScript", "TypeScript", "Rust", "HTML",
                     "SQL", "XML", "Bourne Shell", "CSS"):
        compare(root, "--explain=" + language)
        cases += 1
    for source in ("hello.c", "multiline.c", "main.js", "app.py", "demo.sh", "demo.html", "only.py"):
        for flags in [[], ["--strip-str-comments"]]:
            compare(root, "--print-filter-stages", *flags, "source/" + source)
            cases += 1

    for source in ("app.py", "demo.sql", "demo.sh", "main.js", "hello.c"):
        compare(root, "--inline", "--strip-comments=inline", "source/" + source, outputs=[source + ".inline"])
        cases += 1
    (root / "build.sh").write_text("#!/bin/sh\necho hello\n")
    for report_name, files in [
        ("first", ["main.c", "app.py"]), ("second", ["build.sh", "other.py"]),
        ("one", ["main.c"]), ("change", ["--diff", "app.py", "other.py"]),
        ("changes.csv", ["--diff", "--csv", "app.py", "other.py"]),
    ]:
        script = subprocess.check_output([reference, "-q", "--hide-rate", *files], cwd=root, timeout=30)
        (root / report_name).write_bytes(script)
    for options in [("first", "second"), ("first", "first"), ("one",),
                    ("--diff", "change"), ("--diff", "--csv", "changes.csv", "changes.csv")]:
        compare(root, "--sum-reports", *options)
        cases += 1
    compare(root, "--sum-reports", "--out=sum", "first", "second", outputs=["sum.lang", "sum.file"])
    cases += 1
print(f"{cases} cloc 2.10 report comparisons passed")
