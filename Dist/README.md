# Choose a Proof Quest edition

Published downloads are available through [GitHub Releases](https://github.com/AndersonHK/Proof-Quest/releases/latest), with release notes and SHA-256 checksums.

Each edition includes the app, Fable artwork, Help, and the original sample dataset. Personal course material is never included.

| File | Use it for | Requirements |
|---|---|---|
| [ProofQuest-win-x64.msi](ProofQuest-win-x64.msi) | Windows installation with a Start-menu shortcut and standard uninstall | Windows 10/11 x64; no Python installation |
| [ProofQuest-win-x64.zip](ProofQuest-win-x64.zip) | A portable Windows copy you can keep in a writable folder | Windows 10/11 x64; no Python installation |
| [ProofQuest-python.zip](ProofQuest-python.zip) | Running from Python on macOS, Linux, or Windows | 64-bit Python 3.14 and a supported PySide6 platform |
| [ProofQuest-linux-amd64.deb](ProofQuest-linux-amd64.deb) | Linux installation with an application-menu entry and standard uninstall | Ubuntu 24.04 LTS amd64 build baseline |
| [ProofQuest-linux-x86_64.tar.gz](ProofQuest-linux-x86_64.tar.gz) | A portable Linux copy you can keep in a writable folder | Ubuntu 24.04 LTS x86-64 build baseline |

See [Validation](../Docs/Validation.md) for the build and runtime checks by platform.

## Windows installer

Double-click the MSI. It installs for your Windows account under `%LOCALAPPDATA%\Programs\ProofQuest` and offers **Add a Start menu shortcut**, checked by default. It does not require an administrator installation. Launch the app from the shortcut after setup. The demo opens on first run.

Install a newer MSI to upgrade; older versions are blocked. Use Windows **Installed apps** to uninstall. Updates and uninstall preserve your `proofquest.ini`, `Logs/`, and external datasets. Uninstall removes the program files and shortcut; remove the remaining personal-data folder yourself only if you no longer need your progress. Close Proof Quest before upgrading or uninstalling.

The installer is unsigned, as is the portable executable. An MSI installation is separate from an existing portable copy and does not automatically move its settings/history.

## Windows portable ZIP

Extract the complete `ProofQuest` folder, then run `ProofQuest.exe`. Keep `_internal` beside the executable. Settings and `Logs/` live in that writable folder. For updates, preserve your existing INI and Logs instead of overwriting them with the demo settings. Repository users can run `python Scripts/install_local.py` to update the ignored local test installation safely.

## Linux Debian package

Open a terminal in the folder containing the `.deb`. Install it with `sudo apt install ./ProofQuest-linux-amd64.deb`, then open **Proof Quest** from the application menu or run `proofquest`. Install a newer `.deb` to upgrade. Close Proof Quest before updating or removing it. To remove the app, run `sudo apt remove proofquest`.

Proof Quest saves `proofquest.ini` under `$XDG_CONFIG_HOME/proofquest/` (default `~/.config/proofquest/`) and `Logs/` under `$XDG_STATE_HOME/proofquest/` (default `~/.local/state/proofquest/`). Package maintenance leaves this per-user data and external datasets in place. Existing portable or Python editions keep their own settings and history.

## Linux portable tarball

Run `tar -xzf ProofQuest-linux-x86_64.tar.gz`, then run `./ProofQuest/ProofQuest` from the extraction parent. Keep `_internal` beside the executable. The extracted folder holds `proofquest.ini` and `Logs/`. To update, close the app, extract the new release to a separate writable folder, and copy your existing INI and `Logs/`. Reselect your dataset if its relative path changed.

Both native Linux packages include Python and Qt. The desktop system provides graphics and audio libraries. The Debian package declares its required system packages for `apt`.

## Python ZIP

Extract it and follow its `README.md` to install `requirements.txt` and run `Src/app.py`. Dependency installation needs internet access. The ZIP contains source and resources and uses your Python installation.

The pinned [PySide6 6.12.0 release](https://pypi.org/project/PySide6/6.12.0/#files) supplies wheels for Windows x64 and ARM64, macOS 14+ on Intel and Apple Silicon, Linux x64 (glibc 2.34+) and Linux ARM64 (glibc 2.39+).

Use **Select new dataset** for your course material and **Help** for practice and playback instructions. Build and validation details are in the repository's [development guide](../Docs/Development.md).
