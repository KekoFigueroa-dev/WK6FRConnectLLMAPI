"""Local HTML cache: check, read, and write files as bytes."""

from pathlib import Path


def exists(path: Path) -> bool:
    return path.is_file()


def read_bytes(path: Path) -> bytes:
    return path.read_bytes()


def write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
