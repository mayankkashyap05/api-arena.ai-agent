"""Verify portable archive allowlist properties and every manifest checksum."""
import argparse
import hashlib
import json
from pathlib import PurePosixPath
import zipfile


def verify(path):
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None, "corrupt ZIP member"
        names = archive.namelist()
        assert len(names) == len(set(names)), "duplicate ZIP members"
        for name in names:
            parts = PurePosixPath(name).parts
            assert not name.startswith(("/", "\\")) and ".." not in parts and "\\" not in name
            assert not set(parts) & {"arena-account-bridge", "node_modules", ".venv", "state", ".git"}
            assert not name.endswith((".log", ".jsonl")), "runtime record included"
        listed = set()
        for line in archive.read("SHA256SUMS").decode().splitlines():
            digest, name = line.split("  ", 1)
            assert name not in listed, "duplicate manifest entry"
            listed.add(name)
            assert hashlib.sha256(archive.read(name)).hexdigest() == digest, name
        assert listed == set(names) - {"SHA256SUMS"}, "unmanifested files"
        assert "fixtures/local_api/local-fixture.spec.template.json" in listed
        assert "src/gateway/upstream/owned_worker.py" in listed
        assert "reports/phase9/CODEX_HANDOVER.md" in listed
        metadata = json.loads(archive.read("RELEASE_METADATA.json"))
        assert metadata["arena_upstream"] == "ARENA_UPSTREAM_BLOCKED"
        assert metadata["bridge_included"] is False
    print(f"Verified {len(names)} archive entries; bridge/runtime records excluded")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    verify(parser.parse_args().archive)
