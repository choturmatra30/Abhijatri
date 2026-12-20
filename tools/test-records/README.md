# Test records: the test-case register and the run log

Every local test run adds itself to `Docs/Testing/`, so the test suites build up over time:

| File                              | What it is                                                                                                                                                                                                                                                                                                                      |
| --------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `Docs/Testing/Test-Cases.md`      | **The register.** Every test suite and every test case (backend, member app, staff app), each with a stable ID such as `BE-PLANNER-HTTP-007`, the date it was added, and its last result. Deleted tests move to section 4 with their removal date, and IDs are never reused. The manual test documents are listed in section 3. |
| `Docs/Testing/Test-Runs.md`       | **The run log, newest first.** One entry per run: date and time (Dhaka), branch and commit, who ran it, full or partial run, counts, time taken, new or removed test cases, and every failure with its ID and message.                                                                                                          |
| `Docs/Testing/test-register.json` | The data both pages are built from. Do not edit the three files by hand.                                                                                                                                                                                                                                                        |

## Using it

Nothing changes in how you run tests. These commands record automatically:

```
cd backend  && uv run pytest     # or: make test-backend   (integration tests need TEST_DATABASE_URL)
cd frontend && npm test          # or: make test-frontend
cd staff    && npm test          # or: make test-staff
make -k test                     # all three; -k keeps going after a failing suite
```

The last line of the output says what was recorded, for example
`test records: R0012 PASSED stacked in Docs/Testing/Test-Runs.md`. Commit `Docs/Testing/` along with your code.

- **Full or partial.** A run of the whole suite updates the register completely. That includes noticing deleted tests,
  but not when collection failed or the run was stopped. A run of one file, or one filtered with `-k`, `-m`, `-x`,
  `--lf` or `-t`, is logged as partial and only updates the tests it ran.
- **Manual testing.** After a pass through a manual document, record it:
  `python tools/test-records/testrecords.py manual --suite "QA Phase 1, section 4" --passed 18 --failed 1 --blocked 0 --doc Docs/QA-Phase1-Manual-Test-Cases.md --notes "4.7 fails on Safari"`
- **Not recorded:** runs on CI (`CI` is set), and any run with `ABHIJATRI_TEST_RECORD=0`. Use that for quick experiments
  you do not want in the log.
- **Descriptions** come from the test itself: for pytest, the first line of the docstring, otherwise the function name;
  for Vitest, `describe > test` names. Improve the test's text and the register follows on the next run.
- **Merge conflict in `Docs/Testing/`:** take either side of `test-register.json`
  (`git checkout --theirs Docs/Testing`), then run the suites again, or run `make test-records` to rebuild the two
  pages.
- Failure messages are trimmed to one line. Passwords and credentials in URLs are masked before anything is written.

## Files

- `testrecords.py`: the register and log writer. Standard library only, Python 3.10 or newer; also the command line
  (`render`, `ingest`, `manual`).
- `pytest_recorder.py`: the pytest plugin, registered by `backend/tests/conftest.py`.
- `vitest-recorder.mjs`: the Vitest reporter, added in the `test` script of `frontend/package.json` and
  `staff/package.json`. It calls `testrecords.py` with `python3`, `python` or `py -3`, whichever exists.

Recording never changes a test result. If it fails, one `test records: not saved (...)` line is printed and the run ends
as it would have.
