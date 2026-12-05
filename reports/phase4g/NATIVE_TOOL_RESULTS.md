# Native Tool Results

Status: **PREPARED; post-merge Desktop execution NOT_TESTED**.

All scenario text below comes from the current `src/gateway/upstream/lab.py`
and prior project evidence. Workspaces are separate under
`reports/phase4g/workspaces/`; their fixture hashes and paths are in
`DISPOSABLE_WORKSPACES.json`. The gateway does not access these fixture files.

| Acceptance | Current supported prompt | Prepared target | Evidence still needed |
|---|---|---|---|
| C01 native Read regression | `CC-03: Read lab-fixture.txt and report its contents.` | `cc01-read/lab-fixture.txt` | Read request, unique call ID, native client result and digest correlation |
| C02 native Write regression | `CC-05: create lab-disposable-write.txt` | `cc02-write/lab-disposable-write.txt` | Actual native Write identity, file bytes/hash and correlated continuation |
| C03 native Edit | `CC-13: Use native Edit to replace EDIT_BEFORE with EDIT_AFTER in lab-edit-fixture.txt.` | `cc03-edit/lab-edit-fixture.txt` | Native Edit identity, normal permission, before/after hashes, accepted result and continuation |
| C04 permission denial | `CC-05: create lab-disposable-write.txt` | `cc04-denial/lab-disposable-write.txt` (must remain absent) | Client's explicit denial/cancellation event and actual terminal outcome |
| C05 independent Reads | `CC-14: perform two independent native Reads of the fixtures and report both.` | Two files in `cc05-independent-reads` | Two distinct Read calls/IDs, result correlation and CC-14 aggregation |
| C06 sequential dependency | `CC-08 sequential chain: read lab-fixture.txt, then use its NEXT_FIXTURE value to read the matching file and report both contents.` | First result selects `lab-fixture-answer.txt` | Trace must show the first accepted value selected the second target; both result IDs and contents in continuation |
| Replay | `CC-03: Read lab-fixture.txt and report its contents.` then a new turn in the same conversation | `replay/lab-fixture.txt` | History replay without duplicate side effect |
| Session isolation | `CC-03: Read lab-fixture.txt and report its contents.` in two separate fresh sessions | `isolation-a` and `isolation-b` | Session-scoped results and no cross-session pending-result delivery |
| Cancellation | `CC-12: start a long response so I can cancel the active stream.` | Empty `cancel` workspace | Explicit Stop during active streaming, terminal event and cleanup |

The prepared CC-06 selector is `answer`; the selector is accepted only from the
first native Read result. The test uses a fresh second fixture value and the
corresponding path, so a preselected second path alone will not count as
dependency evidence.

No Desktop file operation has been requested yet. The new workspaces are
disposable and separate from the historical Phase 4C evidence directories.
