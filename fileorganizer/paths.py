"""Validação de caminhos e movimentação exclusiva de arquivos comuns."""
import hashlib
import os
import stat
from pathlib import Path


def is_redirect(info: os.stat_result) -> bool:
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def checked(path: Path) -> os.stat_result:
    info = path.lstat()
    if is_redirect(info):
        raise ValueError(f"Link ou ponto de redirecionamento: {path}")
    return info


def directories(path: Path, *, create: bool = False) -> None:
    for folder in (*reversed(path.parents), path):
        try:
            info = checked(folder)
        except FileNotFoundError:
            if not create:
                raise
            try:
                folder.mkdir()
            except FileExistsError:
                pass
            info = checked(folder)
        if not stat.S_ISDIR(info.st_mode):
            raise ValueError(f"O caminho não é uma pasta: {folder}")


def within(path: Path, root: Path) -> bool:
    return path == root or path.is_relative_to(root)


def validate_root(path: Path, data: Path | None = None) -> Path:
    path = Path(os.path.abspath(path))
    directories(path)
    path = path.resolve(strict=True)
    protected = [Path.home() / ".ssh", Path.home() / ".gnupg"]
    if os.name == "nt":
        keys = ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData", "APPDATA")
        protected.extend(Path(os.environ[key]) for key in keys if os.environ.get(key))
        local = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")).resolve()
        temporary = local / "Temp"
        if not within(path, temporary) or path == temporary:
            protected.append(local)
        protected.extend(Path(path.anchor) / name for name in ("$Recycle.Bin", "System Volume Information"))
    else:
        protected.extend(Path(p) for p in ("/bin", "/boot", "/dev", "/etc", "/lib", "/lib64",
                                           "/proc", "/root", "/run", "/sbin", "/sys", "/usr", "/var"))
        # /var/tmp continua disponível para pastas temporárias isoladas.
        if path.is_relative_to("/var/tmp") and path != Path("/var/tmp"):
            protected.remove(Path("/var"))
    home = Path.home().resolve()
    if within(home, path) or path == path.parent or any(
        within(path, folder.resolve()) or within(folder.resolve(), path) for folder in protected
    ) or (data and (within(path, data.resolve()) or within(data.resolve(), path))):
        raise ValueError("A pasta selecionada é protegida.")
    return path


def checked_file(path: Path) -> os.stat_result:
    info = checked(path)
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(f"O caminho não é um arquivo comum: {path}")
    return info


def stamp(info: os.stat_result) -> tuple[int, int, int, int]:
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def fingerprint(path: Path) -> dict:
    initial = stamp(checked_file(path))
    with path.open("rb") as stream:
        if stamp(os.fstat(stream.fileno())) != initial:
            raise ValueError("O arquivo mudou antes da leitura.")
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if stamp(os.fstat(stream.fileno())) != initial or stamp(checked_file(path)) != initial:
            raise ValueError("O arquivo mudou durante a leitura.")
    return {"stamp": list(initial), "sha256": digest}


def relative_path(root: Path, value: str) -> Path:
    relative = Path(value)
    if (relative.anchor or not relative.parts or ".." in relative.parts
            or (os.name == "nt" and any(":" in part or part.endswith((" ", "."))
                                        for part in relative.parts))):
        raise ValueError("Caminho inválido no histórico.")
    return root / relative


def move_exclusive(source: Path, target: Path, expected: dict) -> None:
    """Publica um segundo nome no mesmo volume antes de remover o nome anterior."""
    if stamp(checked_file(source)) != tuple(expected["stamp"]):
        raise ValueError("O arquivo mudou antes da movimentação.")
    os.link(source, target, follow_symlinks=False)
    try:
        if stamp(checked_file(target)) != tuple(expected["stamp"]):
            raise ValueError("O arquivo mudou durante a movimentação.")
        if stamp(checked_file(source)) != tuple(expected["stamp"]):
            raise ValueError("A origem mudou durante a movimentação.")
        source.unlink()
    except (OSError, ValueError):
        if os.path.samestat(checked_file(source), checked_file(target)):
            target.unlink()
        raise
