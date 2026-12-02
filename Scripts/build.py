"""Build the native public distributions for the current operating system."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build_windows():
    from build_msi import from_archive, msi_api
    from build_python import build_python
    from distribution import ARCHIVE_NAME, create_archive, write_demo_settings
    from frozen_release import build_frozen, release_metadata, write_manifest

    # Fail before changing release artifacts if the installer toolchain is missing.
    msi_api()
    release = build_frozen(
        ROOT, ROOT / "Out", windows_icon=ROOT / "Assets" / "Fable" / "application.ico"
    )
    write_demo_settings(release)
    (release / "START-HERE.txt").write_text(
        "PROOF QUEST\n\nExtract this entire folder, then run ProofQuest.exe.\n"
        "No Python installation is required. Keep _internal beside the EXE.\n"
        "The sample demo is selected automatically. Use Help or Select new dataset.\n"
        "Settings and progress are stored beside the EXE; use a writable folder.\n",
        encoding="utf-8",
        newline="\n",
    )
    manifest = release_metadata(ROOT, release, "ProofQuest.exe", "Windows x64")
    manifest["files"] = sorted(
        path.relative_to(release).as_posix()
        for path in release.rglob("*")
        if path.is_file()
    )
    write_manifest(release, manifest)
    destination = create_archive(release, ROOT / "Dist" / ARCHIVE_NAME)
    print("Built distributable:", destination)
    print("Built installer:", from_archive(destination))
    print("Built Python edition:", build_python(ROOT))


def main():
    if sys.platform == "win32":
        build_windows()
    elif sys.platform == "linux":
        from build_linux import main as linux_main

        linux_main()
    else:
        raise SystemExit("Native builds are supported on Windows x64 and Linux.")


if __name__ == "__main__":
    main()
