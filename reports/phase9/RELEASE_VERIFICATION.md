# Release verification

Built /tmp/phase9-final.zip with package-release.py; verify-release.py checks CRC, paths, every SHA-256, complete manifest coverage and exclusion of vendor/state/logs. Clean temporary extraction and Python compilation PASS. Added previously omitted owned JSON fixture spec and source revision/dirty-tree/blocked-provider metadata. This is a laboratory package; no production Arena release published. Archive rebuilt from committed source separately when needed.

## V10 package

Owned worker/mediator/codec and standalone Codex handover included. Revision metadata advertises worker as a fixture, not reasoning. Local build: 127 entries; CRC/path/full SHA manifest verification passed. Clean extraction under a path containing spaces passed a real HTTP-to-worker three-protocol tool/continuation test. Excluded bridge/account tooling, credentials, state, logs and virtualenv remain excluded. Committed-source verification and remote packaging step are recorded in CI_EVIDENCE.md.
