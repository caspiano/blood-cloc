"""Compare generated input files with the pinned cloc executable in one batch."""
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile


def examples():
    for extension in ("c", "js", "py"):
        yield f"bare-cr.{extension}", "a\rb\r\nc\rd\r"
    for marker in ("/*", "*/"):
        for width in (0, 14, 15, 16, 30, 31, 32, 47, 48, 62, 63, 64, 79, 80):
            op = "open" if marker == "/*" else "close"
            yield f"{op}-{width}.py", " " * width + marker + "\nprint(1)\n"
    for seed in range(256):
        rng = random.Random(seed)
        ext = rng.choice(("c", "js", "rs", "py"))
        comment = "#" if ext == "py" else "//"
        choices = ["", " ", "\t", "x", "é", comment, comment + " note", "x " + comment]
        if ext == "py":
            choices += ['"""a\nb\n"""', "'/*'", "'*/'"]
        else:
            choices += ["/* note */", "/* start\n\nend */", "x /* comment */", "/* */ x"]
        text = "\n".join(" " * rng.randrange(17) + rng.choice(choices)
                         for _ in range(rng.randrange(1, 25)))
        text += rng.choice(("", "\n"))
        yield f"seed-{seed}.{ext}", text.replace("\n", rng.choice(("\n", "\r\n")))


def continuations():
    # Substitute each language's line comment and continuation marker.
    templates = [
        "x~\n\nz", "@~\n\nz", "x~\n@ hi\nz", "x~\n@ hi~\nz", "x~\n/* note */\nz",
        "x @ hi~\ny\nz", "@ hi~\ny\nz", "x @ hi~\n\ny\nz", "x @ hi~\n@ note\ny\nz",
        "x~\n\ny", "x~\ny~\n@ note\nz", "x~\n\n@ note\ny", "/*\nx~\ny\n*/", "/*\nx~\n\ny\n*/",
        "x~\ny // hi~\nz", "x~\n   @ note\nz", "x ~\n@ note \nz", "x// c~\ny\nz", "x //~\ny\nz",
        "x~\n\n@ note\nz",
    ]
    for ext in ("c", "go", "js", "rs", "s", "py", "sh", "pro", "do", "v", "cs", "m"):
        comment = {"s": ";", "py": "#", "sh": "#", "pro": ";", "m": "%"}.get(ext, "//")
        marker = {"m": "...", "do": "///", "pro": "$"}.get(ext, "\\")
        for number, template in enumerate(templates):
            text = template.replace("~", marker).replace("@", comment) + "\n"
            for name, ending in [("lf", "\n"), ("crlf", "\r\n")]:
                yield f"continuation-{name}-{number}.{ext}", text.replace("\n", ending)


def language_examples(definitions):
    # Discover unambiguous extensions from the reference, independent of bcloc's detector.
    extensions = {}
    for line in definitions.read_text().splitlines():
        if not line.startswith(" "):
            name = line
        elif line.startswith("    extension "):
            extensions.setdefault(name, []).append(line.split()[-1])
    assert len(extensions) == 373
    comments = [
        "// test", "# test", "; test", "-- test", "/* test */", "<!-- test -->",
        "(* test *)", "% test", "! test", "' test", "## test", "///test", "* test",
        ";; test", "--[[ hello ]]", "x // test",
    ]
    blocks = ["///*test", "(* aa\nbbb\n*)", "/* aa\nbb\n*/", "{- test -}", '"hi"', '"""doc"""']
    examples = comments + ["#! /usr/bin/env python3", "  #test", "  .. test"] + blocks + [
        '"""\nhello\n"""', "x\n\n// y\n# note\n/* z */",
    ]
    combined = "\n".join(comments + blocks + ["run();"]) + "\n"
    for i, suffixes in enumerate(extensions.values()):
        for j, example in enumerate(examples):
            yield f"marker-{i}-{j}.{suffixes[0]}", example + "\n"
        for j, suffix in enumerate(suffixes):
            # An unmarked .tpl can also be a template for a different engine.
            text = combined + ("{* caption *}\n{$value}\n" if suffix == "tpl" else "")
            yield f"suffix-{i}-{j}.{suffix}", text


def counts(tool, root, flags):
    data = json.loads(subprocess.check_output(
        [Path(tool).resolve(), "--quiet", "--hide-rate", "--json", "--by-file",
         "--skip-uniqueness", *flags, "."], cwd=root, stderr=subprocess.PIPE, timeout=180))
    data.pop("header")
    data.pop("SUM")
    return data


def main(binary, reference):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory) / "src"
        root.mkdir()
        exported = [Path(directory) / name for name in ("cloc", "bcloc")]
        for tool, definitions in zip((reference, binary), exported):
            subprocess.run([Path(tool).resolve(), f"--write-lang-def={definitions}"], check=True)
        inputs = dict(examples())
        inputs.update(language_examples(exported[0]))
        for name, text in inputs.items():
            (root / name).write_bytes(text.encode())
        for definitions in (*exported, None):
            if not definitions:
                for name, text in continuations():
                    inputs[name] = text
                    (root / name).write_bytes(text.encode())
            flags = [f"--force-lang-def={definitions}"] if definitions else []
            label = f"{definitions.name} definitions" if definitions else "built-in rules"
            expected = counts(reference, root, flags)
            actual = counts(binary, root, flags)
            for name, text in inputs.items():
                key = "./" + name
                if key not in expected or actual.get(key) != expected[key]:
                    raise AssertionError((label, name, text, expected.get(key), actual.get(key)))
            assert expected.keys() == actual.keys()
            print(f"{len(inputs)} generated files match cloc with {label}")


if __name__ == "__main__":
    main(*sys.argv[1:])
