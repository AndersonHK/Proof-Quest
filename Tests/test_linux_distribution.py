import gzip
import io
import json
import lzma
import struct
import sys
import tarfile
from pathlib import Path, PurePosixPath

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Scripts"))

from distribution import DEMO_SETTINGS
from frozen_release import MANIFEST, source_hashes
from linux_distribution import (
    DEBIAN_FILES,
    DEBIAN_ICON,
    ELF_MACHINES,
    INSTALLED_ROOT,
    LINUX_ARCHITECTURES,
    PORTABLE_ONLY,
    PORTABLE_ROOT,
    file_digest,
    inspect_linux_distribution,
    linux_dist_names,
    linux_icon_bytes,
)


def elf(machine):
    header = bytearray(64)
    header[:7] = b"\x7fELF\x02\x01\x01"
    struct.pack_into("<2HI", header, 16, 3, machine, 1)
    return bytes(header)


def tar_bytes(entries):
    output = io.BytesIO()
    directories = {
        str(parent)
        for name in entries
        for parent in PurePosixPath(name).parents
        if str(parent) not in entries
    }
    with tarfile.open(fileobj=output, mode="w") as archive:
        for name in sorted(directories - {"."}):
            info = tarfile.TarInfo(name)
            info.type = tarfile.DIRTYPE
            info.mode = 0o755
            archive.addfile(info)
        for name, (mode, content) in sorted(entries.items()):
            info = tarfile.TarInfo(name)
            info.mode = mode
            if isinstance(content, str):
                info.type = tarfile.SYMTYPE
                info.linkname = content
                archive.addfile(info)
            else:
                info.size = len(content)
                archive.addfile(info, io.BytesIO(content))
    return output.getvalue()


def ar_bytes(entries):
    output = io.BytesIO(b"!<arch>\n")
    output.seek(0, io.SEEK_END)
    for name, content in entries.items():
        output.write(
            f"{name + '/':16}{0:<12}{0:<6}{0:<6}{644:<8}{len(content):<10}`\n".encode()
        )
        output.write(content)
        if len(content) % 2:
            output.write(b"\n")
    return output.getvalue()


@pytest.fixture
def create_packages(tmp_path):
    root = tmp_path / "source"
    public = {
        "VERSION": b"1.2.3\n",
        "LICENSE": b"License",
        "THIRD-PARTY-NOTICES.md": b"# Notices",
        "Assets/Fable/application.ico": (
            ROOT / "Assets/Fable/application.ico"
        ).read_bytes(),
        "Examples/Demo/dataset.json": b'{"id":"demo"}',
        "Examples/Demo/questions.json": b"{}",
        "Docs/User-Guide.md": b"# Help",
    }
    integration = {
        "proofquest": b'#!/bin/sh\nexec /usr/lib/proofquest/ProofQuest --installed "$@"\n',
        "proofquest.desktop": b"[Desktop Entry]\nExec=proofquest\n",
        "copyright": b"License text",
    }
    for name, content in (
        public
        | {f"Packaging/Linux/{name}": content for name, content in integration.items()}
    ).items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

    def build(
        architecture="x86_64", change_portable=None, change_deb=None, control_extra=None
    ):
        machine = ELF_MACHINES[architecture]
        debian_architecture = LINUX_ARCHITECTURES[architecture]
        bundle = {
            (f"_internal/{name}" if "/" in name else name): (0o644, content)
            for name, content in public.items()
        } | {
            "ProofQuest": (0o755, elf(machine)),
            "_internal/libpython3.14.so.1.0": (0o755, elf(machine)),
            "_internal/libpython3.14.so": (0o777, "libpython3.14.so.1.0"),
            "_internal/base_library.zip": (0o644, b"synthetic runtime"),
        }
        portable = bundle | {
            "proofquest.ini": (0o644, DEMO_SETTINGS.encode()),
            "START-HERE.txt": (0o644, b"Start Proof Quest"),
        }
        if change_portable:
            portable.update(change_portable)
        if change_deb:
            bundle.update(change_deb)

        def manifest(entries):
            return (
                0o644,
                json.dumps(
                    {
                        "version": "1.2.3",
                        "architecture": architecture,
                        "debian_architecture": debian_architecture,
                        "glibc": "2.39",
                        "sources": source_hashes(root),
                        "executable_sha256": file_digest(entries["ProofQuest"][1]),
                        "files": sorted(entries),
                        "file_sha256": {
                            name: file_digest(content)
                            for name, (_, content) in entries.items()
                            if isinstance(content, bytes)
                        },
                        "symlinks": {
                            name: content
                            for name, (_, content) in entries.items()
                            if isinstance(content, str)
                        },
                    }
                ).encode(),
            )

        portable[MANIFEST] = manifest(portable)
        bundle[MANIFEST] = manifest(bundle)
        portable = {
            f"{PORTABLE_ROOT}/{name}": entry for name, entry in portable.items()
        }
        bundle = {f"{INSTALLED_ROOT}/{name}": entry for name, entry in bundle.items()}
        bundle.update(
            {
                name: (
                    0o755 if filename == "proofquest" else 0o644,
                    integration[filename],
                )
                for name, filename in DEBIAN_FILES.items()
            }
        )
        bundle[DEBIAN_ICON] = 0o644, linux_icon_bytes(root)
        control = (
            "Package: proofquest\nVersion: 1.2.3\nSection: education\nPriority: optional\n"
            f"Architecture: {debian_architecture}\nInstalled-Size: 123\n"
            "Depends: libc6 (>= 2.39)\nDescription: Synthetic fixture\n"
        ).encode()
        control_entries = {"control": (0o644, control)} | (control_extra or {})
        tar, deb = (tmp_path / name for name in linux_dist_names(architecture))
        tar.write_bytes(gzip.compress(tar_bytes(portable)))
        deb.write_bytes(
            ar_bytes(
                {
                    "debian-binary": b"2.0\n",
                    "control.tar.gz": gzip.compress(tar_bytes(control_entries)),
                    "data.tar.xz": lzma.compress(tar_bytes(bundle)),
                }
            )
        )
        return tar, deb, root

    return build


@pytest.mark.parametrize("architecture", LINUX_ARCHITECTURES)
def test_linux_audit_matches_architecture_and_checksums(create_packages, architecture):
    receipt = inspect_linux_distribution(*create_packages(architecture))
    assert receipt["architecture"] == architecture
    assert PORTABLE_ONLY <= set(receipt["files"])


def test_linux_audit_accepts_crlf_checkout_text_but_requires_the_same_public_data(
    create_packages,
):
    portable, deb, checkout = create_packages()
    for name in (
        "VERSION",
        "Packaging/Linux/proofquest",
        "Packaging/Linux/proofquest.desktop",
    ):
        path = checkout / name
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    assert inspect_linux_distribution(portable, deb, checkout)["version"] == "1.2.3"

    (checkout / "Examples/Demo/dataset.json").write_bytes(b'{"id":"changed"}\r\n')
    with pytest.raises(ValueError, match="public Linux file"):
        inspect_linux_distribution(portable, deb, checkout)


@pytest.mark.parametrize(
    ("name", "entry", "message"),
    [
        ("ProofQuest", (0o644, elf(62)), "public Linux file"),
        ("ProofQuest", (0o755, elf(183)), "Incorrect ELF architecture"),
        ("_internal/escape.so", (0o777, "../../outside"), "Unsafe distribution path"),
        (
            "_internal/escape.so",
            (0o777, "libpython3.14.so/../base_library.zip"),
            "Unsafe or dangling",
        ),
        ("_internal/escape.so", (0o777, "escape.so"), "must lead to a regular file"),
        ("_internal/../escape", (0o644, b"escape"), "Unsafe distribution path"),
        (
            "_internal/Logs/practice.sqlite3",
            (0o644, b"private"),
            "Private/generated content",
        ),
        (
            "_internal/Examples/Demo/questions.json",
            (0o644, b"private"),
            "public Linux file",
        ),
        ("proofquest.ini", (0o644, b"private"), "public Linux file"),
    ],
)
def test_linux_audit_rejects_changed_or_unsafe_portable_files(
    create_packages, name, entry, message
):
    paths = create_packages(change_portable={name: entry})
    with pytest.raises(ValueError, match=message):
        inspect_linux_distribution(*paths)


def test_linux_audit_rejects_debian_maintainer_scripts(create_packages):
    paths = create_packages(control_extra={"postinst": (0o755, b"#!/bin/sh\n")})
    with pytest.raises(ValueError, match="maintainer scripts"):
        inspect_linux_distribution(*paths)


def test_linux_audit_rejects_self_consistent_but_different_debian_payload(
    create_packages,
):
    paths = create_packages(
        change_deb={"_internal/base_library.zip": (0o644, b"changed runtime")}
    )
    with pytest.raises(ValueError, match="installed payload differs"):
        inspect_linux_distribution(*paths)
