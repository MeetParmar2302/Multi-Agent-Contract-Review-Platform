"""Development server with safe reload settings (especially on Windows / OneDrive).

Uvicorn's CLI uses relative ``--reload-exclude`` paths, but watchfiles reports
absolute paths on Windows, so ``.venv`` changes still trigger reload loops.
This entry point passes resolved absolute paths instead.

Usage (from ``backend/``)::

    python -m app
    python -m app --port 8090
    python -m app --no-reload
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path

_BACKEND_ROOT = Path(__file__).resolve().parent.parent


def _reload_paths() -> tuple[list[str], list[str]]:
    app_dir = (_BACKEND_ROOT / "app").resolve()
    excludes = [
        (_BACKEND_ROOT / ".venv").resolve(),
        (_BACKEND_ROOT / "data").resolve(),
    ]
    return [str(app_dir)], [str(p) for p in excludes]


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Contract Review Agent API")
    parser.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8000")))
    parser.add_argument(
        "--no-reload",
        action="store_true",
        help="Disable auto-reload (stable on OneDrive-synced folders)",
    )
    args = parser.parse_args(argv)

    import uvicorn

    kwargs: dict = {"host": args.host, "port": args.port}
    if not args.no_reload:
        reload_dirs, reload_excludes = _reload_paths()
        kwargs["reload"] = True
        kwargs["reload_dirs"] = reload_dirs
        kwargs["reload_excludes"] = reload_excludes

    uvicorn.run("app.main:app", **kwargs)


if __name__ == "__main__":
    main()
