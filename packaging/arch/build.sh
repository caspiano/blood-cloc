#!/usr/bin/env bash
# Run in archlinux:base-devel with the release archives mounted at /dist.
set -euo pipefail
version=$1
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]

useradd -m builder
cd /home/builder
cp /dist/bcloc-"$version"-linux-*.tar.gz .

# Use the current build's archives instead of the last published release.
checksum() {
    sha256sum "bcloc-$version-linux-$1.tar.gz" | cut -d' ' -f1
}
sed -e "s/^pkgver=.*/pkgver=$version/" \
    -e "s/^sha256sums_x86_64=.*/sha256sums_x86_64=('$(checksum x86_64)')/" \
    -e "s/^sha256sums_aarch64=.*/sha256sums_aarch64=('$(checksum arm64)')/" \
    /arch/PKGBUILD > PKGBUILD

for arch in x86_64 aarch64; do
    # Both packages contain prebuilt executables. Only makepkg's target changes.
    sed "s/^CARCH=.*/CARCH=$arch/" /etc/makepkg.conf > makepkg.conf
    runuser -u builder -- makepkg --config "$PWD/makepkg.conf" --cleanbuild --noconfirm
    package="bcloc-bin-$version-1-$arch.pkg.tar.zst"
    test "$(pacman -Qp "$package")" = "bcloc-bin $version-1"
    bsdtar -xOf "$package" usr/bin/bcloc | cmp src/bcloc -
    for file in src/LICENSE src/licenses/blood/*; do
        file=${file#src/}
        bsdtar -xOf "$package" "usr/share/licenses/bcloc-bin/${file#licenses/}" | cmp "src/$file" -
    done
    cp "$package" /dist/
done
