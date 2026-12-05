"""Análise somente leitura e geração da prévia."""
import logging
import os
import stat
from collections import Counter
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .paths import checked, directories, is_redirect, stamp, validate_root
from .rules import FALLBACK, MODES, POLICIES, Settings, extension_of, validate_component

logger = logging.getLogger(__name__)


@dataclass
class Entry:
    source: Path
    target: Path
    category: str
    size: int
    stamp: tuple[int, int, int, int]
    unmatched: bool
    status: str = "ready"
    conflict: bool = False
    selected: bool = True
    detail: str = ""


@dataclass
class Plan:
    root: Path
    root_identity: tuple[int, int]
    mode: str
    entries: list[Entry]
    warnings: list[str]

    @property
    def counts(self) -> Counter[str]:
        return Counter(entry.category for entry in self.entries)

    @property
    def size(self) -> int:
        return sum(entry.size for entry in self.entries)


def scan_files(root: Path, recursive: bool, warnings: list[str]):
    folders = [root]
    while folders:
        folder = folders.pop()
        try:
            directories(folder)
            with os.scandir(folder) as items:
                for item in sorted(items, key=lambda entry: (entry.name.casefold(), entry.name)):
                    path = Path(item.path)
                    try:
                        info = path.lstat()
                        if is_redirect(info):
                            warnings.append(f"Redirecionamento ignorado: {path.relative_to(root)}")
                        elif stat.S_ISREG(info.st_mode):
                            yield path, info
                        elif recursive and stat.S_ISDIR(info.st_mode):
                            folders.append(path)
                    except OSError as exc:
                        warnings.append(f"{path.relative_to(root)}: {exc.strerror}")
        except (OSError, ValueError) as exc:
            if folder == root:
                raise
            warnings.append(f"{folder.relative_to(root)}: {exc}")


def destination(root: Path, source: Path, category: str, extension: str,
                mode: str, info: os.stat_result) -> Path:
    if mode == "date":
        date = datetime.fromtimestamp(info.st_mtime)
        return root / f"{date.year:04}" / f"{date.month:02}" / source.name
    folder = category if mode == "category" else extension or "Sem extensão"
    if mode == "extension":
        try:
            validate_component(folder)
        except ValueError:
            folder = "Extensão inválida"
    return root / folder / source.name


def occupied(path: Path, reserved: set[str]) -> bool:
    return os.path.normcase(str(path)) in reserved or os.path.lexists(path)


def build_plan(path: Path, settings: Settings, *, mode: str = "category",
               recursive: bool = False, policy: str | None = None, data: Path | None = None) -> Plan:
    if mode not in MODES or (policy is not None and policy not in POLICIES):
        raise ValueError("Modo ou política de conflitos inválida.")
    root = validate_root(path, data)
    root_info = root.stat()
    index = settings.index()
    warnings: list[str] = []
    reserved: set[str] = set()
    entries = []
    for source, info in scan_files(root, recursive, warnings):
        extension = extension_of(source)
        category = index.get(extension, FALLBACK)
        target = destination(root, source, category, extension, mode, info)
        entry = Entry(source, target, category, info.st_size, stamp(info), extension not in index)
        entries.append(entry)
        if source == target:
            entry.status = "organized"
            continue
        try:
            for folder in target.parent.relative_to(root).parts:
                validate_component(folder)
            for parent in target.parents:
                if parent == root:
                    break
                if os.path.lexists(parent) and not stat.S_ISDIR(checked(parent).st_mode):
                    raise ValueError("A pasta de destino está ocupada por um arquivo.")
            if occupied(target, reserved):
                entry.conflict = True
                choice = policy or settings.policy
                if choice == "skip":
                    entry.status = "conflict"
                    continue
                for number in range(1, 100_001):
                    candidate = target.with_name(f"{target.stem} ({number}){target.suffix}")
                    if not occupied(candidate, reserved):
                        entry.target = candidate
                        break
                else:
                    raise ValueError("Nenhum nome alternativo disponível.")
                if choice == "ask":
                    entry.status = "decision"
            reserved.add(os.path.normcase(str(entry.target)))
        except (OSError, ValueError) as exc:
            logger.debug("Destino indisponível: %s", exc)
            entry.status, entry.detail = "error", str(exc)
    return Plan(root, (root_info.st_dev, root_info.st_ino), mode, entries, warnings)
