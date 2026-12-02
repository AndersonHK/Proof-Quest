import hashlib
import json
import sys
import zipfile
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Scripts"))
from build_python import build_python, inspect_python_archive, source_payload
from frozen_release import source_hashes

ROOT = Path(__file__).resolve().parents[1]


def test_python_zip_is_reproducible_and_has_only_public_sources(tmp_path):
    a = build_python(ROOT, tmp_path / "a.zip")
    b = build_python(ROOT, tmp_path / "b.zip")
    assert a.read_bytes() == b.read_bytes()
    receipt = inspect_python_archive(a, ROOT)
    assert receipt["version"] == (ROOT / "VERSION").read_text().strip()
    assert "Src/player.py" in receipt["files"]
    assert not any(
        n.endswith((".exe", ".dll", ".mp3", ".sqlite3")) for n in receipt["files"]
    )


@pytest.mark.parametrize(
    "name",
    ["ProofQuest/Private/book.txt", "../escape.py", "ProofQuest/Src/session.mp3"],
)
def test_python_zip_rejects_unapproved_content(tmp_path, name):
    archive = build_python(ROOT, tmp_path / "bad.zip")
    with zipfile.ZipFile(archive, "a") as z:
        z.writestr(name, "do not ship")
    with pytest.raises(ValueError):
        inspect_python_archive(archive)


def test_public_payload_canonicalizes_checkout_text_and_keeps_binary_bytes(tmp_path):
    root = tmp_path / "checkout"
    code = "Src/app.py"
    icon = "Assets/Fable/application.ico"
    binary = b"\x00\r\n\xff"
    files = {
        code: b"x = 1\r\n",
        icon: binary,
        "Examples/Demo/dataset.json": b"{}\r\n",
        "Examples/Demo/questions.json": b"{}\r\n",
        "Packaging/Python-README.md": b"# Run\r\n",
        "Packaging/Linux/proofquest": b"#!/bin/sh\r\n",
        "requirements.txt": b"PySide6\r\n",
        "LICENSE": b"MIT\r\n",
        "THIRD-PARTY-NOTICES.md": b"# Notices\r\n",
        "VERSION": b"1.0.0\r\n",
    }
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)

    source = source_payload(root)
    provenance = source_hashes(root)
    assert source[code] == b"x = 1\n"
    assert source["LICENSE"] == b"MIT\n"
    assert source[icon] == binary
    assert provenance[icon] == hashlib.sha256(binary).hexdigest()
    assert (
        provenance["Packaging/Linux/proofquest"]
        == hashlib.sha256(b"#!/bin/sh\n").hexdigest()
    )
    archive_path = build_python(root, tmp_path / "canonical.zip")
    with zipfile.ZipFile(archive_path) as archive:
        members = {name: archive.read(name) for name in archive.namelist()}
    member = "ProofQuest/" + code
    manifest = "ProofQuest/source-manifest.json"
    legacy = tmp_path / "legacy.zip"
    members[member] = files[code]
    with zipfile.ZipFile(legacy, "w") as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    with pytest.raises(ValueError, match="Source ZIP hash mismatch"):
        inspect_python_archive(legacy, root)

    older_manifest = json.loads(members[manifest])
    older_manifest["files"][code] = hashlib.sha256(files[code]).hexdigest()
    members[manifest] = json.dumps(older_manifest).encode()
    with zipfile.ZipFile(legacy, "w") as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    for name, data in files.items():
        if name != icon:
            (root / name).write_bytes(data.replace(b"\r\n", b"\n"))
    assert source_hashes(root) == provenance
    assert inspect_python_archive(legacy, root)["version"] == "1.0.0"
    assert (
        build_python(root, tmp_path / "other.zip").read_bytes()
        == archive_path.read_bytes()
    )
