# Bundles the clock with Python and Qt for Windows and macOS.
# Usage: LED_CLOCK_VERSION=1.2.3 pyinstaller packaging/pyinstaller.spec
import os
import sys

root = os.path.dirname(SPECPATH)
version = os.environ.get("LED_CLOCK_VERSION", "0.0.0")
icon = os.path.join(root, "led-clock.png")

a = Analysis([os.path.join(root, "led_clock.py")],
             datas=[(icon, "."), (os.path.join(root, "LICENSE"), ".")])
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="led-clock",
          console=False, icon=icon, upx=False)
bundle = COLLECT(exe, a.binaries, a.datas, name="led-clock", upx=False)

if sys.platform == "darwin":
    app = BUNDLE(bundle, name="LED Clock.app", icon=icon, version=version,
                 bundle_identifier="io.github.stevemeuse.led-clock",
                 info_plist={"CFBundleVersion": version,
                             "LSMinimumSystemVersion": "14.0",
                             "NSHighResolutionCapable": True})
