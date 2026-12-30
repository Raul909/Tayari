"""The rule in backend/README.md that imports point down, so that it stays true."""

import ast
import unittest
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"

# Each layer may import from the ones below it, and never from the ones above.
LAYERS = [
    {"main"},
    {"routers", "middleware"},
    {"services", "limiter", "cache_policy"},
    {"advice", "basins"},
    {"hazards"},
    {"models"},
    {"db"},
    {"config", "paths"},
]
LEVEL = {name: level for level, names in enumerate(LAYERS) for name in names}


def part(path: Path) -> str:
    """The folder of a module, or its own name when it is directly in app/."""
    return path.relative_to(APP).parts[0].removesuffix(".py")


def imported_parts(path: Path) -> set[str]:
    found = set()
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.ImportFrom) and node.module == "app":
            found |= {name.name for name in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module.startswith("app."):
            found.add(node.module.split(".")[1])
    return found


class ImportsPointDown(unittest.TestCase):
    def test_no_module_imports_from_a_layer_above_or_beside_it(self):
        for path in sorted(APP.rglob("*.py")):
            here = part(path)
            if here == "__init__":
                continue
            for other in sorted(imported_parts(path) - {here}):
                with self.subTest(module=str(path.relative_to(APP)), imports=other):
                    self.assertLess(LEVEL[here], LEVEL[other])
