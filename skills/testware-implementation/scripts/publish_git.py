"""Conditional Git publish for isolated testware changes.

The candidate must have the inspected expected HEAD as its single parent.
The push uses an explicit expected-ref lease and therefore cannot resurrect
discarded commits after an intervening remote rewind. Each permitted update
is a fast-forward relative to the exact expected HEAD. Never retry a failed
push without reading and re-reviewing the remote branch.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any

HEX_SHA = re.compile(r"^[a-f0-9]{40}$")
REMOTE = re.compile(r"^[A-Za-z0-9_.-]+$")


DEFAULT_BRANCH_NAMES = ("main", "master")


class PublishError(ValueError):
    pass


def _normalize_branch(name: str) -> str:
    value = name
    while value.startswith("refs/heads/"):
        value = value[len("refs/heads/") :]
    return value.rstrip("/").casefold()


def _verify_remote_endpoint(repo: Path, remote: str) -> None:
    # A remote may advertise a separate push URL. Require one identical,
    # fully-expanded fetch and push endpoint before using the remote name for
    # preflight, publication, and readback.
    fetch_output = _git_bytes(repo, "remote", "get-url", "--all", remote)
    push_output = _git_bytes(repo, "remote", "get-url", "--push", "--all", remote)
    try:
        fetch_urls = fetch_output.decode("utf-8", "strict").splitlines()
        push_urls = push_output.decode("utf-8", "strict").splitlines()
    except UnicodeDecodeError as exc:
        raise PublishError("remote_endpoint_invalid") from exc
    if (
        len(fetch_urls) != 1
        or len(push_urls) != 1
        or not fetch_urls[0]
        or fetch_urls[0] != fetch_urls[0].strip()
        or fetch_urls != push_urls
    ):
        raise PublishError("remote_endpoint_mismatch")


def _remote_default_branch(repo: Path, remote: str) -> str:
    _verify_remote_endpoint(repo, remote)
    output = _git_bytes(repo, "ls-remote", "--symref", remote, "HEAD")
    symrefs: list[str] = []
    head_objects: list[str] = []
    for line in output.decode("utf-8", "strict").splitlines():
        fields = line.split("\t")
        if len(fields) != 2 or fields[1] != "HEAD":
            raise PublishError("remote_default_branch_invalid")
        value = fields[0]
        if value.startswith("ref: "):
            ref = value[len("ref: ") :]
            prefix = "refs/heads/"
            if not ref.startswith(prefix):
                raise PublishError("remote_default_branch_invalid")
            branch = ref[len(prefix) :]
            if not branch:
                raise PublishError("remote_default_branch_invalid")
            try:
                _git(repo, "check-ref-format", "--branch", branch)
            except PublishError as exc:
                raise PublishError("remote_default_branch_invalid") from exc
            symrefs.append(branch)
        else:
            if not HEX_SHA.fullmatch(value):
                raise PublishError("remote_default_branch_invalid")
            head_objects.append(value)
    if len(symrefs) != 1 or len(head_objects) != 1:
        raise PublishError("remote_default_branch_unavailable")
    return symrefs[0]


def _git_bytes(repo: Path, *args: str) -> bytes:
    process = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        check=False,
        timeout=30,
    )
    if process.returncode:
        raise PublishError("git_" + args[0] + "_failed")
    return process.stdout


def _git(repo: Path, *args: str) -> str:
    return _git_bytes(repo, *args).decode("utf-8", "strict").strip()


def _changed_paths(repo: Path, base: str, candidate: str) -> list[str]:
    # --name-only without -z C-quotes non-ASCII, tabs and newlines.
    raw = _git_bytes(repo, "diff", "-z", "--name-only", "--no-renames", base, candidate)
    if not raw or not raw.endswith(b"\x00"):
        raise PublishError("invalid_diff_paths")
    return [item.decode("utf-8", "strict") for item in raw[:-1].split(b"\x00")]


def _remote_head(repo: Path, remote: str, branch: str) -> str:
    lines = _git(
        repo, "ls-remote", "--heads", remote, "refs/heads/" + branch
    ).splitlines()
    if len(lines) != 1:
        raise PublishError("remote_branch_unavailable")
    sha, ref = lines[0].split("\t", 1)
    if ref != "refs/heads/" + branch or not HEX_SHA.fullmatch(sha):
        raise PublishError("remote_head_invalid")
    return sha


def publish(
    *,
    repo_path: Path,
    remote: str,
    branch: str,
    expected_head: str,
    candidate: str,
    allowed_prefixes: list[str],
    prior_content_hashes: dict[str, str | None],
) -> dict[str, Any]:
    repo = repo_path.resolve(strict=True)
    if not repo.is_dir() or not REMOTE.fullmatch(remote):
        raise PublishError("invalid_repo_or_remote")
    if not HEX_SHA.fullmatch(expected_head) or not HEX_SHA.fullmatch(candidate):
        raise PublishError("invalid_commit")
    _git(repo, "check-ref-format", "--branch", branch)
    protected = {_normalize_branch(name) for name in DEFAULT_BRANCH_NAMES}
    protected.add(_normalize_branch(_remote_default_branch(repo, remote)))
    if _normalize_branch(branch) in protected:
        raise PublishError("protected_or_default_branch_refused")
    if not allowed_prefixes or not isinstance(prior_content_hashes, dict):
        raise PublishError("missing_write_scope")
    if _git(repo, "status", "--porcelain", "--untracked-files=all"):
        raise PublishError("dirty_candidate_workspace")
    parents = _git(repo, "rev-list", "--parents", "-n", "1", candidate).split()
    if parents != [candidate, expected_head]:
        raise PublishError("candidate_not_based_on_expected_head")
    paths = _changed_paths(repo, expected_head, candidate)
    if not paths or len(paths) != len(set(paths)):
        raise PublishError("empty_or_duplicate_diff")
    if set(paths) != set(prior_content_hashes):
        raise PublishError("incomplete_changed_paths")
    for path in paths:
        if "\\" in path or any(p in {"", ".", ".."} for p in path.split("/")):
            raise PublishError("unsafe_changed_path")
        if not any(
            path == prefix or path.startswith(prefix + "/")
            for prefix in allowed_prefixes
            if prefix and not prefix.startswith("/") and ".." not in prefix.split("/")
        ):
            raise PublishError("path_out_of_scope")
        new_entry = _git(repo, "ls-tree", candidate, "--", path)
        old_entry = _git(repo, "ls-tree", expected_head, "--", path)
        if new_entry and not (
            new_entry.startswith("100644 blob ") or new_entry.startswith("100755 blob ")
        ):
            raise PublishError("non_regular_file_in_diff")
        if old_entry and not (
            old_entry.startswith("100644 blob ") or old_entry.startswith("100755 blob ")
        ):
            raise PublishError("non_regular_file_in_base")
        if not old_entry and not new_entry:
            raise PublishError("missing_diff_file")
        process = subprocess.run(
            ["git", "-C", str(repo), "show", expected_head + ":" + path],
            capture_output=True,
            check=False,
            timeout=30,
        )
        old = (
            "sha256:" + hashlib.sha256(process.stdout).hexdigest()
            if process.returncode == 0
            else None
        )
        if old != prior_content_hashes[path]:
            raise PublishError("changed_base_snapshot")
    if _remote_head(repo, remote, branch) != expected_head:
        raise PublishError("remote_branch_changed")
    # An ordinary non-forced push checks only fast-forward ancestry and can
    # accidentally restore a branch rewound after the preflight read. The
    # expected-ref lease atomically rejects that ABA/rewind race. The candidate
    # is already verified to be a direct child of expected_head, so successful
    # updates cannot rewrite or discard any commit at the expected ref.
    target_ref = "refs/heads/" + branch
    process = subprocess.run(
        [
            "git",
            "-C",
            str(repo),
            "push",
            "--force-with-lease=" + target_ref + ":" + expected_head,
            remote,
            candidate + ":" + target_ref,
        ],
        capture_output=True,
        check=False,
        timeout=60,
    )
    if process.returncode:
        raise PublishError("push_rejected_or_response_unknown_verify_remote")
    if _remote_head(repo, remote, branch) != candidate:
        raise PublishError("push_readback_mismatch")
    _git(repo, "fetch", "--no-tags", remote, "refs/heads/" + branch)
    if _git(repo, "rev-parse", "FETCH_HEAD") != candidate:
        raise PublishError("fetched_readback_mismatch")
    for path in paths:
        local_entry = _git(repo, "ls-tree", candidate, "--", path)
        remote_entry = _git(repo, "ls-tree", "FETCH_HEAD", "--", path)
        if local_entry != remote_entry:
            # Empty entries attest to a reviewed deletion.
            raise PublishError("published_blob_mismatch")
    return {
        "state": "published_and_readback_verified",
        "remote": remote,
        "branch": branch,
        "commit_sha": candidate,
        "changed_paths": paths,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Conditional Git publish of reviewed testware"
    )
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--publish", action="store_true")
    args = parser.parse_args()
    if not args.publish:
        parser.error("explicit --publish is required")
    try:
        data = json.loads(args.plan.read_text(encoding="utf-8"))
        result = publish(
            repo_path=Path(data["repo_path"]),
            remote=data["remote"],
            branch=data["branch"],
            expected_head=data["expected_head"],
            candidate=data["candidate"],
            allowed_prefixes=data["allowed_prefixes"],
            prior_content_hashes=data["prior_content_hashes"],
        )
        print(json.dumps(result, ensure_ascii=False))
        return 0
    except (
        PublishError,
        OSError,
        ValueError,
        KeyError,
        subprocess.TimeoutExpired,
    ) as err:
        print(
            json.dumps(
                {
                    "state": "not_attested",
                    "reason": str(err)
                    if isinstance(err, PublishError)
                    else type(err).__name__,
                },
                ensure_ascii=False,
            )
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
