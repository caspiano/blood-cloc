#!/usr/bin/env bash
set -euo pipefail
host=$1
version=$2
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
test "$(./bcloc --version)" = "bcloc $version"
binary=$(file -b bcloc)
case $host in
  macos-arm64) [[ $binary == *Mach-O*arm64* ]] ;;
  linux-arm64) [[ $binary == *ELF*aarch64* ]]; deb=arm64; rpm=aarch64 ;;
  linux-x86_64) [[ $binary == *ELF*x86-64* ]]; deb=amd64; rpm=x86_64 ;;
  *) exit 1 ;;
esac

mkdir -p dist
archive="dist/bcloc-$version-$host.tar.gz"
export COPYFILE_DISABLE=1
tar -czf "$archive" bcloc README.md BENCHMARKS.md CONTRIBUTING.md LICENSE licenses
for file in bcloc LICENSE licenses/blood/*; do
  tar -xOf "$archive" "$file" | cmp "$file" -
done
if [[ $host == macos-arm64 ]]; then exit 0; fi

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
install -Dm755 bcloc "$work/deb/usr/bin/bcloc"
install -Dm644 LICENSE "$work/deb/usr/share/doc/bcloc/copyright"
cp -R licenses/blood "$work/deb/usr/share/doc/bcloc/blood"
mkdir "$work/deb/DEBIAN"
cat > "$work/deb/DEBIAN/control" <<CONTROL
Package: bcloc
Version: $version
Architecture: $deb
Maintainer: bcloc contributors <noreply@github.com>
Section: devel
Priority: optional
Depends: libc6 (>= 2.39)
Suggests: git, subversion, bzip2, xz-utils, gzip
Description: Count physical lines of code and comments by language
CONTROL
dpkg-deb --root-owner-group --build "$work/deb" "dist/bcloc_${version}_$deb.deb"

cat > "$work/bcloc.spec" <<SPEC
Name: bcloc
Version: $version
Release: 1
Summary: Count physical lines of code and comments by language
License: MIT
%global debug_package %{nil}
%description
A recursive source line counter implemented in Blood.
%install
install -Dm755 "$PWD/bcloc" %{buildroot}%{_bindir}/bcloc
install -Dm644 "$PWD/LICENSE" %{buildroot}%{_datadir}/licenses/bcloc/LICENSE
cp -R "$PWD/licenses/blood" %{buildroot}%{_datadir}/licenses/bcloc/blood
%files
%{_bindir}/bcloc
%license %{_datadir}/licenses/bcloc
SPEC
rpmbuild --define "_topdir $work" -bb "$work/bcloc.spec"
cp "$work/RPMS/$rpm/"*.rpm dist/
dpkg-deb -x "dist/bcloc_${version}_$deb.deb" "$work/check"
cmp LICENSE "$work/check/usr/share/doc/bcloc/copyright"
"$work/check/usr/bin/bcloc" --version
rpm_file="dist/bcloc-$version-1.$rpm.rpm"
test "$(rpm -qp --qf '%{LICENSE}' "$rpm_file")" = MIT
rpm -qpl "$rpm_file" | grep -Fx /usr/share/licenses/bcloc/LICENSE
rpm -qpl "$rpm_file" | grep -Fx /usr/bin/bcloc
for file in licenses/blood/*; do
  cmp "$file" "$work/check/usr/share/doc/bcloc/blood/${file##*/}"
  rpm -qpl "$rpm_file" | grep -Fx "/usr/share/licenses/bcloc/blood/${file##*/}"
done
