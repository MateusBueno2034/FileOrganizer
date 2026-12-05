"""Dados locais e gravação atômica de JSON."""
import json
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

from .paths import directories


class Storage:
    def __init__(self, path: Path | None = None):
        if path is None:
            if os.name == "nt":
                base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
            else:
                base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
            path = Path(os.environ.get("FILEORGANIZER_DATA_DIR", base / "FileOrganizer"))
        self.path = Path(os.path.abspath(path))

    def read(self, name: str, default):
        try:
            with (self.path / name).open(encoding="utf-8") as stream:
                return json.load(stream)
        except FileNotFoundError:
            return default

    def write(self, name: str, content) -> None:
        directories(self.path, create=True)
        descriptor, temporary = tempfile.mkstemp(dir=self.path, suffix=".tmp")
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                json.dump(content, stream, ensure_ascii=False, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path / name)
        finally:
            Path(temporary).unlink(missing_ok=True)

    @contextmanager
    def lock(self):
        """Serializa alterações no histórico entre processos da aplicação."""
        directories(self.path, create=True)
        with (self.path / "operation.lock").open("a+b") as stream:
            stream.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            yield
