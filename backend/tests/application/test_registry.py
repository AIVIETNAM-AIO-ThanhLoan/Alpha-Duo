import pytest

import tests.application.fake_modules as fake_modules
from app.application.registry import RegistryError, discover


def test_only_enabled_tools_are_loaded() -> None:
    assert list(discover(fake_modules, ["echo"])) == ["echo"]
    assert discover(fake_modules, []) == {}


def test_unknown_enabled_tool_fails_at_startup() -> None:
    with pytest.raises(RegistryError, match="unknown"):
        discover(fake_modules, ["echo", "transfer"])


def test_module_without_a_real_tool_fails_at_startup() -> None:
    with pytest.raises(RegistryError, match="TOOL"):
        discover(fake_modules, ["broken"])
