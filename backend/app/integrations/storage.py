from pathlib import Path
from time import time
from uuid import uuid4

from app.core.config import get_settings


class LocalStorage:
    """Private files on disk. Keys are generated here, so user input never becomes a path."""

    def __init__(self, root: str) -> None:
        self.root = Path(root).resolve()

    def _path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError("invalid storage key")
        return path

    def save(self, folder: str, data: bytes, extension: str) -> str:
        key = f"{folder}/{uuid4().hex}{extension}"
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        path.write_bytes(data)
        path.chmod(0o600)
        return key

    def read(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def delete(self, key: str | None) -> None:
        if key:
            self._path(key).unlink(missing_ok=True)

    def older_than(self, folder: str, seconds: int) -> list[str]:
        """Keys of files last written before that many seconds ago."""
        limit = time() - seconds
        files = self._path(folder).glob("*")
        return [f"{folder}/{file.name}" for file in files if file.is_file() and file.stat().st_mtime < limit]


def get_storage() -> LocalStorage:
    return LocalStorage(get_settings().storage_dir)
