#!/bin/sh
# Adds LED Clock to your applications menu (current user only).
# Run with --uninstall to remove it.
set -e
here=$(cd "$(dirname "$0")" && pwd)
apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
entry="$apps/led-clock.desktop"

if [ "$1" = "--uninstall" ]; then
    rm -f "$entry"
    echo "Removed $entry"
    exit 0
fi

if ! /usr/bin/python3 -c 'import PyQt6.QtWidgets' 2>/dev/null; then
    echo "PyQt6 is missing. On Debian, Ubuntu or Mint: sudo apt install python3-pyqt6" >&2
    exit 1
fi

mkdir -p "$apps"
cat > "$entry" <<END
[Desktop Entry]
Type=Application
Name=LED Clock
Comment=Red seven-segment clock
Exec=/usr/bin/python3 "$here/led_clock.py"
Icon=$here/led-clock.png
Terminal=false
Categories=Utility;Clock;
Keywords=time;led;clock;
StartupWMClass=led_clock.py
END
echo "Added LED Clock to your applications menu. Keep this folder where it is."
