# LED Clock

A simple desktop clock for Linux: glowing digits on a black background, showing your local system time. Choose from four styles: red seven-segment LED, blue-green VFD (vacuum fluorescent display) segments, or VFD dot matrix with square or round dots.

![24-hour time with seconds](screenshots/24-hour-seconds.png)

## Screenshots

| | With seconds | Without seconds |
|---|---|---|
| **24-hour** | ![24-hour time with seconds](screenshots/24-hour-seconds.png) | ![24-hour time without seconds](screenshots/24-hour.png) |
| **12-hour** | ![12-hour time with seconds and the PM dot lit](screenshots/12-hour-seconds.png) | ![12-hour time without seconds and the PM dot lit](screenshots/12-hour.png) |

VFD segments:

![The clock in blue-green VFD segment style](screenshots/vfd.png)

VFD dot matrix:

![The clock in blue-green VFD dot matrix style](screenshots/vfd-dots.png)

VFD dot matrix, round:

![The clock in blue-green VFD dot matrix style with round dots](screenshots/vfd-round.png)

Fullscreen:

![The clock filling a whole screen](screenshots/fullscreen.png)

## Install

You need Python 3 and PyQt6. On Debian, Ubuntu or Linux Mint:

```sh
sudo apt install python3-pyqt6
```

Then:

```sh
git clone https://github.com/stevemeuse/led-clock.git
cd led-clock
./install.sh
```

This adds **LED Clock** to your applications menu. The menu entry points to this folder, so run `./install.sh` again if you move it. To remove the entry, run `./install.sh --uninstall`.

You can also run it directly with `python3 led_clock.py`.

## Controls

| Action | How |
|---|---|
| Resize | `+` / `-`, up / down arrows, scroll wheel, or drag the window edge |
| Fullscreen | `F`, `F11` or double-click; `Esc` exits |
| Show or hide seconds | `S` |
| 12-hour or 24-hour time | `T` |
| Next style (red LED, VFD segments, VFD dot matrix, round dot matrix) | `V` |
| VFD glow: off, low, medium or high | `G` |
| Title bar on or off | `B` |
| Always on top | `A` |
| Quit | `Q` |

The right-click menu has all of these too. With the title bar off, drag anywhere on the clock to move it.

In 12-hour mode, the dot at the lower right lights up for PM.

Your size and settings are remembered between launches.

## Tested on

The Cinnamon desktop on X11. Other desktops and Wayland are untested.

## License

Copyright (C) 2026 stevemeuse. Licensed under the [GNU General Public License v3.0](LICENSE) or later.
