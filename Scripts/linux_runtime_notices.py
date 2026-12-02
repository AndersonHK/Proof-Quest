"""Record attribution for the distro-owned shared libraries in a frozen bundle."""

import ast
import hashlib
import json
import platform
import subprocess
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote

from frozen_release import NAME


def dpkg_query(*args, check=True):
    return subprocess.run(
        ["dpkg-query", *args], capture_output=True, text=True, check=check
    ).stdout


def library_paths(path):
    canonical = path.resolve()
    paths = {path, canonical}
    if canonical.is_relative_to("/usr/lib"):
        paths.add(Path("/") / canonical.relative_to("/usr"))
    return (canonical, *sorted(paths - {canonical}))


def distro_libraries(build_stage):
    collect = build_stage / "Build" / NAME / "COLLECT-00.toc"
    (entries,) = ast.literal_eval(collect.read_text(encoding="utf-8"))
    libraries = {}
    for name, source, kind in entries:
        path = Path(source)
        if kind in {"BINARY", "EXTENSION"} and (
            path.is_relative_to("/lib") or path.is_relative_to("/usr/lib")
        ):
            libraries[name] = library_paths(path)
    if not libraries:
        return {}
    candidates = {str(path) for paths in libraries.values() for path in paths}
    owners = {}
    for line in dpkg_query(
        "--search", "--", *sorted(candidates), check=False
    ).splitlines():
        package, separator, path = line.partition(": ")
        if separator and path in candidates:
            owners[Path(path)] = package

    result = defaultdict(list)
    for name, paths in libraries.items():
        owner = next((owners[path] for path in paths if path in owners), None)
        if owner is None:
            raise RuntimeError(
                f"Could not attribute bundled system library to a Debian package: {name}"
            )
        result[owner].append(f"_internal/{name}")
    return result


def copy_copyright(package, destination, by_digest):
    name = package.partition(":")[0]
    path = Path("/usr/share/doc") / name / "copyright"
    if not path.is_file():
        raise RuntimeError(
            f"Missing installed copyright notice for bundled package: {name}"
        )
    contents = path.read_bytes()
    digest = hashlib.sha256(contents).hexdigest()
    if digest not in by_digest:
        filename = f"{name}.txt"
        (destination / filename).write_bytes(contents)
        by_digest[digest] = filename
    return by_digest[digest]


def collect_runtime_notices(build_stage, bundle):
    packages = distro_libraries(build_stage)
    if not packages:
        return
    distribution = platform.freedesktop_os_release()["ID"]
    source_url = {
        "ubuntu": "https://launchpad.net/ubuntu/+source/{package}/{version}",
        "debian": "https://sources.debian.org/src/{package}/{version}/",
    }.get(distribution)
    fields = dpkg_query(
        "--show",
        "--showformat=${binary:Package}\t${Version}\t${source:Package}\t${source:Version}\n",
        "--",
        *sorted(packages),
    )
    versions = {}
    for row in fields.splitlines():
        package, binary_version, source, source_version = row.split("\t")
        versions[package] = (binary_version, source, source_version)

    destination = bundle / "Licenses" / "System"
    destination.mkdir()
    records = []
    by_digest = {}
    for package, files in sorted(packages.items()):
        binary_version, source, source_version = versions[package]
        record = {
            "package": package,
            "version": binary_version,
            "source_package": source,
            "source_version": source_version,
            "files": sorted(files),
            "copyright": copy_copyright(package, destination, by_digest),
        }
        if source_url:
            record["source_url"] = source_url.format(
                package=quote(source, safe="+"),
                version=quote(source_version, safe="+~"),
            )
        records.append(record)
    (destination / "packages.json").write_text(
        json.dumps({"distribution": distribution, "packages": records}, indent=2)
        + "\n",
        encoding="utf-8",
    )
