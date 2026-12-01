"""Ordinary JSON files for the three context artifact kinds.

The caller supplies an authorized local root. Each logical artifact has one
current canonical JSON file. Batches are immutable; candidates and runs use
atomic file replacement by their single owner. File identity and content hashes
are returned only to check that referenced inputs are still current.
"""

from __future__ import annotations

import hashlib
import json
import os
import stat
import sys
import tempfile
from pathlib import Path
from typing import Any

import context_artifacts as contracts

MAX_REQUEST_BYTES = contracts.MAX_ARTIFACT_BYTES + 1024 * 1024


class StoreError(ValueError):
    """A JSON artifact operation could not be completed safely."""


def _fail(code: str) -> None:
    raise StoreError(code)


def _revision(info: os.stat_result) -> str:
    return f"file-v1-{info.st_dev:x}-{info.st_ino:x}"


def _reject_symlink_components(path: Path) -> None:
    current = Path(os.path.abspath(path))
    while True:
        try:
            info = current.lstat()
        except FileNotFoundError:
            pass
        except OSError as exc:
            raise StoreError("path_unavailable") from exc
        else:
            if stat.S_ISLNK(info.st_mode):
                _fail("symlink_path_unsupported")
        if current.parent == current:
            return
        current = current.parent


def _root_binding(root: Path) -> str:
    info = root.stat()
    material = f"context-artifact-root-v1:{info.st_dev:x}:{info.st_ino:x}".encode(
        "ascii"
    )
    return hashlib.sha256(material).hexdigest()


class DirectoryArtifactStore:
    """Read and write canonical artifacts under one explicit local root."""

    def __init__(self, root: str | os.PathLike[str]) -> None:
        value = Path(root)
        if not value.is_absolute():
            _fail("root_must_be_absolute")
        _reject_symlink_components(value)
        try:
            self.root = value.resolve(strict=True)
        except OSError as exc:
            raise StoreError("root_unavailable") from exc
        if not self.root.is_dir():
            _fail("root_must_be_directory")
        if os.name == "nt" and str(self.root).startswith("\\\\"):
            _fail("network_root_unsupported")
        self.root_binding = _root_binding(self.root)

    def _kind_dir(self, kind: str, *, create: bool = False) -> Path:
        if kind not in contracts.KINDS:
            _fail("artifact_kind_invalid")
        directory = self.root / kind
        _reject_symlink_components(directory)
        if create:
            try:
                directory.mkdir(mode=0o700, exist_ok=True)
            except OSError as exc:
                raise StoreError("kind_directory_unavailable") from exc
        try:
            info = directory.lstat()
        except FileNotFoundError:
            if create:
                _fail("kind_directory_unavailable")
            return directory
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
            _fail("kind_directory_not_regular")
        return directory

    def _ref_path(self, ref: str, *, create: bool = False) -> tuple[str, str, Path]:
        if not isinstance(ref, str) or ref.count("/") != 1:
            _fail("artifact_ref_invalid")
        kind, leaf = ref.split("/", 1)
        if not leaf.endswith(".json"):
            _fail("artifact_ref_invalid")
        identity = leaf[:-5]
        if contracts.artifact_ref(kind, identity) != ref:
            _fail("artifact_ref_invalid")
        return kind, identity, self._kind_dir(kind, create=create) / leaf

    def _read_path(
        self, path: Path, kind: str, ref: str, revision: str | None = None
    ) -> dict[str, Any]:
        _reject_symlink_components(path)
        try:
            info = path.lstat()
        except OSError as exc:
            raise StoreError("artifact_unavailable") from exc
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
            _fail("artifact_not_regular_file")
        try:
            raw = path.read_bytes()
        except OSError as exc:
            raise StoreError("artifact_unreadable") from exc
        if len(raw) > contracts.MAX_ARTIFACT_BYTES:
            _fail("artifact_content_too_large")
        try:
            artifact = contracts.parse_canonical_json(raw)
            contracts.validate_artifact(artifact, kind)
        except contracts.ContractError:
            raise
        if artifact.get("artifact_ref") != ref:
            _fail("artifact_ref_mismatch")
        current_revision = _revision(info)
        if revision is not None and revision != current_revision:
            _fail("artifact_revision_not_current")
        return {
            "kind": kind,
            "root_binding": self.root_binding,
            "artifact_ref": ref,
            "revision": current_revision,
            "sha256": hashlib.sha256(raw).hexdigest(),
            "content": raw.decode("utf-8", "strict"),
        }

    def read(self, ref: str, revision: str | None = None) -> dict[str, Any]:
        kind, _, path = self._ref_path(ref)
        return self._read_path(path, kind, ref, revision)

    def list(self, kind: str) -> dict[str, Any]:
        directory = self._kind_dir(kind)
        try:
            children = list(directory.iterdir()) if directory.exists() else []
        except OSError as exc:
            raise StoreError("kind_listing_failed") from exc
        artifacts: list[dict[str, str]] = []
        for path in sorted(children, key=lambda item: item.name):
            if path.name.startswith("."):
                continue
            if (
                path.is_symlink()
                or not path.is_file()
                or not path.name.endswith(".json")
            ):
                _fail("kind_entry_not_regular_artifact")
            ref = f"{kind}/{path.name}"
            readback = self.read(ref)
            artifacts.append(
                {
                    "artifact_ref": ref,
                    "revision": readback["revision"],
                    "sha256": readback["sha256"],
                }
            )
        return {
            "status": "complete",
            "root_binding": self.root_binding,
            "kind": kind,
            "artifacts": artifacts,
        }

    @staticmethod
    def _write_temp(directory: Path, identity: str, content: bytes) -> Path:
        descriptor, raw_path = tempfile.mkstemp(
            prefix=f".{identity}.", suffix=".tmp", dir=directory
        )
        path = Path(raw_path)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
        except OSError as exc:
            path.unlink(missing_ok=True)
            raise StoreError("artifact_write_failed") from exc
        return path

    def write(self, kind: str, artifact: Any) -> dict[str, Any]:
        if kind not in contracts.KINDS:
            _fail("artifact_kind_invalid")
        normalized = contracts.validate_artifact(artifact, kind)
        content = contracts.canonical_bytes(normalized)
        if len(content) > contracts.MAX_ARTIFACT_BYTES:
            _fail("artifact_content_too_large")
        ref = normalized["artifact_ref"]
        _, identity, path = self._ref_path(ref, create=True)
        if path.is_symlink():
            _fail("artifact_symlink_unsupported")
        directory = path.parent
        temporary = self._write_temp(directory, identity, content)
        try:
            if kind == "context-signal-batch":
                try:
                    os.link(temporary, path, follow_symlinks=False)
                    status = "stored"
                except FileExistsError:
                    existing = self._read_path(path, kind, ref)
                    if existing["content"].encode("utf-8") != content:
                        return {
                            "status": "conflict",
                            "reason": "immutable_batch_conflict",
                        }
                    status = "reused"
            else:
                try:
                    existing = self._read_path(path, kind, ref)
                except StoreError as exc:
                    if str(exc) != "artifact_unavailable":
                        raise
                    existing = None
                if (
                    existing is not None
                    and existing["content"].encode("utf-8") == content
                ):
                    return {"status": "reused", "readback": existing}
                os.replace(temporary, path)
                temporary = None
                status = "stored"
        except OSError as exc:
            raise StoreError("artifact_atomic_write_unavailable") from exc
        finally:
            if temporary is not None:
                try:
                    temporary.unlink()
                except OSError:
                    pass
        readback = self.read(ref)
        if readback["content"].encode("utf-8") != content:
            _fail("artifact_readback_mismatch")
        return {"status": status, "readback": readback}


def handle(request: Any) -> dict[str, Any]:
    if not isinstance(request, dict):
        return {"status": "blocked", "reason": "request_must_be_object"}
    try:
        root = request.get("root")
        if not isinstance(root, str) or not root:
            _fail("root_required")
        store = DirectoryArtifactStore(root)
        operation = request.get("operation")
        if operation == "write":
            result = store.write(request.get("kind"), request.get("artifact"))
            return {"root_binding": store.root_binding, **result}
        if operation == "read":
            return {
                "status": "current",
                "readback": store.read(
                    request.get("artifact_ref"), request.get("revision")
                ),
            }
        if operation == "list":
            return store.list(request.get("kind"))
        _fail("operation_invalid")
    except (StoreError, contracts.ContractError, OSError, ValueError, TypeError) as exc:
        reason = str(exc) or type(exc).__name__
        return {"status": "blocked", "reason": reason}


def _pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in items:
        if key in result:
            _fail("duplicate_json_key")
        result[key] = value
    return result


def _constant(_: str) -> Any:
    _fail("nonfinite_json_value")


def main() -> int:
    raw = sys.stdin.buffer.read(MAX_REQUEST_BYTES + 1)
    if len(raw) > MAX_REQUEST_BYTES:
        result = {"status": "blocked", "reason": "input_too_large"}
    else:
        try:
            request = json.loads(
                raw.decode("utf-8", "strict"),
                object_pairs_hook=_pairs,
                parse_constant=_constant,
            )
        except (UnicodeError, json.JSONDecodeError, RecursionError, StoreError) as exc:
            result = {
                "status": "blocked",
                "reason": f"invalid_request:{type(exc).__name__}",
            }
        else:
            result = handle(request)
    sys.stdout.write(
        json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        + "\n"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
