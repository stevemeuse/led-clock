# Built by packaging/build.sh, which passes in "version" and "stage".
%global __os_install_post %{nil}
%global _binary_payload w9.gzdio
# Keep the name of the build machine out of the package.
%global _buildhost localhost

Name:           led-clock
Version:        %{version}
Release:        1
Summary:        Desktop clock in LED, VFD and nixie tube styles
License:        GPL-3.0-or-later
URL:            https://github.com/stevemeuse/led-clock
Group:          Amusements/Graphics
BuildArch:      noarch
AutoReqProv:    no
Requires:       python3
# Fedora and openSUSE spell the package name differently.
Requires:       (python3-pyqt6 or python3-pyqt6-base or python3-PyQt6)
# Any one of these can play the hourly time signal.
Recommends:     (pipewire-utils or pipewire-tools or pulseaudio-utils or alsa-utils)

%description
A simple desktop clock showing local system time, in a red seven-segment
LED style, blue-green vacuum fluorescent display (VFD) styles or orange
nixie tubes.

%install
cp -a %{stage}/. %{buildroot}/

%files
/usr/bin/led-clock
/usr/share/led-clock
/usr/share/applications/led-clock.desktop
/usr/share/icons/hicolor/256x256/apps/led-clock.png
%doc /usr/share/doc/led-clock
