"""Inspect public Linux packages without extracting or executing their contents."""

import argparse
import gzip
import hashlib
import io
import json
import lzma
import posixpath
import re
import struct
import tarfile
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from distribution import DEMO_SETTINGS, canonical_public_bytes, safe_relative
from frozen_release import MANIFEST, RELEASE_FILES, public_resources, source_hashes

ROOT = Path(__file__).resolve().parents[1]
LINUX_ARCHITECTURES = {"x86_64": "amd64", "aarch64": "arm64"}
ELF_MACHINES = {"x86_64": 62, "aarch64": 183}
PORTABLE_ROOT = "ProofQuest"
INSTALLED_ROOT = "usr/lib/proofquest"
PORTABLE_ONLY = {"proofquest.ini", "START-HERE.txt"}
DEBIAN_FILES = {
    "usr/bin/proofquest": "proofquest",
    "usr/share/applications/proofquest.desktop": "proofquest.desktop",
    "usr/share/doc/proofquest/copyright": "copyright",
}
DEBIAN_ICON = "usr/share/icons/hicolor/256x256/apps/proofquest.png"
PRIVATE_PARTS = {"datasets", "private", "local", "logs", "out", ".venv", "__pycache__"}
PRIVATE_SUFFIXES = {".db", ".log", ".mp3", ".wav", ".docx", ".pdf"}
PUBLIC_FOLDERS = {"Assets", "Examples", "Docs", "Schemas"}


def linux_dist_names(architecture):
    debian = LINUX_ARCHITECTURES[architecture]
    return f"ProofQuest-linux-{architecture}.tar.gz", f"ProofQuest-linux-{debian}.deb"


def linux_icon_bytes(root):
    """Use the original 256-pixel PNG frame from the public application icon."""
    icon = (Path(root) / "Assets/Fable/application.ico").read_bytes()
    reserved, kind, count = struct.unpack_from("<3H", icon)
    if reserved or kind != 1:
        raise ValueError("Invalid public application ICO.")
    for index in range(count):
        width, height, _, _, _, _, size, offset = struct.unpack_from(
            "<4B2H2I", icon, 6 + 16 * index
        )
        if width == height == 0:
            png = icon[offset : offset + size]
            if (
                len(png) == size
                and png.startswith(b"\x89PNG\r\n\x1a\n")
                and png[12:24] == b"IHDR" + struct.pack(">2I", 256, 256)
            ):
                return png
    raise ValueError("Application ICO is missing its 256-pixel PNG frame.")


@dataclass(frozen=True)
class Member:
    kind: str
    mode: int
    digest: str = ""
    target: str = ""
    machine: int | None = None


def tar_name(raw):
    name = raw.removeprefix("./").rstrip("/")
    if name in {"", "."} and raw in {".", "./"}:
        return "."
    path = safe_relative(name)
    if str(path) != name or any(ord(char) < 32 for char in name):
        raise ValueError(f"Unsafe archive member: {raw!r}")
    return name


def require_public_name(name):
    path = PurePosixPath(name)
    if (
        PRIVATE_PARTS.intersection(part.lower() for part in path.parts)
        or path.suffix.lower() in PRIVATE_SUFFIXES
        or ".sqlite" in path.name.lower()
        or (path.name.lower().startswith("proofquest.ini") and name != "proofquest.ini")
    ):
        raise ValueError(f"Private/generated content in Linux bundle: {name}")


def elf_machine(header, name):
    if not header.startswith(b"\x7fELF"):
        return None
    if len(header) < 64 or header[4:7] != b"\x02\x01\x01":
        raise ValueError(f"Expected 64-bit little-endian ELF: {name}")
    kind, machine, version = struct.unpack_from("<2HI", header, 16)
    if kind not in {2, 3} or version != 1:
        raise ValueError(f"Invalid executable or shared ELF: {name}")
    return machine


def read_tar(stream, capture, require_owner=False):
    entries, contents = {}, {}
    with tarfile.open(fileobj=stream, mode="r|") as archive:
        for info in archive:
            name = tar_name(info.name)
            if name in entries:
                raise ValueError(f"Duplicate archive member: {name}")
            if require_owner and (info.uid or info.gid):
                raise ValueError(f"Linux archive member must be owned by root: {name}")
            if info.pax_headers.keys() - {
                "path",
                "linkpath",
                "mtime",
                "atime",
                "ctime",
            }:
                raise ValueError(f"Unexpected extended archive metadata: {name}")
            if info.isdir() or info.isfile():
                allowed_modes = {0o755} if info.isdir() else {0o644, 0o755}
                if info.mode not in allowed_modes:
                    raise ValueError(
                        f"Unexpected archive mode for {name}: {info.mode:o}"
                    )
            if info.isdir():
                member = Member("directory", info.mode)
            elif info.issym():
                if info.mode != 0o777:
                    raise ValueError(f"Unexpected symlink mode: {name}")
                member = Member("symlink", info.mode, target=info.linkname)
            elif info.isfile() and not info.issparse():
                with archive.extractfile(info) as source:
                    header = source.read(64)
                    digest = hashlib.sha256(header)
                    if name in capture:
                        if info.size > 2 * 1024 * 1024:
                            raise ValueError(f"Unexpected metadata size: {name}")
                        tail = source.read()
                        contents[name] = header + tail
                        digest.update(tail)
                    else:
                        while block := source.read(1024 * 1024):
                            digest.update(block)
                member = Member(
                    "file",
                    info.mode,
                    digest.hexdigest(),
                    machine=elf_machine(header, name),
                )
            else:
                raise ValueError(f"Unexpected archive member type: {name}")
            entries[name] = member
    # Read to the compression footer to validate the compressed stream as well.
    while stream.read(1024 * 1024):
        pass
    for name in entries:
        for parent in PurePosixPath(name).parents:
            entry = entries.get(str(parent))
            if entry and entry.kind != "directory":
                raise ValueError(f"Archive member has a non-directory parent: {name}")
    return entries, contents


class ArMember(io.RawIOBase):
    """Expose one Debian ar member without reading its whole payload into memory."""

    def __init__(self, source, size):
        self.source = source
        self.remaining = size

    def readable(self):
        return True

    def readinto(self, destination):
        length = min(len(destination), self.remaining)
        if not length:
            return 0
        read = self.source.readinto(memoryview(destination)[:length])
        if not read:
            raise ValueError("Truncated Debian ar member.")
        self.remaining -= read
        return read


def read_ar_member(source):
    header = source.read(60)
    if len(header) != 60 or header[58:] != b"`\n":
        raise ValueError("Invalid Debian ar member header.")
    name = header[:16].decode("ascii").strip().removesuffix("/")
    size = int(header[48:58])
    if size < 0:
        raise ValueError("Invalid Debian ar member size.")
    return name, size, io.BufferedReader(ArMember(source, size))


def read_deb(path):
    with Path(path).open("rb") as source:
        if source.read(8) != b"!<arch>\n":
            raise ValueError("Invalid Debian ar archive.")
        name, size, stream = read_ar_member(source)
        with stream:
            if name != "debian-binary" or size != 4 or stream.read() != b"2.0\n":
                raise ValueError("Unsupported Debian archive format.")
        for expected, capture in (
            ("control.tar", {"control"}),
            ("data.tar", {f"{INSTALLED_ROOT}/{MANIFEST}"}),
        ):
            name, size, stream = read_ar_member(source)
            with stream:
                if name == expected + ".xz":
                    compressed = lzma.LZMAFile(stream)
                elif name == expected + ".gz":
                    compressed = gzip.GzipFile(fileobj=stream)
                else:
                    raise ValueError(f"Unexpected Debian ar member: {name}")
                with compressed:
                    entries, contents = read_tar(
                        compressed, capture, require_owner=True
                    )
            if size % 2 and source.read(1) != b"\n":
                raise ValueError("Invalid Debian ar padding.")
            if expected == "control.tar":
                control_files = {name for name in entries if name != "."}
                if control_files != {"control"} or "control" not in contents:
                    raise ValueError(
                        "Unexpected Debian control files or maintainer scripts."
                    )
                control = contents["control"].decode("utf-8")
        if source.read(1):
            raise ValueError("Unexpected extra Debian ar members.")
    return control, entries, contents


def bundle_entries(entries, prefix):
    if entries.get(prefix, Member("", 0)).kind != "directory":
        raise ValueError(f"Missing Linux bundle directory: {prefix}")
    return {
        name.removeprefix(prefix + "/"): member
        for name, member in entries.items()
        if name.startswith(prefix + "/")
    }


def verify_symlinks(entries):
    links = {}
    for name, member in entries.items():
        if member.kind != "symlink":
            continue
        parent = posixpath.dirname(name) or "."
        target = posixpath.normpath(posixpath.join(parent, member.target))
        if (
            target == "."
            or tar_name(target) != target
            or target not in entries
            or posixpath.relpath(target, parent) != member.target
        ):
            raise ValueError(f"Unsafe or dangling bundle symlink: {name}")
        links[name] = target
    for name in links:
        seen = set()
        target = name
        while target in links and target not in seen:
            seen.add(target)
            target = links[target]
        if target in seen or entries[target].kind != "file":
            raise ValueError(f"Bundle symlink must lead to a regular file: {name}")


def file_digest(data):
    return hashlib.sha256(data).hexdigest()


def require_file(entries, name, digest=None, mode=None):
    member = entries.get(name)
    if (
        member is None
        or member.kind != "file"
        or (digest is not None and member.digest != digest)
        or (mode is not None and member.mode != mode)
    ):
        raise ValueError(f"Missing or different public Linux file: {name}")
    return member


def verify_bundle(entries, manifest, root, architecture, portable):
    for name, member in entries.items():
        require_public_name(name)
        if member.machine is not None and member.machine != ELF_MACHINES[architecture]:
            raise ValueError(f"Incorrect ELF architecture: {name}")
        if (
            member.kind == "file"
            and re.search(r"\.so(?:\.\d+)*$", name)
            and member.machine is None
        ):
            raise ValueError(f"Linux shared library must be an ELF: {name}")
        if PurePosixPath(name).parts[0] not in {
            "ProofQuest",
            *RELEASE_FILES,
            "Licenses",
            "_internal",
            MANIFEST,
            *(PORTABLE_ONLY if portable else ()),
        }:
            raise ValueError(f"Unexpected Linux bundle content: {name}")
    verify_symlinks(entries)
    executable = require_file(entries, "ProofQuest", mode=0o755)
    if executable.machine != ELF_MACHINES[architecture]:
        raise ValueError("Linux launcher must be an ELF for the selected architecture.")
    if not any(
        re.fullmatch(r"_internal/libpython3\.\d+\.so(?:\.\d+)*", name)
        and member.machine == ELF_MACHINES[architecture]
        for name, member in entries.items()
    ):
        raise ValueError("Missing bundled Linux Python runtime.")
    require_file(entries, "_internal/base_library.zip")
    expected = {
        f"_internal/{name}": path for name, path in public_resources(root).items()
    }
    for name, member in entries.items():
        parts = PurePosixPath(name).parts
        if (
            len(parts) >= 2
            and parts[0] == "_internal"
            and parts[1] in PUBLIC_FOLDERS
            and member.kind != "directory"
            and name not in expected
        ):
            raise ValueError(f"Unexpected public resource: {name}")
    expected.update({name: root / name for name in RELEASE_FILES})
    for name, path in expected.items():
        data = canonical_public_bytes(
            path.relative_to(root).as_posix(), path.read_bytes()
        )
        require_file(entries, name, file_digest(data), mode=0o644)
    if portable:
        require_file(
            entries, "proofquest.ini", file_digest(DEMO_SETTINGS.encode()), 0o644
        )
        require_file(entries, "START-HERE.txt", mode=0o644)
    if (
        manifest["version"] != (root / "VERSION").read_text().strip()
        or manifest["architecture"] != architecture
        or manifest["debian_architecture"] != LINUX_ARCHITECTURES[architecture]
        or not re.fullmatch(r"\d+\.\d+(?:\.\d+)?", manifest["glibc"])
    ):
        raise ValueError("Linux manifest version, architecture or glibc mismatch.")
    if manifest["sources"] != source_hashes(root):
        raise ValueError("Linux manifest differs from current public source hashes.")
    files = {
        name: member.digest
        for name, member in entries.items()
        if member.kind == "file" and name != MANIFEST
    }
    symlinks = {
        name: member.target
        for name, member in entries.items()
        if member.kind == "symlink"
    }
    if (
        manifest["files"] != sorted(files.keys() | symlinks.keys())
        or manifest["file_sha256"] != files
        or manifest["symlinks"] != symlinks
        or manifest["executable_sha256"] != executable.digest
    ):
        raise ValueError("Linux bundle inventory or hashes differ from the manifest.")


def verify_debian_extras(entries, control, root, manifest):
    outside = {
        name: member
        for name, member in entries.items()
        if name != INSTALLED_ROOT and not name.startswith(INSTALLED_ROOT + "/")
    }
    integration_files = {*DEBIAN_FILES, DEBIAN_ICON}
    expected_directories = {
        str(parent)
        for name in {*integration_files, INSTALLED_ROOT}
        for parent in PurePosixPath(name).parents
    }
    if {
        name for name, member in outside.items() if member.kind != "directory"
    } != integration_files or outside.keys() - (
        expected_directories | integration_files
    ):
        raise ValueError("Unexpected Debian install paths.")
    for destination, filename in DEBIAN_FILES.items():
        source = f"Packaging/Linux/{filename}"
        data = canonical_public_bytes(source, (root / source).read_bytes())
        mode = 0o755 if destination == "usr/bin/proofquest" else 0o644
        require_file(outside, destination, file_digest(data), mode)
    require_file(outside, DEBIAN_ICON, file_digest(linux_icon_bytes(root)), 0o644)
    fields = {}
    for line in control.splitlines():
        if line.startswith((" ", "\t")):
            continue
        name, separator, value = line.partition(":")
        if not separator or name in fields:
            raise ValueError("Malformed Debian control fields.")
        fields[name] = value.strip()
    if (
        fields.get("Package") != "proofquest"
        or fields.get("Version") != manifest["version"]
        or fields.get("Architecture") != manifest["debian_architecture"]
        or fields.get("Section") != "education"
        or fields.get("Priority") != "optional"
        or f"libc6 (>= {manifest['glibc']})"
        not in fields.get("Depends", "").split(", ")
        or not re.fullmatch(r"[1-9]\d*", fields.get("Installed-Size", ""))
    ):
        raise ValueError("Debian package identity or dependency metadata mismatch.")


def inspect_linux_distribution(tar_path, deb_path, root=ROOT, architecture=None):
    """Check both Linux release packages and return their shared build manifest."""
    root = Path(root).resolve()
    if architecture is None:
        architecture = next(
            (
                name
                for name in LINUX_ARCHITECTURES
                if linux_dist_names(name)[0] == Path(tar_path).name
            ),
            None,
        )
    if architecture not in LINUX_ARCHITECTURES:
        raise ValueError("Specify a supported Linux distribution architecture.")
    with gzip.open(tar_path, "rb") as stream:
        tar_entries, tar_contents = read_tar(
            stream, {f"{PORTABLE_ROOT}/{MANIFEST}"}, require_owner=True
        )
    if any(
        name != PORTABLE_ROOT and not name.startswith(PORTABLE_ROOT + "/")
        for name in tar_entries
    ):
        raise ValueError("Portable archive must contain only one ProofQuest directory.")
    control, deb_entries, deb_contents = read_deb(deb_path)
    portable = bundle_entries(tar_entries, PORTABLE_ROOT)
    installed = bundle_entries(deb_entries, INSTALLED_ROOT)
    tar_manifest = json.loads(tar_contents[f"{PORTABLE_ROOT}/{MANIFEST}"])
    deb_manifest = json.loads(deb_contents[f"{INSTALLED_ROOT}/{MANIFEST}"])
    verify_bundle(portable, tar_manifest, root, architecture, portable=True)
    verify_bundle(installed, deb_manifest, root, architecture, portable=False)
    excluded = {MANIFEST, *PORTABLE_ONLY}
    if {name: member for name, member in portable.items() if name not in excluded} != {
        name: member for name, member in installed.items() if name != MANIFEST
    } or {
        name: value
        for name, value in tar_manifest.items()
        if name not in {"files", "file_sha256"}
    } != {
        name: value
        for name, value in deb_manifest.items()
        if name not in {"files", "file_sha256"}
    }:
        raise ValueError(
            "Debian installed payload differs from the portable Linux bundle."
        )
    verify_debian_extras(deb_entries, control, root, tar_manifest)
    return tar_manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tar", type=Path)
    parser.add_argument("deb", type=Path)
    parser.add_argument("--architecture", choices=LINUX_ARCHITECTURES)
    arguments = parser.parse_args()
    try:
        receipt = inspect_linux_distribution(
            arguments.tar, arguments.deb, architecture=arguments.architecture
        )
    except (
        OSError,
        EOFError,
        ValueError,
        KeyError,
        TypeError,
        tarfile.TarError,
        lzma.LZMAError,
    ) as error:
        parser.exit(1, f"{error}\n")
    print(
        f"Linux package checks passed ({receipt['version']}, {receipt['architecture']})."
    )
