"""Check relative doc links, staged private paths, and release resource boundaries."""

import argparse
import lzma
import os
import re
import struct
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

from distribution import ARCHIVE_NAME, canonical_public_bytes, inspect_archive
from build_python import PYTHON_ARCHIVE, inspect_python_archive
from build_msi import MSI_NAME, inspect_msi
from linux_distribution import (
    LINUX_ARCHITECTURES,
    inspect_linux_distribution,
    linux_dist_names,
)

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--git", default="git")
    parser.add_argument("--dist", type=Path, default=ROOT / "Dist")
    parser.add_argument("--require-linux", choices=LINUX_ARCHITECTURES)
    args = parser.parse_args()
    errors = []
    for p in [
        ROOT / "README.md",
        ROOT / "AGENTS.md",
        ROOT / "THIRD-PARTY-NOTICES.md",
        ROOT / "Dist" / "README.md",
        ROOT / "Packaging" / "Python-README.md",
        *(ROOT / "Docs").rglob("*.md"),
    ]:
        for target in re.findall(r"\]\(([^)]+)\)", p.read_text(encoding="utf-8")):
            if "://" in target or target.startswith("#"):
                continue
            destination = (p.parent / target.split("#")[0]).resolve()
            if not destination.exists():
                errors.append(f"{p.relative_to(ROOT)}: missing {target}")
    result = subprocess.run(
        [args.git, "ls-files", "-z"],
        cwd=ROOT,
        capture_output=True,
        encoding="utf-8",
        errors="surrogateescape",
        check=True,
    )
    for value in result.stdout.split("\0"):
        if not value:
            continue
        parts = Path(value).parts
        if (
            any(
                x.lower() in {"datasets", "private", "local", "logs", "out", ".venv"}
                for x in parts
            )
            or Path(value).name.lower() == "proofquest.ini"
        ):
            errors.append("Private/generated path staged: " + value)
    release = args.dist / ARCHIVE_NAME
    msi = args.dist / MSI_NAME
    native_msi = os.name == "nt" and struct.calcsize("P") == 8
    if not msi.is_file():
        errors.append("Missing Windows MSI.")
    elif not native_msi:
        with msi.open("rb") as source:
            if source.read(8) != b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
                errors.append("Invalid Windows MSI compound-file header.")
    if not release.is_file():
        errors.append("Missing distributable ZIP.")
    else:
        try:
            manifest = inspect_archive(release)
            with zipfile.ZipFile(release) as archive:
                version = (ROOT / "VERSION").read_text().strip()
                if manifest["version"] != version:
                    errors.append("Windows ZIP version differs from VERSION.")
                if native_msi and msi.is_file():
                    sizes = {
                        info.filename.removeprefix("ProofQuest/"): info.file_size
                        for info in archive.infolist()
                        if not info.is_dir()
                        and info.filename != "ProofQuest/proofquest.ini"
                    }
                    receipt = inspect_msi(msi, sizes, version)
                    if manifest["version"] != receipt["version"]:
                        errors.append("Windows ZIP and MSI versions differ.")
                for notice in ("LICENSE", "THIRD-PARTY-NOTICES.md"):
                    bundled = canonical_public_bytes(
                        notice, archive.read("ProofQuest/" + notice)
                    )
                    source = canonical_public_bytes(
                        notice, (ROOT / notice).read_bytes()
                    )
                    if bundled != source:
                        errors.append(
                            "Bundled license/notice differs from source: " + notice
                        )
                for name in ("dataset.json", "questions.json"):
                    relative = f"Examples/Demo/{name}"
                    bundled = canonical_public_bytes(
                        relative, archive.read(f"ProofQuest/_internal/{relative}")
                    )
                    source = canonical_public_bytes(
                        relative, (ROOT / relative).read_bytes()
                    )
                    if bundled != source:
                        errors.append("Bundled demo differs from the original: " + name)
        except (
            OSError,
            ValueError,
            KeyError,
            RuntimeError,
            zipfile.BadZipFile,
        ) as error:
            errors.append(f"Windows packages: {error}")
    try:
        inspect_python_archive(args.dist / PYTHON_ARCHIVE, ROOT)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as error:
        errors.append(str(error))
    allowed = {ARCHIVE_NAME, MSI_NAME, PYTHON_ARCHIVE, "README.md"}
    linux_checked = []
    for architecture in LINUX_ARCHITECTURES:
        names = linux_dist_names(architecture)
        allowed.update(names)
        portable, deb = (args.dist / name for name in names)
        if args.require_linux != architecture and not (
            portable.exists() or deb.exists()
        ):
            continue
        if not (portable.is_file() and deb.is_file()):
            errors.append(f"Incomplete Linux package pair for {architecture}.")
            continue
        try:
            inspect_linux_distribution(portable, deb, ROOT, architecture)
        except (
            OSError,
            EOFError,
            ValueError,
            KeyError,
            TypeError,
            tarfile.TarError,
            lzma.LZMAError,
        ) as error:
            errors.append(f"Linux {architecture} packages: {error}")
        else:
            linux_checked.append(architecture)
    if args.dist.is_dir():
        for path in args.dist.iterdir():
            if path.name not in allowed or not path.is_file() or path.is_symlink():
                errors.append("Unexpected loose content in Dist: " + path.name)
    if errors:
        print("\n".join(errors))
        return 1
    print("Documentation, staged privacy, Windows ZIP and Python ZIP checks passed.")
    if native_msi:
        print("Windows MSI inventory and version checks passed.")
    else:
        print(
            "Windows MSI header passed. Inventory validation requires 64-bit Windows Python."
        )
    if linux_checked:
        print(
            f"Linux tar.gz and Debian package checks passed ({', '.join(linux_checked)})."
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
