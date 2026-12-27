# Public tests for run001

From the repository root, use the verified project interpreter.

~~~powershell
$py = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $py -B -E -s -X utf8 -m unittest discover -s tests -v
~~~

The tests create fresh queues and use the standard library. Allow time for the numerical solvers. In particular, [test_origin.py](test_origin.py) rebuilds four beam cases and the measured follow-ups from Table 8 parameters. The changes to the tip mass are artificial. [test_adaptive.py](test_adaptive.py) checks the second-mode stopping sequence against a numerical fixture. The host validation tests use synthetic hand-offs. They never call a model.

[test_public_replay.py](test_public_replay.py) changes one reference in memory, checks that all calculated frequencies stay unchanged, and requires exactly one failed comparison. It also checks reference coverage, input tampering and broken report links. A successful test run can contain expected failed numerical tasks.

## Separate historical checks

The original archive retains 16 tests that require private acceptance material. They belong to these groups.

| Group | Private dependency |
| --- | --- |
| Full-study review in test_lineage | The local review index, archive verifier and special file rules for the full bundle |
| Staging and resuming in test_replication | The sealed multi-stage reproduction controller, independent readings and accepted reference queues |
| Session and checkpoint checks in test_replay_log | The same controller, historical outputs, versioned source sets and receipts |

The public collection still tests individual job recovery, exports, evidence verification, interrupted work and late returns. It also tests the numerical budget and value-comparison functions. It cannot authenticate historical private receipts. Test totals from the original archive and this distribution cover different work.
