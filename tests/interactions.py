"""Cross-check input sources, output keys and diff classifications."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile

BINARY = Path(sys.argv.pop(1)).resolve()


def unique_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise AssertionError(f"duplicate JSON key {key!r}")
        obj[key] = value
    return obj


def tar_member(name, data):
    output = io.BytesIO()
    with tarfile.open(fileobj=output, mode="w:gz") as tar:
        entry = tarfile.TarInfo(name)
        entry.size = len(data)
        tar.addfile(entry, io.BytesIO(data))
    return output.getvalue()


class Interactions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def report(self, *args, data=None, env=None):
        output = subprocess.check_output(
            [BINARY, "--json", "--hide-rate", *args], cwd=self.root,
            input=data, env=env, timeout=30)
        return json.loads(output, object_pairs_hook=unique_keys)

    def git(self, *args):
        subprocess.run(
            ["git", "-c", "user.name=Tests", "-c", "user.email=test@example.org",
             "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args],
            cwd=self.root, check=True, timeout=15)

    def test_source_decoding(self):
        text = "# café\n\nx = 1\n"
        for encoding, data in [
            ("utf8-bom", text.encode("utf-8-sig")),
            ("utf16-le", b"\xff\xfe" + text.encode("utf-16-le")),
            ("utf16-be", b"\xfe\xff" + text.encode("utf-16-be")),
            ("binary", b"x\0y\n"), ("empty", b""), ("lossy", b"x\xff = 2\n"),
        ]:
            with self.subTest(encoding=encoding):
                (self.root / "file.py").write_bytes(data)
                with zipfile.ZipFile(self.root / "file.zip", "w") as archive:
                    archive.writestr("file.py", data)
                flags = ("--by-file", "--unicode")
                direct = self.report(*flags, "file.py")
                self.assertEqual(direct, self.report(*flags, "file.zip"))
                self.assertEqual(direct, self.report(*flags, "--stdin-name=file.py", "-", data=data))
                if encoding.startswith("utf"):
                    self.assertEqual(direct["SUM"], dict(nFiles=1, code=1, comment=1, blank=1))
                elif encoding in ("binary", "empty"):
                    self.assertEqual(direct, {})

    def test_git_bytes_and_batch(self):
        self.git("init", "-q")
        for name, data in {
            "bom.py": b"\xef\xbb\xbf# comment\nx = 1\n",
            "wide.py": "# note\nx = 2\n".encode("utf-16"),
            "zero.py": b"", "binary.c": b"abc\0def",
            "tab\tand\nnewline.c": b"// note\nint x;",
            "large.js": b"run();\n" * 30000,
            "lossy.py": b"x\xff = 2\n",
        }.items():
            (self.root / name).write_bytes(data)
        self.git("add", ".")
        self.git("commit", "-qm", "fixtures")
        flags = ("--unicode", "--by-file")
        expected = self.report(*flags, "--vcs=git")
        trace = self.root / "git.log"
        actual = self.report(*flags, "--git", "HEAD", env=dict(os.environ, GIT_TRACE=str(trace)))
        self.assertEqual(actual, expected)
        jobs = [line for line in trace.read_text().splitlines() if "built-in: git cat-file" in line]
        self.assertEqual(len(jobs), 1, jobs)
        self.assertIn("--batch", jobs[0])

    def test_git_changed_files(self):
        self.git("init", "-q")
        path = "tab\tand\nnewline.py"
        (self.root / path).write_text("# note\nold()\n")
        (self.root / "same.c").write_text("int a;\n")
        (self.root / "before.py").write_text("# gone\n")
        self.git("add", ".")
        self.git("commit", "-qm", "before")
        (self.root / path).write_text("# note\nnew()\n")
        (self.root / "before.py").unlink()
        (self.root / "after.c").write_text("int b;\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "after")
        trace = self.root / "trace"
        flags = ("--by-file", "--diff", "HEAD~1", "HEAD")
        report = self.report("--git", *flags, env=dict(os.environ, GIT_TRACE=str(trace)))
        self.assertEqual(set(report["same"]), {path, "before.py", "after.c"})
        self.assertEqual(report["same"][path]["comment"], 1)
        self.assertEqual(report["modified"][path]["code"], 1)
        self.assertEqual(report["removed"]["before.py"]["comment"], 1)
        self.assertEqual(report["added"]["after.c"]["code"], 1)
        jobs = trace.read_text()
        self.assertIn("git diff-tree", jobs)
        self.assertNotIn("git ls-tree", jobs)
        self.assertEqual(jobs.count("built-in: git cat-file"), 1)
        all_files = self.report("--git-diff-all", *flags)
        self.assertEqual(all_files["same"]["same.c"]["code"], 1)

    def test_size_limit(self):
        self.git("init", "-q")
        directory = self.root / "tree"
        directory.mkdir()
        with zipfile.ZipFile(self.root / "bundle.zip", "w") as archive:
            for name, data in [("a.py", b"x=1\n" * 100000), ("b.py", b"# ok\n")]:
                (directory / name).write_bytes(data)
                archive.writestr("tree/" + name, data)
        self.git("add", "tree")
        self.git("commit", "-qm", "small and large")
        flags = ("--max-file-size=0.01", "--by-file")
        expected = self.report(*flags, "tree")
        self.assertEqual(expected["SUM"], dict(nFiles=1, blank=0, comment=1, code=0))
        for source in [("bundle.zip",), ("--vcs=git",), ("--git", "HEAD")]:
            self.assertEqual(self.report(*flags, *source), expected, source)
        self.assertEqual(self.report(*flags, "tree/a.py")["SUM"]["code"], 100000)

    def test_directory_links(self):
        tree = self.root / "tree"
        tree.mkdir()
        (tree / "app.py").write_text("x = 1\n")
        (tree / "loop").symlink_to(tree, target_is_directory=True)
        (tree / "broken").symlink_to(tree / "absent")
        (tree / "a").symlink_to(tree / "b")
        (tree / "b").symlink_to(tree / "a")
        external = self.root / "external"
        external.mkdir()
        (external / "lib.py").write_text("# external\n")
        (tree / "vendor").symlink_to(external, target_is_directory=True)
        expected = self.report("tree")
        self.assertEqual(expected["SUM"]["nFiles"], 1)
        self.assertEqual(self.report("--follow-links", "--exclude-dir=vendor", "tree"), expected)
        self.assertEqual(self.report("--follow-links", "--no-recurse", "tree"), expected)
        self.assertEqual(self.report("--follow-links", "tree")["SUM"]["nFiles"], 2)

    def test_nested_paths_and_diff(self):
        for name, code in (("before.zip", b"x = 1\n"), ("after.zip", b"x = 2\n")):
            with zipfile.ZipFile(self.root / name, "w") as outer:
                outer.writestr("src/a.tgz", tar_member("lib/index.py", code))
                outer.writestr("src/b.tgz", tar_member("lib/index.py", b"# other\n"))
                outer.writestr("lib/index.py", b"pass\n")
        before = self.report("--by-file", "before.zip")
        paths = {"src/a.tgz!/lib/index.py", "src/b.tgz!/lib/index.py", "lib/index.py"}
        self.assertEqual(set(before) - {"SUM", "header"}, paths)
        self.assertEqual(before["SUM"]["nFiles"], 3)
        diff = self.report("--by-file", "--diff", "before.zip", "after.zip")
        self.assertEqual(set(diff["same"]), paths)
        self.assertEqual(diff["modified"]["src/a.tgz!/lib/index.py"]["code"], 1)
        self.assertEqual(diff["same"]["src/b.tgz!/lib/index.py"]["comment"], 1)
        self.assertEqual(diff["same"]["lib/index.py"]["code"], 1)

    def test_separate_archives_and_repeated_arguments(self):
        for name in ("a.zip", "b.zip"):
            with zipfile.ZipFile(self.root / name, "w") as archive:
                archive.writestr("index.py", name + "\n")
        result = self.report("--by-file", "a.zip", "b.zip")
        self.assertEqual(set(result) - {"SUM", "header"}, {"a.zip!/index.py", "b.zip!/index.py"})
        repeated = self.report("--by-file", "--skip-uniqueness", "a.zip", "a.zip")
        self.assertEqual(len(repeated) - 2, repeated["SUM"]["nFiles"])
        self.assertEqual(repeated["SUM"]["nFiles"], 2)

    def test_embedded_diff(self):
        page = "<html>\n<script>\n// note\nrun();\n</script>\n</html>\n"
        (self.root / "a.html").write_text(page)
        (self.root / "b.html").write_text(page.replace("run", "stop"))
        report = self.report("--syntax-aware", "--diff", "a.html", "b.html")
        self.assertEqual(report["SUM"]["same"], dict(nFiles=0, code=4, comment=1, blank=0))
        self.assertEqual(report["SUM"]["modified"], dict(nFiles=1, code=1, comment=0, blank=0))

    def test_diff_preserves_each_side(self):
        self.git("init", "-q")
        (self.root / "rules").write_text(
            "Widget\n    filter remove_matches ^\\s*;\n"
            "    filter remove_between_general (* *)\n    extension wid\n")
        files = {
            "page.html": "<script>\n// script\nrun(OLD)\n</script>\n<style>\n/* css */\n</style>\n",
            "widget.vue": "<script lang='ts'>\n// types\nlet x = OLD\n</script>\n",
            "script.py": '#!/usr/bin/python\n"""doc\ntext\n"""\n# note\nx = OLD\n',
            "example.lhs": "prose\n\n> example = OLD\n",
            "notebook.ipynb": '"cell_type": "code",\n"source": [\n"# note",\n"OLD"\n]\n',
            "build.cmake": "#[=[\ntext\n]=]\nmessage(OLD)\n",
            "app.pl": "#!/usr/bin/perl\n=head1 Title\ntext\n=cut\nprint OLD;\n",
            "program.c": 'char *s = "/*";\n// note\nint x = OLD;\n',
            "notes.wid": "; heading\r\n(* test\r\n*)\r\nOLD\r\n",
            "shell.sh": "cat <<EOF\n# text\nEOF\n# comment\necho OLD\n",
            "same.js": "// unchanged\n\nx();\n",
            "wide.py": "# wide\n\ny = OLD\n",
            "forced.txt": "// forced\nfunction f() { return OLD }\n",
        }
        for version in ("old", "new"):
            directory = self.root / version
            directory.mkdir()
            with zipfile.ZipFile(self.root / f"{version}.zip", "w") as bundle:
                for name, original in files.items():
                    text = original.replace("OLD", "NEW") if version == "new" else original
                    data = text.encode("utf-16" if name == "wide.py" else "utf-8")
                    (directory / name).write_bytes(data)
                    (self.root / name).write_bytes(data)
                    bundle.writestr(name, data)
            self.git("add", "--", *files)
            self.git("commit", "-qm", version)
        for mode in [(), ("--syntax-aware",), ("--strip-str-comments",),
                     ("--syntax-aware", "--docstring-as-code", "--skip-uniqueness")]:
            with self.subTest(mode=mode):
                flags = ("--unicode", "--read-lang-def=rules", "--force-lang=JavaScript,txt", *mode)
                directory = self.report(*flags, "--diff", "old", "new")
                self.assertEqual(directory, self.report(*flags, "--diff", "old.zip", "new.zip"))
                self.assertEqual(directory, self.report(*flags, "--git-diff-all", "--diff", "HEAD~1", "HEAD"))
                changed = self.report(*flags, "--git", "--diff", "HEAD~1", "HEAD")
                self.assertEqual(changed["SUM"]["same"]["nFiles"], 0)
                self.assertEqual(changed["SUM"]["modified"], directory["SUM"]["modified"])
                diff = self.report(*flags, "--by-file", "--diff", "old.zip", "new.zip")
                for version, side in (("old", "removed"), ("new", "added")):
                    counts = self.report(*flags, "--by-file", f"{version}.zip")
                    self.assertEqual(set(diff[side]), files.keys())
                    for name in files:
                        for field in ("comment", "code"):
                            found = sum(diff[part][name][field] for part in ("same", "modified", side))
                            self.assertEqual(found, counts[name][field], (version, name, field))
                    self.assertEqual(diff["same"]["same.js"]["blank"], 1)
                self.assertGreaterEqual(diff["same"]["script.py"]["code"], 1)
                self.assertEqual(diff["modified"]["notes.wid"]["code"], 1)


if __name__ == "__main__":
    unittest.main()
