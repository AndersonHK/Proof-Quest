"""Shared PyInstaller staging and release provenance for native editions."""

import hashlib
import importlib.metadata
import json
import platform
import shutil
import subprocess
import sys
import sysconfig
from pathlib import Path

from distribution import canonical_public_bytes

NAME = "ProofQuest"
MANIFEST = "release-manifest.json"
PYINSTALLER_VERSION = "6.16.0"
RESOURCE_FOLDERS = {
    "Assets/Fable": {".png", ".ico", ".txt", ".json", ".ttf", ".otf"},
    "Docs": {".md"},
    "Schemas": {".json"},
}
DEMO_FILES = ("Examples/Demo/dataset.json", "Examples/Demo/questions.json")
RELEASE_FILES = ("LICENSE", "THIRD-PARTY-NOTICES.md", "VERSION")


def public_resources(root):
    """Return paths of the original project resources required by the app."""
    root = Path(root).resolve()
    paths = [root / name for name in DEMO_FILES]
    for folder, extensions in RESOURCE_FOLDERS.items():
        for path in sorted((root / folder).rglob("*")):
            if path.is_symlink() or (path.is_file() and path.suffix not in extensions):
                raise ValueError(
                    f"Unexpected public resource: {path.relative_to(root)}"
                )
            if path.is_file():
                paths.append(path)
    for path in paths:
        if not path.is_file() or path.is_symlink() or path.resolve() != path:
            raise ValueError(f"Invalid public resource: {path.relative_to(root)}")
    return {path.relative_to(root).as_posix(): path for path in paths}


def additional_licenses(root):
    folder = root / "ThirdParty" / "Licenses"
    if folder.is_dir() and folder.resolve() != folder:
        raise ValueError("ThirdParty/Licenses must be a local project directory.")
    for path in sorted(folder.rglob("*")):
        if path.is_symlink() or (path.is_file() and path.suffix not in {".txt", ".md"}):
            raise ValueError(f"Unexpected project license: {path.relative_to(root)}")
        if path.is_file():
            yield path.relative_to(folder), path


def build_frozen(root, out, *, windows_icon=None):
    version = importlib.metadata.version("pyinstaller")
    if version != PYINSTALLER_VERSION:
        raise RuntimeError(
            f"Use pinned PyInstaller {PYINSTALLER_VERSION} from requirements-dev.txt."
        )
    resources = public_resources(root)
    out.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--noupx",
        "--name",
        NAME,
        "--distpath",
        str(out / "Package"),
        "--workpath",
        str(out / "Build"),
        "--specpath",
        str(out),
        "--paths",
        str(root / "Src"),
    ]
    if windows_icon is not None:
        command += ["--windowed", "--icon", str(windows_icon)]
    command.append(str(root / "Src" / "app.py"))
    subprocess.run(command, cwd=root, check=True)
    release = out / "Package" / NAME
    for name, source in resources.items():
        target = release / "_internal" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(canonical_public_bytes(name, source.read_bytes()))
    collect_notices(root, release)
    return release


def collect_notices(root, release):
    licenses = release / "Licenses"
    licenses.mkdir(exist_ok=True)
    for dependency in (
        "PySide6",
        "PySide6-Essentials",
        "PySide6-Addons",
        "shiboken6",
        "pyinstaller",
    ):
        distribution = importlib.metadata.distribution(dependency)
        for relative in distribution.files or []:
            name = Path(relative).name
            if Path(relative).suffix.lower() in {".txt", ".md", ""} and any(
                word in name.lower() for word in ("license", "copying", "notice")
            ):
                source = Path(distribution.locate_file(relative))
                if source.is_file():
                    dest = licenses / dependency
                    dest.mkdir(exist_ok=True)
                    shutil.copy2(source, dest / name)

    stdlib = Path(sysconfig.get_path("stdlib"))
    python_minor = f"{sys.version_info.major}.{sys.version_info.minor}"
    for path in (
        Path(sys.base_prefix) / "LICENSE.txt",
        stdlib / "LICENSE.txt",
        Path("/usr/share/doc") / f"libpython{python_minor}-stdlib" / "copyright",
    ):
        if path.is_file():
            shutil.copy2(path, licenses / "Python-LICENSE.txt")
            break

    for name in RELEASE_FILES:
        (release / name).write_bytes(
            canonical_public_bytes(name, (root / name).read_bytes())
        )
    for name, path in additional_licenses(root):
        target = licenses / "Additional" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(canonical_public_bytes(name.as_posix(), path.read_bytes()))
    for path in licenses.rglob("*.txt"):
        lines = path.read_text(encoding="utf-8").splitlines()
        normalized = "\n".join(line.rstrip() for line in lines).rstrip() + "\n"
        path.write_bytes(normalized.encode("utf-8"))


def source_hashes(root):
    root = Path(root).resolve()
    sources = public_resources(root)
    for folder in ("Src", "Scripts"):
        for path in (root / folder).rglob("*.py"):
            if path.is_file() and not path.is_symlink():
                sources[path.relative_to(root).as_posix()] = path
    for _, path in additional_licenses(root):
        sources[path.relative_to(root).as_posix()] = path
    for name in (
        *RELEASE_FILES,
        "requirements.txt",
        "requirements-dev.txt",
        "Packaging/Python-README.md",
        "Packaging/Linux/proofquest",
        "Packaging/Linux/proofquest.desktop",
        "Packaging/Linux/copyright",
    ):
        path = root / name
        if path.is_file() and not path.is_symlink():
            sources[name] = path
    return {
        name: hashlib.sha256(
            canonical_public_bytes(name, path.read_bytes())
        ).hexdigest()
        for name, path in sorted(sources.items())
    }


def file_sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def release_metadata(root, release, executable, system):
    return {
        "version": (root / "VERSION").read_text(encoding="utf-8").strip(),
        "python": platform.python_version(),
        "platform": system,
        "pyside6": importlib.metadata.version("PySide6"),
        "pyinstaller": importlib.metadata.version("pyinstaller"),
        "sources": source_hashes(root),
        "executable_sha256": file_sha256(release / executable),
        "bundled_dataset": "Original synthetic demo only; no private course content.",
    }


def write_manifest(release, manifest):
    (release / MANIFEST).write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
