"""Native Git fast-forward publication and conflict rejection tests."""

from __future__ import annotations

import hashlib
import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
SPEC = importlib.util.spec_from_file_location(
    "publish_git", ROOT / "skills/testware-implementation/scripts/publish_git.py"
)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def git(repo: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


class GitPublishTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        self.remote = root / "remote.git"
        subprocess.run(["git", "init", "--bare", "-q", str(self.remote)], check=True)
        self.a = root / "writer-a"
        subprocess.run(
            ["git", "clone", "-q", str(self.remote), str(self.a)], check=True
        )
        git(self.a, "config", "user.name", "QA fixture")
        git(self.a, "config", "user.email", "qa@example.invalid")
        (self.a / "tests").mkdir()
        (self.a / "tests" / "case.txt").write_text("old\n", encoding="utf-8")
        (self.a / "tests" / "other.txt").write_text("old\n", encoding="utf-8")
        git(self.a, "add", "tests")
        git(self.a, "commit", "-qm", "base")
        git(self.a, "branch", "-M", "fixture")
        git(self.a, "push", "-q", "origin", "fixture")
        self.base = git(self.a, "rev-parse", "HEAD")
        git(self.a, "push", "-q", "origin", self.base + ":refs/heads/trunk")
        git(self.remote, "symbolic-ref", "HEAD", "refs/heads/trunk")
        self.b = root / "writer-b"
        subprocess.run(
            ["git", "clone", "-q", "-b", "fixture", str(self.remote), str(self.b)],
            check=True,
        )
        git(self.b, "config", "user.name", "QA fixture")
        git(self.b, "config", "user.email", "qa@example.invalid")

    def _candidate(self, repo: Path, file: str, value: str) -> tuple[str, str]:
        path = repo / file
        original = path.read_bytes()
        digest = "sha256:" + hashlib.sha256(original).hexdigest()
        path.write_text(value, encoding="utf-8")
        git(repo, "add", file)
        git(repo, "commit", "-qm", "candidate")
        return git(repo, "rev-parse", "HEAD"), digest

    def _publish(self, repo: Path, base: str, candidate: str, file: str, digest: str):
        return MODULE.publish(
            repo_path=repo,
            remote="origin",
            branch="fixture",
            expected_head=base,
            candidate=candidate,
            allowed_prefixes=["tests"],
            prior_content_hashes={file: digest},
        )

    def _mock_git_boundary(
        self,
        candidate: str,
        *,
        fetch_url: str,
        push_url: str,
        branch_oid: str | None = None,
        branch_ref: str = "refs/heads/fixture",
        default_oid: str | None = None,
    ):
        calls = []
        state = {
            "branch_oid": branch_oid or self.base,
            "pushed": False,
            "fetched": False,
        }
        default_oid = default_oid or self.base

        def completed(args, *, stdout=b"", returncode=0, stderr=b""):
            return subprocess.CompletedProcess(args, returncode, stdout, stderr)

        def run(args, **_kwargs):
            command = args[3:]
            calls.append(command)
            if command[:2] == ["remote", "get-url"]:
                url = push_url if "--push" in command else fetch_url
                return completed(args, stdout=(url + "\n").encode("utf-8"))
            if command[0] == "ls-remote" and "--symref" in command:
                output = f"ref: refs/heads/trunk\tHEAD\n{default_oid}\tHEAD\n"
                return completed(args, stdout=output.encode("ascii"))
            if command[0] == "ls-remote":
                return completed(
                    args,
                    stdout=f"{state['branch_oid']}\t{branch_ref}\n".encode("ascii"),
                )
            if command[0] == "push":
                state["pushed"] = True
                state["branch_oid"] = candidate
                return completed(args)
            if command[0] == "fetch":
                state["fetched"] = True
                return completed(args)
            if command[0] == "check-ref-format":
                return completed(args)
            if command[0] == "status":
                return completed(args)
            if command[0] == "rev-list":
                return completed(
                    args, stdout=f"{candidate} {self.base}\n".encode("ascii")
                )
            if command[0] == "diff":
                return completed(args, stdout=b"tests/case.txt\x00")
            if command[0] == "ls-tree":
                revision = command[1]
                blob = "b" * 40 if revision in {candidate, "FETCH_HEAD"} else "a" * 40
                return completed(
                    args,
                    stdout=f"100644 blob {blob}\ttests/case.txt\n".encode("ascii"),
                )
            if command[0] == "show":
                return completed(args, stdout=b"old\n")
            if command[0] == "rev-parse" and command[1] == "FETCH_HEAD":
                return completed(args, stdout=f"{candidate}\n".encode("ascii"))
            raise AssertionError(f"unexpected mocked git command: {command!r}")

        return run, calls, state

    def test_mocked_publish_uses_one_verified_endpoint_ref_and_oid(self):
        candidate, digest = self._candidate(self.a, "tests/case.txt", "new\n")
        endpoint = "https://publisher:secret-token@example.invalid/repo.git"
        fake_run, calls, state = self._mock_git_boundary(
            candidate, fetch_url=endpoint, push_url=endpoint
        )

        with mock.patch.object(MODULE.subprocess, "run", side_effect=fake_run):
            result = self._publish(
                self.a, self.base, candidate, "tests/case.txt", digest
            )

        self.assertEqual(result["state"], "published_and_readback_verified")
        self.assertEqual(result["remote"], "origin")
        self.assertNotIn("secret-token", repr(result))
        self.assertTrue(state["pushed"])
        self.assertTrue(state["fetched"])
        self.assertEqual(
            [command for command in calls if command[:2] == ["remote", "get-url"]],
            [
                ["remote", "get-url", "--all", "origin"],
                ["remote", "get-url", "--push", "--all", "origin"],
            ],
        )
        remote_commands = [
            command for command in calls if command[0] in {"ls-remote", "push", "fetch"}
        ]
        for command in remote_commands:
            remote_index = 2
            self.assertEqual(command[remote_index], "origin")
        push = next(command for command in remote_commands if command[0] == "push")
        fetch = next(command for command in remote_commands if command[0] == "fetch")
        self.assertEqual(push[1], f"--force-with-lease=refs/heads/fixture:{self.base}")
        self.assertEqual(push[-1], f"{candidate}:refs/heads/fixture")
        self.assertEqual(fetch[-1], "refs/heads/fixture")
        target_reads = [
            command
            for command in remote_commands
            if command[0] == "ls-remote" and "--heads" in command
        ]
        self.assertEqual(
            [command[-1] for command in target_reads],
            ["refs/heads/fixture", "refs/heads/fixture"],
        )
        self.assertEqual(
            [command[0] for command in remote_commands],
            ["ls-remote", "ls-remote", "push", "ls-remote", "fetch"],
        )

    def test_mismatched_fetch_and_push_endpoints_fail_before_push_without_leaking(self):
        candidate, digest = self._candidate(self.a, "tests/case.txt", "new\n")
        fetch_url = "https://publisher:secret-token@example.invalid/read.git"
        push_url = "https://publisher:secret-token@example.invalid/write.git"
        fake_run, calls, state = self._mock_git_boundary(
            candidate, fetch_url=fetch_url, push_url=push_url
        )

        with mock.patch.object(MODULE.subprocess, "run", side_effect=fake_run):
            with self.assertRaisesRegex(
                MODULE.PublishError, "remote_endpoint_mismatch"
            ) as caught:
                self._publish(self.a, self.base, candidate, "tests/case.txt", digest)

        self.assertNotIn("secret-token", str(caught.exception))
        self.assertNotIn("example.invalid", str(caught.exception))
        self.assertFalse(state["pushed"])
        self.assertFalse(any(command[0] == "push" for command in calls))
        self.assertFalse(any(command[0] == "ls-remote" for command in calls))

    def test_ref_and_oid_mismatches_fail_before_push(self):
        candidate, digest = self._candidate(self.a, "tests/case.txt", "new\n")
        endpoint = "https://publisher@example.invalid/repo.git"
        cases = (
            ("remote_branch_changed", {"branch_oid": "e" * 40}),
            ("remote_head_invalid", {"branch_ref": "refs/heads/other"}),
            ("remote_default_branch_invalid", {"default_oid": "a" * 39}),
        )
        for expected_error, options in cases:
            with self.subTest(expected_error=expected_error):
                fake_run, calls, state = self._mock_git_boundary(
                    candidate,
                    fetch_url=endpoint,
                    push_url=endpoint,
                    **options,
                )
                with mock.patch.object(MODULE.subprocess, "run", side_effect=fake_run):
                    with self.assertRaisesRegex(MODULE.PublishError, expected_error):
                        self._publish(
                            self.a,
                            self.base,
                            candidate,
                            "tests/case.txt",
                            digest,
                        )
                self.assertFalse(state["pushed"])
                self.assertFalse(any(command[0] == "push" for command in calls))

    def test_first_writer_succeeds_and_stale_second_writer_is_rejected(self):
        first, digest = self._candidate(self.a, "tests/case.txt", "first\n")
        second, second_digest = self._candidate(self.b, "tests/case.txt", "second\n")
        published = self._publish(self.a, self.base, first, "tests/case.txt", digest)
        self.assertEqual(published["state"], "published_and_readback_verified")
        with self.assertRaisesRegex(MODULE.PublishError, "remote_branch_changed"):
            self._publish(self.b, self.base, second, "tests/case.txt", second_digest)
        git(self.b, "fetch", "-q", "origin", "fixture")
        self.assertEqual(git(self.b, "rev-parse", "FETCH_HEAD"), first)
        self.assertEqual(git(self.b, "show", "FETCH_HEAD:tests/case.txt"), "first")

    def test_independent_path_can_rebase_to_new_head_and_publish(self):
        first, digest = self._candidate(self.a, "tests/case.txt", "first\n")
        self._publish(self.a, self.base, first, "tests/case.txt", digest)
        git(self.b, "pull", "-q", "--ff-only", "origin", "fixture")
        second, other_digest = self._candidate(self.b, "tests/other.txt", "second\n")
        result = self._publish(self.b, first, second, "tests/other.txt", other_digest)
        self.assertEqual(result["commit_sha"], second)
        self.assertEqual(git(self.b, "show", "HEAD:tests/case.txt"), "first")

    def test_unapproved_file_change_is_rejected_before_push(self):
        candidate, digest = self._candidate(self.a, "tests/case.txt", "test change")
        with self.assertRaisesRegex(MODULE.PublishError, "path_out_of_scope"):
            MODULE.publish(
                repo_path=self.a,
                remote="origin",
                branch="fixture",
                expected_head=self.base,
                candidate=candidate,
                allowed_prefixes=["docs"],
                prior_content_hashes={"tests/case.txt": digest},
            )
        self.assertEqual(
            git(self.a, "ls-remote", "--heads", "origin", "refs/heads/fixture").split()[
                0
            ],
            self.base,
        )

    def test_unicode_path_with_core_quote_path_enabled(self):
        git(self.a, "config", "core.quotePath", "true")
        path = "tests/価格.test.ts"
        (self.a / path).write_text("new\n", encoding="utf-8")
        git(self.a, "add", path)
        git(self.a, "commit", "-qm", "unicode path")
        commit = git(self.a, "rev-parse", "HEAD")
        result = self._publish(self.a, self.base, commit, path, None)
        self.assertEqual(result["commit_sha"], commit)
        git(self.b, "fetch", "-q", "origin", "fixture")
        self.assertEqual(git(self.b, "show", "FETCH_HEAD:" + path), "new")

    def test_reviewed_deletion_is_published_and_read_back(self):
        path = "tests/other.txt"
        digest = "sha256:" + hashlib.sha256((self.a / path).read_bytes()).hexdigest()
        (self.a / path).unlink()
        git(self.a, "add", path)
        git(self.a, "commit", "-qm", "delete testware")
        commit = git(self.a, "rev-parse", "HEAD")
        result = self._publish(self.a, self.base, commit, path, digest)
        self.assertEqual(result["state"], "published_and_readback_verified")
        git(self.b, "fetch", "-q", "origin", "fixture")
        self.assertFalse(
            subprocess.run(
                ["git", "-C", str(self.b), "cat-file", "-e", "FETCH_HEAD:" + path],
                capture_output=True,
            ).returncode
            == 0
        )

    def test_reviewed_rename_publishes_deletion_and_creation(self):
        old_path = "tests/case.txt"
        new_path = "tests/renamed.txt"
        digest = (
            "sha256:" + hashlib.sha256((self.a / old_path).read_bytes()).hexdigest()
        )
        git(self.a, "mv", old_path, new_path)
        git(self.a, "commit", "-qm", "rename testware")
        candidate = git(self.a, "rev-parse", "HEAD")
        result = MODULE.publish(
            repo_path=self.a,
            remote="origin",
            branch="fixture",
            expected_head=self.base,
            candidate=candidate,
            allowed_prefixes=["tests"],
            prior_content_hashes={
                old_path: digest,
                new_path: None,
            },
        )
        self.assertEqual(set(result["changed_paths"]), {old_path, new_path})
        git(self.b, "fetch", "-q", "origin", "fixture")
        self.assertEqual(git(self.b, "show", "FETCH_HEAD:" + new_path), "old")
        removed = subprocess.run(
            ["git", "-C", str(self.b), "cat-file", "-e", "FETCH_HEAD:" + old_path],
            capture_output=True,
        )
        self.assertNotEqual(removed.returncode, 0)

    def test_remote_rewind_between_read_and_push_is_rejected(self):
        first, digest = self._candidate(self.a, "tests/case.txt", "first\n")
        self._publish(self.a, self.base, first, "tests/case.txt", digest)
        second, digest = self._candidate(self.a, "tests/other.txt", "second\n")
        original_remote_head = MODULE._remote_head

        def rewind_after_read(repo, remote, branch):
            current = original_remote_head(repo, remote, branch)
            git(self.remote, "update-ref", "refs/heads/fixture", self.base)
            return current

        with mock.patch.object(MODULE, "_remote_head", side_effect=rewind_after_read):
            with self.assertRaisesRegex(
                MODULE.PublishError, "push_rejected_or_response_unknown"
            ):
                self._publish(self.a, first, second, "tests/other.txt", digest)
        self.assertEqual(
            git(self.a, "ls-remote", "origin", "refs/heads/fixture").split()[0],
            self.base,
        )

    def test_wrong_base_digest_or_extra_diff_is_rejected(self):
        candidate, digest = self._candidate(self.a, "tests/case.txt", "new")
        with self.assertRaisesRegex(MODULE.PublishError, "changed_base_snapshot"):
            self._publish(
                self.a, self.base, candidate, "tests/case.txt", "sha256:wrong"
            )
        with self.assertRaisesRegex(MODULE.PublishError, "incomplete_changed_paths"):
            self._publish(self.a, self.base, candidate, "tests/other.txt", digest)

    def _publish_branch(self, repo: Path, branch: str, base: str, candidate: str):
        return MODULE.publish(
            repo_path=repo,
            remote="origin",
            branch=branch,
            expected_head=base,
            candidate=candidate,
            allowed_prefixes=["tests"],
            prior_content_hashes={"tests/case.txt": self._digest},
        )

    def test_default_or_protected_branch_names_are_refused_before_push(self):
        git(self.a, "push", "-q", "origin", self.base + ":refs/heads/main")
        candidate, self._digest = self._candidate(self.a, "tests/case.txt", "new")
        for branch in ["main", "refs/heads/main", "MAIN", "master"]:
            with self.subTest(branch=branch):
                with self.assertRaisesRegex(
                    MODULE.PublishError, "protected_or_default_branch_refused"
                ):
                    self._publish_branch(self.a, branch, self.base, candidate)
        self.assertEqual(
            git(self.a, "ls-remote", "origin", "refs/heads/main").split()[0],
            self.base,
        )

    def test_remote_advertised_default_branch_is_refused(self):
        git(self.a, "push", "-q", "origin", self.base + ":refs/heads/trunk")
        candidate, self._digest = self._candidate(self.a, "tests/case.txt", "new")
        with self.assertRaisesRegex(
            MODULE.PublishError, "protected_or_default_branch_refused"
        ):
            self._publish_branch(self.a, "Trunk", self.base, candidate)
        self.assertEqual(
            git(self.a, "ls-remote", "origin", "refs/heads/trunk").split()[0],
            self.base,
        )
        # A non-default feature branch still publishes normally.
        result = self._publish_branch(self.a, "fixture", self.base, candidate)
        self.assertEqual(result["state"], "published_and_readback_verified")

    def test_missing_remote_default_branch_is_rejected_before_push(self):
        git(self.remote, "symbolic-ref", "HEAD", "refs/heads/unpublished-default")
        candidate, self._digest = self._candidate(self.a, "tests/case.txt", "new")

        with self.assertRaisesRegex(
            MODULE.PublishError, "remote_default_branch_unavailable"
        ):
            self._publish_branch(self.a, "fixture", self.base, candidate)

        self.assertEqual(
            git(self.a, "ls-remote", "origin", "refs/heads/fixture").split()[0],
            self.base,
        )


if __name__ == "__main__":
    unittest.main()
