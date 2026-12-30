# LED Clock

A simple desktop clock for Linux: glowing digits on a black background, showing your local system time. Choose from five styles: red seven-segment LED, blue-green VFD (vacuum fluorescent display) segments, VFD dot matrix with square or round dots, or orange nixie tubes.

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

Nixie tubes:

![The clock in orange nixie tube style](screenshots/nixie.png)

Fullscreen:

![The clock filling a whole screen](screenshots/fullscreen.png)

## Install

Download the package for your system from the [latest release](https://github.com/stevemeuse/led-clock/releases/latest), then install it from the folder you downloaded it to. PyQt6 is installed automatically.

**Debian, Ubuntu, Linux Mint:**

```sh
sudo apt install ./led-clock_*_all.deb
```

**Fedora:**

```sh
sudo dnf install ./led-clock-*.noarch.rpm
```

**openSUSE:**

```sh
sudo zypper install --allow-unsigned-rpm ./led-clock-*.noarch.rpm
```

Then open **LED Clock** from your applications menu, or run `led-clock`.

### From source

You need Python 3 and PyQt6 (`python3-pyqt6` on Debian, Ubuntu, Mint and Fedora).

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
| Next style (red LED, VFD segments, VFD dot matrix, round dot matrix, nixie tubes) | `V` |
| VFD and nixie glow: off, low, medium or high | `G` |
| Hourly time signal on or off | `H` |
| Title bar on or off | `B` |
| Always on top | `A` |
| Quit | `Q` |

The right-click menu has all of these too. With the title bar off, drag anywhere on the clock to move it.

In 12-hour mode, the dot at the lower right lights up for PM.

The hourly time signal is off by default. It copies the Canadian shortwave time station CHU, which signed off in 2026: a short tick on each of the last nine seconds of the hour, then a one-second 1000 Hz tone that starts on the hour. To hear it at any time, choose **Play time signal now** from the right-click menu. It needs `pw-play`, `paplay` or `aplay`, and most desktops already have at least one.

Your window size, position and settings are remembered between launches.

## Tested on

The Cinnamon desktop on X11. Other desktops and Wayland are untested.

## Building the packages

```sh
packaging/build.sh 1.0.0
```

This needs `dpkg-deb` and `rpmbuild`, and puts both packages in `dist/`.

## License

Copyright (C) 2026 stevemeuse. Licensed under the [GNU General Public License v3.0](LICENSE) or later.
