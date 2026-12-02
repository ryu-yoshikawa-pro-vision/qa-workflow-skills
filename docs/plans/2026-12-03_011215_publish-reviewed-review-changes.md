# レビュー対応済み変更のcommit・push・PR作成

## Goal

レビューと最終validationを完了した2026-12-02のrepository・QA Skill変更を、現在の非protected作業branchへ一度だけcommitし、`origin`へpushして`main`宛の通常Pull Requestを作成する。

## Current state

- 作業rootは`/mnt/c/Users/ryu-yoshikawa/Documents/qa-workflow-skills`、branchは`review/repository-and-skills`、開始時HEADは`c433841020d96b080d501716b394edd743858f71`。
- `origin`は`ryu-yoshikawa-pro-vision/qa-workflow-skills`を指し、repository default branchは`main`。remote `HEAD`も`origin/main`を示す。
- 現在の差分はtracked 49 pathsとuntracked 4 paths。以下のscope manifestとこのPlan以外はcommit対象に含めない。
- `origin`に同名head branchはなく、同じhead branchの既存PRもない。作成するPRはbase `main`、head `review/repository-and-skills`とする。
- 変更内容と検証結果は[2026-12-02 repair Plan](2026-12-02_195836_repository-and-skills-review-repair.md)および[2026-12-02 follow-up Plan](2026-12-02_215313_repository-and-skills-review-followup.md)に記録済み。これらの過去Planは変更しない。

## Existing contracts

- [AGENTS.md](../../AGENTS.md)、[PLANS.md](../../PLANS.md)、[Codex開発ハーネスの安全境界](../reference/codex-safety-harness.md)、[PR本文の運用規則](../reference/pr-description-guidelines.md)に従う。
- 完了済み2 Planは実commit・push・PR作成を除外していたため、この独立Planがその外部公開操作だけを許可する。変更実装や検証結果を遡及編集しない。
- state-changing Gitはliteral canonical repository rootへの移動と直後のdirect Git commandを同じcommandに含め、Git操作を個別実行する。force push、protected/default branchへのpush、merge、releaseは行わない。
- PR本文は日本語で目的と現在の状態を記し、作業履歴やcommand listを含めない。

## Scope

### Included

以下の作業開始時差分manifestに列挙した49 tracked paths、4 untracked paths、およびこの公開Planだけをstage・commitする。

**Tracked modifications (49):**

- `.github/workflows/deterministic-output-evals.yml`
- `.github/workflows/validate-skills.yml`
- `EVALS.md`
- `README.md`
- `skills/context-signal-audit/SKILL.md`
- `skills/context-signal-audit/references/guidance.md`
- `skills/coverage-analysis/scripts/runtime_contract.py`
- `skills/exploratory-testing/scripts/exploratory_runtime.py`
- `skills/qa-workflow/SKILL.md`
- `skills/qa-workflow/evals/deterministic/routing_cases.json`
- `skills/qa-workflow/references/guidance.md`
- `skills/qa-workflow/scripts/runtime_contract.py`
- `skills/regression-testing/scripts/regression_runtime.py`
- `skills/spec-analysis/scripts/runtime_contract.py`
- `skills/test-analysis/scripts/runtime_contract.py`
- `skills/test-case-design/SKILL.md`
- `skills/test-case-design/evals/deterministic/validator.py`
- `skills/test-case-design/evals/output/evals.json`
- `skills/test-case-design/references/guidance.md`
- `skills/test-case-design/scripts/case_structure.py`
- `skills/test-case-design/scripts/runtime_contract.py`
- `skills/test-condition-analysis/SKILL.md`
- `skills/test-condition-analysis/evals/deterministic/validator.py`
- `skills/test-condition-analysis/references/data-contract.md`
- `skills/test-condition-analysis/scripts/condition_candidates.py`
- `skills/test-condition-design/scripts/runtime_contract.py`
- `skills/test-item-analysis/SKILL.md`
- `skills/test-item-analysis/evals/deterministic/validator.py`
- `skills/test-item-analysis/references/data-contract.md`
- `skills/test-item-analysis/scripts/item_candidates.py`
- `skills/test-requirement-design/scripts/runtime_contract.py`
- `skills/testware-implementation/SKILL.md`
- `skills/testware-implementation/references/guidance.md`
- `skills/testware-implementation/scripts/publish_git.py`
- `skills/usability-inspection/scripts/runtime_contract.py`
- `skills/wcag-conformance-evaluation/scripts/runtime_contract.py`
- `tests/skills/evals/deterministic/test_deterministic.py`
- `tests/skills/evals/deterministic/test_qa_artifact_graph_skills.py`
- `tests/skills/evals/deterministic/test_qa_process_routing_contract.py`
- `tests/skills/runtime/test_case_structure.py`
- `tests/skills/runtime/test_context_artifact_store.py`
- `tests/skills/runtime/test_context_runtime_transport.py`
- `tests/skills/runtime/test_cross_owner_exploration_to_defect.py`
- `tests/skills/runtime/test_ep_vertical_integration.py`
- `tests/skills/runtime/test_non_e2e_publish.py`
- `tests/skills/runtime/test_runtime_contract.py`
- `tests/skills/runtime/test_runtime_portability.py`
- `tests/skills/runtime/test_test_item_condition_analysis.py`
- `tests/test_ci_security_contract.py`

**Untracked inputs (4):**

- `docs/plans/2026-12-02_195836_repository-and-skills-review-repair.md`
- `docs/plans/2026-12-02_215313_repository-and-skills-review-followup.md`
- `skills/test-case-design/evals/output/cases/case-003/expected.json`
- `skills/test-case-design/evals/output/cases/case-003/input.md`

**This Plan:** `docs/plans/2026-12-03_011215_publish-reviewed-review-changes.md`.

### Excluded

- Any path outside the manifest, new implementation changes, or edits to the two completed Plans.
- Push to `main`, any protected branch, any branch other than the current `review/repository-and-skills` branch, or any force push.
- Merge, release, or waiting for GitHub Actions to finish.

## Risks and assumptions

- The GitHub Actions status after publication is outside this task; the PR will report the latest verified local validation state, not claim remote CI completion.
- Before staging, recheck branch, HEAD, exact path inventory, remote default, same-name remote branch, and existing PR. If the inventory has changed or a conflict appears, stop and report instead of broadening scope.
- `origin/main` is the protected/default destination and is not a push target. The current head is eligible only while the repository Hook identifies it as nonprotected and the remote branch remains absent or is an expected fast-forward of the same branch.

## Implementation order

1. Add and format-check this Plan; confirm branch, HEAD, manifest, `origin/main`, no remote head collision, and no existing PR.
2. Stage only the exact manifest paths and this Plan using a literal canonical-root command.
3. Inspect staged path names and run `git diff --cached --check`; stop if the set differs from this Plan.
4. Create one commit with message `QA Skillの完了判定と公開保護を改善`.
5. Push only `review/repository-and-skills` to `origin` using the ordinary non-force push contract; verify remote head SHA equals local HEAD.
6. Create a normal Japanese PR to `main` with the GitHub connector or `gh` using a body file, then verify PR number, URL, base, and head.

## Validation

- **Plan format:** run the repository's pinned dprint check on this file.
- **Scope:** inspect `git status --short --untracked-files=all` before staging and `git diff --cached --name-status` after staging; the staged paths must exactly match 49 modified paths, 4 prior untracked paths, and this Plan. Run `git diff --cached --check` separately.
- **Commit:** verify the new commit's parent is the recorded starting HEAD and inspect its name/status summary.
- **Push:** verify only `refs/heads/review/repository-and-skills` changed and its remote SHA equals local HEAD. Never retry with force or redirect to another branch.
- **PR:** verify the created PR is open with base `main` and head `review/repository-and-skills`; return the number, URL, and commit SHA.

## Blocked conditions

- Stop if current branch/HEAD changes, any out-of-scope path appears, `origin` does not identify the expected repository, default branch is not `main`, the target is protected/default, a conflicting remote head exists, or a matching PR already exists.
- Stop on Hook, execpolicy, sandbox, approval, authentication, or remote rejection. Do not change command form to avoid the refusal, force-push, switch branches, or make further commits without a new review.
- If push succeeds but PR creation fails, report the pushed branch and SHA without claiming a PR exists; do not create an alternate PR or branch.

## Completion criteria

- Exactly the approved 49 tracked paths, four prior untracked paths, and this Plan are included in one commit on the existing nonprotected branch.
- The commit is pushed to the matching `origin` branch without force, and remote SHA matches local HEAD.
- One normal PR exists from `review/repository-and-skills` to `main`; its Japanese body describes the purpose, current state, key changes, and validated state without a command/history log.
- Report the PR number/URL, base/head, commit SHA, and publication outcome. Remote Actions may still be running and are not represented as complete.
