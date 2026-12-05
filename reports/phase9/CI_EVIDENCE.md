# Completed CI evidence

Implementation commit: `9e13cb85d57ec3dbe5b8da90dbd38beac92ae1c5`

Run: https://github.com/mayankkashyap05/api-arena.ai-agent/actions/runs/47491923001

Conclusion: **success**

| Job | Conclusion |
|---|---|
| SDK conformance (Linux, pinned dev deps) | success |
| Core suite (Linux, stdlib-only) | success |
| Core suite (Windows, stdlib-only) | success |
| API Anything integration (pinned upstream, Linux) | success |

The workflow requires A>=177, B>=9, E>=1, C>=8, and Windows F>=3 with zero skips/failures/errors. Completed Windows job includes Groups A+F without ExecutionPolicy Bypass. Linux core includes release integrity verification. Local reports enumerate exact test identities; repeated runs are not counted as new tests.

Remote branch SHA matched implementation SHA using git ls-remote. PR: https://github.com/mayankkashyap05/api-arena.ai-agent/pull/2 (left OPEN, unmerged). A later documentation-only evidence commit records these results; its HEAD can be verified with git rev-parse HEAD and PR checks. GitHub emitted action Node20 deprecation warnings; not test failures. Full log download through the Actions artifact host failed under the network restrictions; completed job/step status was obtained via gh run watch and gh run view JSON, not inferred from queued status.

Local package built again from clean implementation commit and passed verify-release.py (121 entries). No release was published. All reported CI outcomes apply to the named SHA, not implicitly to future revisions.

## V10 completed worker qualification

Implementation/correction SHA: `5c4da8fc5be9cde8ac7ca59c3ef8d00716655e4d`. Run: https://github.com/mayankkashyap05/api-arena.ai-agent/actions/runs/47495250021 — **success**.

| Job | Conclusion |
|---|---|
| SDK conformance (Linux, pinned dev deps) | success |
| Core suite (Windows, stdlib-only) | success |
| API Anything integration (pinned upstream, Linux) | success |
| Core suite (Linux, stdlib-only) | success |

The workflow enforces A>=200, B>=18, C>=8, E>=1, Windows F>=4, zero skips/errors/failures. Both Windows Group A actual worker IPC and Group F gateway/worker child reaping completed successfully. Linux core includes archive integrity verification. This is hosted Windows CI, not the user's installed Desktop.

Earlier V10 commits cb02e27/adf8339 had Windows failure, not a green delivery: the instrumented run 47495005845 exposed an inclusive TTL boundary failure. Corrected at 5c4da8f; no expectations lowered. Log/artifact downloads redirect to inaccessible hosts; Check annotations obtained via GitHub API supplied the actual assertion. The gh pr edit command hit a deprecated GraphQL Projects field; the PR title/body were successfully updated using gh api PATCH, and PR #2 remains OPEN/unmerged.

Local clean archived baseline A177/B9/E1 passed. Two full V10 local runs A200/B18/C8/E1 passed; post-boundary correction transport tests (23 methods), A200 and B18/E1 passed again. V10_REGRESSION_RESULTS.json retains both the original full runs and correction results explicitly. Node bridge tests 33 passed; 42/42 vendor hashes unchanged. Committed source release built with 127 entries and verified; clean extraction tested actual three-protocol worker tool/stream continuation. No release published and no real inference upstream contacted.

A final evidence-only documentation commit may follow this named implementation SHA; completed checks on its exact HEAD are verified in the PR. Action Node20 deprecation warnings remain a maintenance limitation, not test failures. No actual user Windows/Desktop or Arena inference acceptance is inferred from CI.
