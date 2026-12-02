"""Build a native Linux portable tarball and Debian package from public assets."""

import argparse
import math
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

from distribution import canonical_public_bytes, write_demo_settings
from frozen_release import (
    MANIFEST,
    NAME,
    build_frozen,
    file_sha256,
    release_metadata,
    write_manifest,
)
from linux_distribution import (
    LINUX_ARCHITECTURES,
    inspect_linux_distribution,
    linux_dist_names,
    linux_icon_bytes,
)
from linux_runtime_notices import collect_runtime_notices

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "proofquest"
PORTABLE_ONLY = {"proofquest.ini", "START-HERE.txt"}

DESKTOP_DEPENDENCIES = (
    "libstdc++6",
    "libgcc-s1",
    "libgl1",
    "libegl1",
    "libfontconfig1",
    "libdbus-1-3",
    "libdrm2",
    "libglib2.0-0t64 | libglib2.0-0",
    "libpulse0",
    "libwayland-client0",
    "libwayland-cursor0",
    "libwayland-egl1",
    "libx11-6",
    "libx11-xcb1",
    "libxcb1",
    "libxcb-cursor0",
    "libxkbcommon-x11-0",
)


def add_portable_files(bundle):
    write_demo_settings(bundle)
    (bundle / "START-HERE.txt").write_text(
        "PROOF QUEST\n\nExtract the entire ProofQuest folder, then run ./ProofQuest.\n"
        "Keep _internal beside the executable. The demo opens on the first run.\n"
        "Settings and progress are stored beside the app; use a writable folder.\n"
        "A 64-bit glibc Linux desktop with Qt's X11 or Wayland dependencies is required.\n",
        encoding="utf-8",
        newline="\n",
    )


def inventory(bundle):
    hashes = {}
    symlinks = {}
    for path in sorted(bundle.rglob("*")):
        name = path.relative_to(bundle).as_posix()
        if path.is_symlink():
            target = Path(os.readlink(path))
            if target.is_absolute() or not path.resolve().is_relative_to(bundle):
                raise ValueError(f"Bundle symlink escapes its folder: {name}")
            if not path.is_file():
                raise ValueError(f"Bundle symlink must resolve to a file: {name}")
            symlinks[name] = target.as_posix()
        elif path.is_file():
            hashes[name] = file_sha256(path)
        elif not path.is_dir():
            raise ValueError(f"Unexpected bundle member: {name}")
    return {
        "files": sorted(hashes.keys() | symlinks.keys()),
        "file_sha256": hashes,
        "symlinks": symlinks,
    }


def normalized_member(member):
    member.uid = member.gid = 0
    member.uname = member.gname = "root"
    mode = member.mode
    if member.isfile():
        member.mode = 0o755 if mode & stat.S_IXUSR else 0o644
    elif member.isdir():
        member.mode = 0o755
    return member


def write_tar(bundle, destination):
    with tarfile.open(
        destination, "w:gz", compresslevel=9, dereference=False
    ) as archive:
        archive.add(bundle, arcname=NAME, filter=normalized_member)


def write_deb(root, bundle, staging, destination, manifest):
    payload = staging / "usr" / "lib" / PACKAGE
    payload.parent.mkdir(parents=True)
    shutil.copytree(
        bundle,
        payload,
        symlinks=True,
        ignore=lambda folder, names: PORTABLE_ONLY if Path(folder) == bundle else (),
    )
    write_manifest(payload, manifest)
    (payload / MANIFEST).chmod(0o644)

    resources = root / "Packaging" / "Linux"
    for source, relative, mode in (
        ("proofquest", "usr/bin/proofquest", 0o755),
        ("proofquest.desktop", "usr/share/applications/proofquest.desktop", 0o644),
        ("copyright", "usr/share/doc/proofquest/copyright", 0o644),
    ):
        target = staging / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        source_path = resources / source
        target.write_bytes(
            canonical_public_bytes(
                source_path.relative_to(root).as_posix(), source_path.read_bytes()
            )
        )
        target.chmod(mode)
    icon = staging / "usr/share/icons/hicolor/256x256/apps/proofquest.png"
    icon.parent.mkdir(parents=True)
    icon.write_bytes(linux_icon_bytes(root))
    icon.chmod(0o644)

    for path in staging.rglob("*"):
        if path.is_dir() and not path.is_symlink():
            path.chmod(0o755)
    staging.chmod(0o755)
    debian = staging / "DEBIAN"
    debian.mkdir()
    debian.chmod(0o755)
    dependencies = ", ".join((f"libc6 (>= {manifest['glibc']})", *DESKTOP_DEPENDENCIES))
    size = math.ceil(
        sum(
            path.stat().st_size
            for path in staging.rglob("*")
            if path.is_file() and not path.is_symlink()
        )
        / 1024
    )
    control = debian / "control"
    control.write_text(
        f"Package: {PACKAGE}\n"
        f"Version: {manifest['version']}\n"
        "Section: education\n"
        "Priority: optional\n"
        f"Architecture: {manifest['debian_architecture']}\n"
        "Maintainer: Anderson Klein <AndersonHK@users.noreply.github.com>\n"
        f"Installed-Size: {size}\n"
        f"Depends: {dependencies}\n"
        "Homepage: https://github.com/AndersonHK/Proof-Quest\n"
        "Description: Desktop quiz and study application\n"
        " Practice randomized exams, review saved results, and listen to audio\n"
        " guides with searchable transcripts. Includes an original sample dataset.\n",
        encoding="utf-8",
        newline="\n",
    )
    control.chmod(0o644)
    subprocess.run(
        [
            "dpkg-deb",
            "--build",
            "--root-owner-group",
            "-Zxz",
            "--threads-max=2",
            str(staging),
            str(destination),
        ],
        check=True,
    )


def build_linux(root, work, output):
    architecture = platform.machine()
    if sys.platform != "linux" or architecture not in LINUX_ARCHITECTURES:
        raise RuntimeError("Build on native 64-bit x86 or ARM Linux.")
    if shutil.which("dpkg-deb") is None:
        raise RuntimeError("Install dpkg-deb before building the Linux editions.")
    glibc = os.confstr("CS_GNU_LIBC_VERSION")
    if not glibc or not glibc.startswith("glibc "):
        raise RuntimeError("A glibc-based Linux build host is required.")
    version = (root / "VERSION").read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise ValueError("VERSION must have three numeric parts.")
    tar_name, deb_name = linux_dist_names(architecture)
    work.mkdir(parents=True, exist_ok=True)
    output.mkdir(parents=True, exist_ok=True)
    with (
        tempfile.TemporaryDirectory(
            prefix="proofquest-build-", dir=work
        ) as build_stage,
        tempfile.TemporaryDirectory(
            prefix=".proofquest-dist-", dir=output
        ) as dist_stage,
    ):
        stage = Path(build_stage)
        bundle = build_frozen(root, stage)
        collect_runtime_notices(stage, bundle)
        bundle.joinpath(NAME).chmod(0o755)
        for path in bundle.rglob("*"):
            if path.is_file() and not path.is_symlink():
                with path.open("rb") as stream:
                    executable = (
                        stream.read(4) == b"\x7fELF"
                        and path.stat().st_mode & stat.S_IXUSR
                    )
                path.chmod(0o755 if executable else 0o644)
        manifest = release_metadata(root, bundle, NAME, f"Linux {architecture}")
        manifest.update(
            architecture=architecture,
            debian_architecture=LINUX_ARCHITECTURES[architecture],
            glibc=glibc.removeprefix("glibc "),
        )
        installed = manifest | inventory(bundle)
        add_portable_files(bundle)
        write_manifest(bundle, manifest | inventory(bundle))
        tar_path, deb_path = (Path(dist_stage) / name for name in (tar_name, deb_name))
        write_tar(bundle, tar_path)
        write_deb(root, bundle, stage / "Debian", deb_path, installed)
        inspect_linux_distribution(tar_path, deb_path, root, architecture)
        for artifact in (tar_path, deb_path):
            artifact.replace(output / artifact.name)
    return output / tar_name, output / deb_name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--work-dir", type=Path, default=ROOT / "Out" / f"Linux-{platform.machine()}"
    )
    parser.add_argument("--output-dir", type=Path, default=ROOT / "Dist")
    args = parser.parse_args()
    for result in build_linux(ROOT, args.work_dir.resolve(), args.output_dir.resolve()):
        print("Built distributable:", result)


if __name__ == "__main__":
    main()
