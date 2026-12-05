# Claude Code CLI Results

Status: **installed; post-merge integration NOT_TESTED**.

`claude --version` reports `2.1.335`. The test runner labels Group D
`EXTERNAL`; it does not invoke the CLI and refers to
`reports/phase4a/cc-cli-results.json`. Existing Windows CLI reports are
historical Phase 4B evidence and do not validate the merged source revision.

A safe post-merge run still needs ordinary Windows execution because this
Codex shell cannot connect to localhost. The existing CLI harness must also be
reviewed for its PowerShell invocation flags before reuse. Gateway requests
must use a disposable client configuration and the deterministic local mock;
no external inference provider is part of this test.
