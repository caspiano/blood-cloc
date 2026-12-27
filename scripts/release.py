"""Check the matrix outputs and generate the tap formula and checksum file."""
import hashlib
from pathlib import Path
import re
import shutil
import sys

version, repo = sys.argv[1:]
if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
    sys.exit("Expected a stable X.Y.Z version")
if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
    sys.exit("Expected OWNER/REPO")

dist = Path("dist")
homepage = f"https://github.com/{repo}"
base = f"{homepage}/releases/download/v{version}"
hosts = ["macos-arm64", "linux-arm64", "linux-x86_64"]
archives = {host: f"bcloc-{version}-{host}.tar.gz" for host in hosts}
assets = [
    *archives.values(),
    f"bcloc_{version}_amd64.deb",
    f"bcloc_{version}_arm64.deb",
    f"bcloc-{version}-1.aarch64.rpm",
    f"bcloc-{version}-1.x86_64.rpm",
    f"bcloc-bin-{version}-1-aarch64.pkg.tar.zst",
    f"bcloc-bin-{version}-1-x86_64.pkg.tar.zst",
]


def digest(name):
    return hashlib.sha256((dist / name).read_bytes()).hexdigest()


def source(host):
    name = archives[host]
    return f'url "{base}/{name}"\n      sha256 "{digest(name)}"'


formula = f'''class Bcloc < Formula
  desc "Count physical lines of code and comments by language"
  homepage "{homepage}"
  version "{version}"
  license "MIT"

  on_macos do
    depends_on arch: :arm64
    depends_on macos: :sequoia
    on_arm do
      {source("macos-arm64")}
    end
  end

  on_linux do
    on_arm do
      {source("linux-arm64")}
    end
    on_intel do
      {source("linux-x86_64")}
    end
  end

  def install
    bin.install "bcloc"
    doc.install "LICENSE", "licenses"
  end

  test do
    (testpath/"example.c").write "// comment\\nint i;\\n"
    assert_equal 1, JSON.parse(shell_output("#{{bin}}/bcloc --json example.c"))["C"]["code"]
  end
end
'''
shutil.copy2("scripts/install.sh", dist / "install.sh")
assets.extend(["bcloc.rb", "install.sh"])
(dist / "bcloc.rb").write_text(formula)
(dist / "SHA256SUMS").write_text("".join(f"{digest(n)}  {n}\n" for n in sorted(assets)))
