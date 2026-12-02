# Proof Quest

Proof Quest is a local Python desktop study app with randomized multiple-choice exams, saved practice history, and an optional audio guide with a searchable word-synchronized transcript. It loads independent datasets for any subject and number of chapters.

Fable, the violet fox, is the study companion. The interface uses violet actions, plum surfaces, and warm cream text, while green/red retain their grading meaning.

## Run

See [Distribution editions](Dist/README.md) for Windows and Linux package options and the Python edition for supported Windows, macOS, and Linux systems. Published downloads are on [GitHub Releases](https://github.com/AndersonHK/Proof-Quest/releases/latest). For a portable Windows copy, extract [ProofQuest-win-x64.zip](Dist/ProofQuest-win-x64.zip) and run `ProofQuest/ProofQuest.exe`. Keep its `_internal` folder beside the executable. Native packages include the Python runtime.

For personal use and local testing on Windows, run `python Scripts/install_local.py`, then open `Local/ProofQuest/ProofQuest.exe`. Git ignores `Local/`, and updates preserve your settings and practice history.

Click **Select new dataset** and choose its `dataset.json`. The **Help** button explains practice, grading, playback, and dataset selection. Each edition includes a small original demo. Private course datasets are external and ignored by Git.

The selected dataset, window dimensions, chapter filters, run mode, volume, playback speed, and playback position are saved in `proofquest.ini`. On Windows and in portable editions, settings and the `Logs/` history directory are beside the executable. The Linux Debian package keeps them in your XDG config and state directories. Keep portable copies in a writable folder.

The [exam timer](Docs/User-Guide.md#exam-time) counts focused-window activity and supports explicit pause/resume across tabs. Fable’s reserved space keeps the notification card stable during grading and review.

## Develop

Use Python 3.14 and the pinned build dependencies. Build the Windows packages on Windows x64 and the Linux packages on native Linux. The Python edition runs on 64-bit Python where PySide6 6.12 provides wheels.

```powershell
python -m pip install -r requirements-dev.txt
python Src\app.py
python -m pytest Tests -q
python Scripts\build.py
```

On Linux, build the portable tarball and Debian package with `python3.14 Scripts/build_linux.py` using the pinned build requirements. See [Build and validation](Docs/Development.md) for the build baseline and smoke checks. [Dataset format](Docs/Dataset-Format.md) defines the JSON contracts and includes guidance for generating material from another book.

| Directory | Purpose |
|---|---|
| `Src/` | UI, exam engine, dataset loader, settings, audio player |
| `Schemas/` | Versioned JSON schemas |
| `Examples/Demo/` | Original synthetic public dataset |
| `Tests/`, `Scripts/` | Regression tests, build and validation tools |
| `Assets/Fable/` | Approved fox artwork, animation poses, and generation prompts |
| `Docs/` | Indexed current documentation |
| `Dist/` | Public distribution packages and edition-selection README |
| `Local/ProofQuest/` | Ignored Windows personal installation and local testing runtime |
| `Datasets/`, `Private/` | Ignored private educational inputs and derived material |
| `Out/` | Ignored build intermediates, test receipts, screenshots |

See [AGENTS.md](AGENTS.md) for contributor instructions, [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) for runtime provenance, and [Validation](Docs/Validation.md) for release evidence.

## License

Proof Quest is released under the [MIT license](LICENSE), copyright © 2026 Anderson Klein. Bundled third-party components retain their own licenses; see [third-party notices](THIRD-PARTY-NOTICES.md). External datasets retain their authors’ licenses and are not included.
