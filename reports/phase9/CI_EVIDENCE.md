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
