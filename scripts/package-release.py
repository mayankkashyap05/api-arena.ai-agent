"""Build a portable gateway ZIP and an external SHA-256 sidecar."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ROOT_FILES = (".gitignore", "LICENSE", "Makefile", "README.md", "requirements.txt",
              "config/example-config.env", "reports/phase9/CODEX_HANDOVER.md")
SOURCE_DIRS = ("docs", "fixtures", "handover", "scripts", "src", "tests", "windows")
SOURCE_SUFFIXES = {".md", ".ps1", ".py", ".sh"}
APPROVED_DATA = {"fixtures/local_api/local-fixture.spec.template.json"}


def package_files():
    files = [ROOT / name for name in ROOT_FILES]
    for name in SOURCE_DIRS:
        files.extend(
            path for path in (ROOT / name).rglob("*")
            if path.is_file() and not path.is_symlink()
            and (path.suffix in SOURCE_SUFFIXES or path.relative_to(ROOT).as_posix() in APPROVED_DATA)
            and not any(part.startswith(".") for part in path.relative_to(ROOT).parts)
        )
    return sorted(files)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    output = parser.parse_args().output
    if output.suffix.lower() != ".zip":
        parser.error("output must end in .zip")
    sidecar = output.with_name(output.name + ".sha256")
    if output.exists() or sidecar.exists():
        parser.error("output archive and sidecar must not already exist")

    checksums = []
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in package_files():
            name = path.relative_to(ROOT).as_posix()
            content = path.read_bytes()
            checksums.append(f"{hashlib.sha256(content).hexdigest()}  {name}\n")
            archive.writestr(name, content)
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip())
        metadata = json.dumps({"source_revision": revision, "working_tree_modified": dirty,
                               "arena_upstream": "ARENA_UPSTREAM_BLOCKED",
                               "runtime_dependencies": [], "bridge_included": False, "upstream_profiles": ["mock", "lab", "worker", "none"],
                               "owned_worker_is_reasoning": False}, indent=2).encode()
        archive.writestr("RELEASE_METADATA.json", metadata)
        checksums.append(f"{hashlib.sha256(metadata).hexdigest()}  RELEASE_METADATA.json\n")
        archive.writestr("SHA256SUMS", "".join(checksums))
    with output.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    with sidecar.open("x", encoding="utf-8", newline="\n") as f:
        f.write(f"{digest}  {output.name}\n")


if __name__ == "__main__":
    main()
