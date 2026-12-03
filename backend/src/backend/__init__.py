"""Smart Cloud Cost Guardian backend package."""

import uvicorn

from .main import app


def main() -> None:
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=False)


__all__ = ["app", "main"]
