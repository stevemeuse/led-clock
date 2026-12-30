#!/bin/sh
# Builds the .deb and .rpm packages into dist/.
# Usage: packaging/build.sh VERSION
# Needs: dpkg-deb and rpmbuild (on Debian, Ubuntu or Mint: sudo apt install rpm)
set -eu
umask 022
version=${1:?usage: packaging/build.sh VERSION}
root=$(cd "$(dirname "$0")/.." && pwd)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
stage="$work/stage"
share="$stage/usr/share"

# Files common to both packages
install -d "$stage/usr/bin"
install -Dm755 "$root/led_clock.py" "$share/led-clock/led_clock.py"
# Always use the system Python, which is where the PyQt6 dependency lives.
sed -i '1s|.*|#!/usr/bin/python3|' "$share/led-clock/led_clock.py"
install -Dm644 "$root/led-clock.png" "$share/led-clock/led-clock.png"
install -Dm644 "$root/led-clock.png" "$share/icons/hicolor/256x256/apps/led-clock.png"
install -Dm644 "$root/packaging/led-clock.desktop" "$share/applications/led-clock.desktop"
install -Dm644 "$root/README.md" "$share/doc/led-clock/README.md"
ln -s ../share/led-clock/led_clock.py "$stage/usr/bin/led-clock"
mkdir -p "$root/dist"

# RPM
cp -a "$stage" "$work/rpmstage"
install -m644 "$root/LICENSE" "$work/rpmstage/usr/share/doc/led-clock/LICENSE"
rpmbuild -bb --quiet \
    --define "_topdir $work/rpm" --define "_rpmdir $root/dist" \
    --define "_rpmfilename led-clock-$version-1.noarch.rpm" \
    --define "version $version" --define "stage $work/rpmstage" \
    "$root/packaging/led-clock.spec"

# Debian package
cat > "$share/doc/led-clock/copyright" <<END
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: led-clock
Source: https://github.com/stevemeuse/led-clock

Files: *
Copyright: 2026 stevemeuse
License: GPL-3.0-or-later
 On Debian systems, the full text of the GNU General Public License
 version 3 can be found in /usr/share/common-licenses/GPL-3.
END
install -d "$stage/DEBIAN"
cat > "$stage/DEBIAN/control" <<END
Package: led-clock
Version: $version
Section: utils
Priority: optional
Architecture: all
Depends: python3, python3-pyqt6
Recommends: pipewire-bin | pulseaudio-utils | alsa-utils
Installed-Size: $(du -sk "$stage/usr" | cut -f1)
Maintainer: stevemeuse <18747184+stevemeuse@users.noreply.github.com>
Homepage: https://github.com/stevemeuse/led-clock
Description: Desktop clock in LED, VFD and nixie tube styles
 A simple desktop clock showing local system time, in a red seven-segment
 LED style, blue-green vacuum fluorescent display (VFD) styles or orange
 nixie tubes.
END
dpkg-deb --root-owner-group -Zxz --build "$stage" "$root/dist/led-clock_${version}_all.deb"
ls -l "$root/dist"
