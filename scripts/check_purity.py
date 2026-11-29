"""Reject imports of effectful modules from the pure engine package."""

import ast
from pathlib import Path

ENGINE = Path(__file__).resolve().parents[1] / "engine"
FORBIDDEN = frozenset({
    "httpx", "requests", "websockets", "aiohttp", "sqlalchemy", "subprocess",
    "socket", "fastapi", "os", "time", "random", "datetime",
})


def main() -> int:
    failed = False
    for path in sorted(ENGINE.rglob("*.py")):
        tree = ast.parse(path.read_bytes(), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules = tuple(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and not node.level and node.module:
                modules = (node.module,)
            else:
                continue
            for module in modules:
                if module.split(".")[0] in FORBIDDEN:
                    print(f"{path.relative_to(ENGINE.parent)}:{node.lineno}: forbidden import {module}")
                    failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
