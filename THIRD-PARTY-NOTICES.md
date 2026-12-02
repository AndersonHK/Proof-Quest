# Third-party runtime components

Original Proof Quest code, documentation, demo fixtures, and project artwork are provided under the [MIT license](LICENSE). Third-party components are governed by their upstream licenses.

The native Windows and Linux bundles include unmodified runtime components from Python, PySide6/Qt, Shiboken, and PyInstaller. Their shared libraries reside in `_internal/`, and their upstream license terms apply independently of the original application code. The bundled study material is the original Proof Quest demo.

| Component | Pinned version | Upstream source and licensing information |
|---|---|---|
| Python | Build interpreter version recorded in the release manifest | [CPython](https://github.com/python/cpython), [Python license](https://docs.python.org/3/license.html) |
| PySide6, Qt, Shiboken | 6.12.0 | [Qt for Python](https://code.qt.io/cgit/pyside/pyside-setup.git/), [Qt licensing](https://doc.qt.io/qt-6/licensing.html) |
| Qt Multimedia FFmpeg dependencies | From the PySide6 6.12.0 wheels used by each native build | [Qt FFmpeg attribution](https://doc.qt.io/qt-6/qtmultimedia-attribution-ffmpeg.html) |
| PyInstaller bootloader | 6.16.0 | [PyInstaller](https://github.com/pyinstaller/pyinstaller), GPL with its distribution exception |

The build copies available dependency license files into the bundle's `Licenses/` folder. See upstream sources for corresponding source code and attribution details. Project-owned mascot artwork and synthetic demo fixtures are original to Proof Quest. The system provides fonts and other platform libraries outside the bundle.
