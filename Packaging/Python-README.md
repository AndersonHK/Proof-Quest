# Proof Quest — Python edition

Extract this entire folder into a writable location. This edition includes the Python source, Fable artwork, Help, schemas and original demonstration dataset. It does not include Python, Qt binaries, or private course material.

Use **64-bit Python 3.14** and the pinned PySide6 dependency. PySide6 6.12.0 supplies wheels for Windows x64 and ARM64, macOS 14+ on Intel and Apple Silicon, Linux x64 (glibc 2.34+), and Linux ARM64 (glibc 2.39+). A desktop graphical session and audio output are needed for those features. See the [official release files](https://pypi.org/project/PySide6/6.12.0/#files).

## macOS or Linux

Open a terminal in this extracted folder:

```sh
python3.14 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python Src/app.py
```

On Linux, your distribution may require its Python venv package and Qt/X11/Wayland system libraries. Dependency installation needs internet access. See the repository's [validation record](https://github.com/AndersonHK/Proof-Quest/blob/main/Docs/Validation.md) for platform coverage.

## Windows

```powershell
python -m pip install -r requirements.txt
python Src\app.py
```

Run these commands with Python 3.14. An existing compatible virtual environment also works.

## Using and updating the app

The original demo opens first. Use **Select new dataset** to choose another dataset's `dataset.json`; **Help** explains the app. Audio is optional and supplied by each dataset. Settings are saved in `proofquest.ini` in this folder, with practice history under `Logs/`.

To update, close the app, extract the new edition into a new folder, and copy your existing `proofquest.ini` and `Logs/` there. Keep external datasets in a stable location; reselect a dataset if its relative path no longer resolves. Do not overwrite your existing settings with the demo INI.

Project source and development/build instructions: [Proof Quest on GitHub](https://github.com/AndersonHK/Proof-Quest). Proof Quest is MIT licensed; see `LICENSE` and `THIRD-PARTY-NOTICES.md`. Dependencies retain their own licenses.
