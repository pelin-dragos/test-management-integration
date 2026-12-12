"""Writes each test's `requirement` markers into the JUnit report as properties."""

import pytest


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "requirement(key): the Jira requirement a test covers")


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    # Done at collection, so skipped tests carry their requirement too.
    for item in items:
        for marker in item.iter_markers("requirement"):
            item.user_properties.append(("requirement", marker.args[0]))
