import importlib
import pkgutil
from collections.abc import Collection
from types import ModuleType

from app.application.tools import BoundTool, Tool, bind


class RegistryError(Exception):
    """Tool configuration is wrong; raised at startup so it never reaches users."""


def discover(package: ModuleType, enabled: Collection[str]) -> dict[str, BoundTool]:
    """Load `<package>.<name>.tool.TOOL` for every enabled subpackage.

    The caller passes the package, so this layer never imports app.modules itself.
    """
    available = {m.name for m in pkgutil.iter_modules(package.__path__) if m.ispkg}
    unknown = set(enabled) - available
    if unknown:
        raise RegistryError(f"ENABLED_TOOLS has unknown tools: {sorted(unknown)}")

    tools: dict[str, BoundTool] = {}
    for name in sorted(enabled):
        module = importlib.import_module(f"{package.__name__}.{name}.tool")
        tool = getattr(module, "TOOL", None)
        if not isinstance(tool, Tool):
            raise RegistryError(f"{module.__name__} must define TOOL implementing Tool")
        bound = bind(tool)
        if bound.name != name:
            raise RegistryError(f"{module.__name__}: TOOL.name must be {name!r}")
        tools[name] = bound
    return tools
