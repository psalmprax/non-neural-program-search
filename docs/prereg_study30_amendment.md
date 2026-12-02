# Study 30, amendment 1 (2 December 2026, after the test had started; before any analysis)

**What happened.** The test started at 13:33 from the registered commit `dc71cf1`. The plain search finished BUSTLE's
38 tasks; on SyGuS's 25th task (`univ_3.sl`) the process was killed by the container's memory limit (6.3 GB resident;
the kernel's log records a memory cgroup kill). The pipeline went on to the scorer's first run, which was stopped by
hand at its 13th BUSTLE task. The registered cap of 20 million stored values did not bound memory: SyGuS tasks have up
to 16 examples and inputs up to 79 characters, so a value's record can take kilobytes, not the ~150 bytes the cap
assumed.

**What was seen before this amendment.** Only counts, printed by the progress check: the plain search solved 30 of
BUSTLE's 38 tasks and 20 of SyGuS's first 24; the scorer's first run solved BUSTLE's first 12 of 12. No program,
per-task row, time or right/wrong was looked at. After the registration was pushed (and so allowed by it), the task
files' structure was counted to check the search's limits: 2-8 training examples per BUSTLE task and 2-16 per SyGuS
task (the search takes up to 32), 1-3 inputs (up to 8), inputs up to 79 characters, every output a string shorter than
100 characters, no character beyond U+FFFF, and test examples for every task. So no task is skipped.

**The change.** A second cap, on memory: a search stops when its records plus 64 bytes a value (index, hash table,
weights, derivations, buckets) would pass 3 GB, and each search reports which cap, if any, stopped it
(`sx_set_max_bytes`, `out[10]`; `run30.py` setting `max_bytes`). Nothing else changes: settings, arms, scorers, tests,
forecasts and statistics are as registered. A search stopped by a cap counts as not solved, as registered for the
value cap; how many were stopped, and by which cap, is reported per arm.

**What is run.** Every test run starts again from the beginning with the amended code. The partial results are kept
in `results/aborted30/` and are not analysed.

Code after the amendment: SHA-256 in `prereg_study30_amendment.json`.
