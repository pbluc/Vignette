"""Smoke test: every backend package is importable from the backend/ root."""

import importlib

import pytest

PACKAGES = ["agent", "tools", "constraints", "catalog", "observability", "room_model"]


@pytest.mark.parametrize("name", PACKAGES)
def test_package_imports(name: str) -> None:
    assert importlib.import_module(name).__name__ == name
