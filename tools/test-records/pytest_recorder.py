"""pytest plugin: stack every local backend run into Docs/Testing (see testrecords.py).

Registered by backend/tests/conftest.py. It never changes a test result: if recording fails, pytest prints a
warning line and exits as it would have.
"""

from __future__ import annotations

import time
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

_ORDER = {"passed": 0, "skipped": 1, "failed": 2, "error": 3}


def _last_line(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    for line in reversed(lines):  # pytest puts "E   AssertionError: ..." lines before the location line
        if line.startswith("E "):
            return line[1:].strip()
    return lines[-1] if lines else ""


class Recorder:
    def __init__(self, config: pytest.Config, core: ModuleType) -> None:
        self.config = config
        self.core = core
        self.backend = Path(str(config.rootpath)).resolve()
        self.started = time.monotonic()
        self.items: dict[str, dict[str, Any]] = {}
        self.order: list[str] = []
        self.outcomes: dict[str, str] = {}
        self.messages: dict[str, str] = {}
        self.about: dict[str, str] = {}
        self.errors: list[str] = []
        self.deselected = 0
        self.note = ""

    def _relative(self, path: Any) -> str:
        p = Path(str(path)).resolve()
        try:
            return p.relative_to(self.backend).as_posix()
        except ValueError:
            return p.as_posix()

    def pytest_deselected(self, items: list[pytest.Item]) -> None:
        self.deselected += len(items)

    def pytest_collectreport(self, report: pytest.CollectReport) -> None:
        if report.failed:
            self.errors.append(f"{report.nodeid or 'collection'}: {_last_line(report.longreprtext)}")

    def pytest_collection_finish(self, session: pytest.Session) -> None:
        for item in session.items:
            function = getattr(item, "function", None)
            name = getattr(item, "originalname", None) or item.name.split("[", 1)[0]
            cls = getattr(item, "cls", None)
            if cls is not None:
                name = f"{cls.__name__}::{name}"
            callspec = getattr(item, "callspec", None)
            file = self._relative(item.path)
            doc = self.core.first_line(getattr(function, "__doc__", None))
            self.items[item.nodeid] = {
                "file": file, "name": name, "param": callspec.id if callspec is not None else None,
                "title": doc or self.core.humanize(name),
                "kind": "integration" if item.get_closest_marker("integration") else "unit",
            }
            self.order.append(item.nodeid)
            module = getattr(item, "module", None)
            if file not in self.about and module is not None:
                self.about[file] = self.core.first_line(module.__doc__)

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        if report.when == "call":
            outcome = "passed" if report.passed else "failed" if report.failed else "skipped"
        elif report.failed:
            outcome = "error"  # setup or teardown broke, not the test body
        elif report.skipped:
            outcome = "skipped"
        else:
            return
        previous = self.outcomes.get(report.nodeid)
        if previous is None or _ORDER[outcome] > _ORDER[previous]:
            self.outcomes[report.nodeid] = outcome
        if report.failed and report.nodeid not in self.messages:
            self.messages[report.nodeid] = _last_line(report.longreprtext)

    def pytest_sessionfinish(self, session: pytest.Session, exitstatus: int) -> None:
        option = self.config.option
        if getattr(option, "collectonly", False) or not self.items:
            return
        cases = [{**self.items[n], "outcome": self.outcomes[n], "message": self.messages.get(n)}
                 for n in self.order if n in self.outcomes]
        interrupted = exitstatus == pytest.ExitCode.INTERRUPTED
        full = (
            self.config.args_source == pytest.Config.ArgsSource.TESTPATHS
            and not getattr(option, "markexpr", "") and not getattr(option, "keyword", "")
            and not getattr(option, "lf", False) and not getattr(option, "maxfail", 0)
            and not self.deselected and len(cases) == len(self.items)
        )
        args = " ".join(self.config.invocation_params.args)
        raw = {
            "suite": "backend", "full": full, "interrupted": interrupted, "scope": ("pytest " + args).strip(),
            "duration": time.monotonic() - self.started, "files": self.about, "errors": self.errors, "cases": cases,
        }
        try:
            run = self.core.ingest(raw)
        except Exception as error:  # recording must never break a test run
            self.note = f"test records: not saved ({type(error).__name__}: {error})"
        else:
            self.note = f"test records: {run['id']} {run['status']} stacked in Docs/Testing/Test-Runs.md"

    def pytest_terminal_summary(self, terminalreporter: Any) -> None:
        if self.note:
            terminalreporter.write_line(self.note)


def register(config: pytest.Config, core: ModuleType) -> None:
    if getattr(config, "workerinput", None) is not None:  # pytest-xdist worker: the controller records
        return
    config.pluginmanager.register(Recorder(config, core), "abhijatri-test-records")
