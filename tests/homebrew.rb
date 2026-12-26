# Run with brew ruby after scripts/release.py has assembled dist/.
require "digest"
require "formulary"
require "simulate_system"

path = Pathname("dist/bcloc.rb").realpath
targets = [
  [:sequoia, :arm, "macos-arm64"],
  [:linux, :arm, "linux-arm64"],
  [:linux, :intel, "linux-x86_64"],
]
targets.each do |os, arch, host|
  Homebrew::SimulateSystem.with(os: os, arch: arch) do
    formula = Formulary.from_path(path)
    abort "Unexpected formula for #{host}" unless formula.name == "bcloc" && formula.license == "MIT"
    archive = "bcloc-#{formula.version}-#{host}.tar.gz"
    url = "#{formula.homepage}/releases/download/v#{formula.version}/#{archive}"
    abort "Wrong download for #{host}" unless formula.stable.url == url
    sha256 = Digest::SHA256.file(path.dirname/archive).hexdigest
    abort "Wrong SHA-256 for #{host}" unless formula.stable.checksum.to_s == sha256
    puts "Homebrew verified #{archive}"
  end
end
