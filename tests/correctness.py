"""Independent scanner examples. Expected counts include every physical line."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

# First field is an actual filename. Markers are one per input line.
# + code, # comment, - blank. None of the samples depend on upstream data.
CASES = [
    ("prefixed.c", "\ufeff// preamble\nint version;\n", "#+"),
    ("inside.c", "int ready;\n\ufeff// embedded mark\n", "++"),
    ("quotes.c", 'puts("/*"); // */\n/*\n\n  */ int k;\n', "+#-+"),
    ("pair.d", "/+ depth\n/+ inner +/\nstill a comment\n+/ int x;\n", "###+"),
    ("delimiters.d", "/* +/ */\n/+ */ +/\nreturn;", "##+"),
    ("mapping.vim", '  " mapping\nlet title = "q"\n', "#+"),
    ("shell.ps1", " " * 63 + "<# open\nbody\n#> Get-Item .\n", "##+"),
    ("escaped.ps1", 'echo "an `" escape" <# open\nclosed #>\n', "+#"),
    ("literal.ps1", "echo `'word <# open\nclosed #>\n", "+#"),
    ("path.sql", "SELECT 'dir\\'; /* note\ncontinued */\n", "+#"),
    ("boundary.bat", "REM heading\nREMOVE target\n:: note\necho REM test", "#+#+"),
    ("docs.py", 'def f():\n    """note\n\n    end"""\n    return 1', "+#-#+"),
    ("tabs.py", "\t# indent\r\n\t\r\n\f\nprint('#')", "#--+"),
    ("after.rs", "/* a /* b */\n c */ let x = 3; // d\n", "#+"),
    ("adjacent.js", "/* one *//* two */\n/**/ value++;\n", "#+"),
]


def prefixes():
    # Check every prefix so swapping two lines' classifications cannot pass.
    for name, text, markers in CASES:
        lines = text.split("\n")
        if text.endswith("\n"):
            lines.pop()
        if len(lines) != len(markers):
            raise ValueError(f"bad line annotations in {name}")
        for end in range(1, len(lines) + 1):
            prefix = text if end == len(lines) else "\n".join(lines[:end]) + "\n"
            yield f"{end}-{name}", prefix, markers[:end]


# cloc filters whole pairs, even in incomplete files. Its Batch filter
# also accepts REM as a prefix of a longer word.
CLOC = {
    "2-quotes.c": "++", "3-quotes.c": "++-",
    "1-shell.ps1": "+", "2-shell.ps1": "++",
    "2-boundary.bat": "##", "3-boundary.bat": "###", "4-boundary.bat": "###+",
    "2-docs.py": "++", "3-docs.py": "++-",
}


def check(binary, *flags):
    with TemporaryDirectory() as folder:
        root = Path(folder)
        for name, text, _ in prefixes():
            (root / name).write_bytes(text.encode("utf-8"))
        report = json.loads(subprocess.check_output(
            [binary, *flags, "--by-file", "--json", "--hide-rate", "--skip-uniqueness", "."],
            cwd=root, timeout=15))
        errors = []
        for name, _, markers in prefixes():
            if not flags:
                markers = CLOC.get(name, markers)
            want = dict(blank=markers.count("-"), comment=markers.count("#"), code=markers.count("+"))
            row = report.get(f"./{name}", {})
            got = {k: row.get(k) for k in want}
            if want != got:
                errors.append(f"{name}: expected {want}, got {got}")
        if errors:
            raise AssertionError("\n".join(errors))
        print(f"{len(CASES)} independent scanner cases passed {flags}")


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve())
    check(Path(sys.argv[1]).resolve(), "--syntax-aware")
