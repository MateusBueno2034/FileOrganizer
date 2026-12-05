"""Execução do plano, histórico recuperável e restauração."""
import csv
import logging
import os
import time
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Callable
from uuid import uuid4

from .paths import (checked_file, directories, fingerprint, move_exclusive, relative_path,
                    stamp, validate_root)
from .planner import Plan
from .rules import Settings
from .storage import Storage

logger = logging.getLogger(__name__)
HISTORY = "history.json"
SETTINGS = "settings.json"


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def report(operation: dict) -> dict:
    rows = operation["files"]
    return {
        "Analisados": len(rows),
        "Movimentados": sum(row["status"] == "moved" for row in rows),
        "Ignorados": sum(row["status"] in ("skipped", "organized", "conflict", "excluded")
                        for row in rows),
        "Conflitos": sum(row["conflict"] for row in rows),
        "Erros": len(operation["warnings"]) + sum(row["status"] == "error" for row in rows),
        "Categorias criadas": ", ".join(operation["created"]) or "—",
        "Tempo (s)": f'{operation["seconds"]:.2f}',
    }


def export_csv(operation: dict, path: Path) -> None:
    def csv_text(value: str) -> str:
        return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) or (
            value.startswith(("\t", "\r", "\n"))
        ) else value

    with path.open("x", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream, delimiter=";")
        writer.writerow(["Indicador", "Valor"])
        writer.writerows((key, csv_text(str(value))) for key, value in report(operation).items())


class Organizer:
    def __init__(self, storage: Storage | None = None):
        self.storage = storage or Storage()

    def settings(self) -> Settings:
        return Settings(**self.storage.read(SETTINGS, {}))

    def save_settings(self, settings: Settings) -> None:
        self.storage.write(SETTINGS, asdict(settings))

    def history(self) -> list[dict]:
        return self.storage.read(HISTORY, [])

    def _persist(self, records: list[dict]) -> None:
        self.storage.write(HISTORY, records)

    def _root(self, operation: dict) -> Path:
        root = validate_root(Path(operation["root"]), self.storage.path)
        info = root.stat()
        if [info.st_dev, info.st_ino] != operation["root_identity"]:
            raise ValueError("A pasta selecionada foi substituída.")
        return root

    def _recover(self, records: list[dict]) -> None:
        changed = False
        for operation in records:
            for row in operation["files"]:
                if row["status"] == "queued":
                    row.update(status="skipped", detail="Execução interrompida antes deste arquivo.")
                    changed = True
                pending_undo = row.get("undo") == "pending"
                if row["status"] != "pending" and not pending_undo:
                    continue
                changed = True
                state = "error"
                detail = "Execução interrompida. Confira os dois caminhos."
                try:
                    root = self._root(operation)
                    source = relative_path(root, row["source"])
                    target = relative_path(root, row["target"])
                    if pending_undo:
                        source, target = target, source
                    directories(source.parent)
                    directories(target.parent)
                    if not os.path.lexists(source) and fingerprint(target) == row["fingerprint"]:
                        state = "restored" if pending_undo else "moved"
                        detail = ""
                except (OSError, ValueError):
                    pass
                if pending_undo:
                    row.update(undo=state, undo_detail=detail)
                else:
                    row.update(status=state, detail=detail)
        if changed:
            self._persist(records)

    def apply(self, plan: Plan, *, confirmed: bool = False,
              progress: Callable[[int, int], None] | None = None) -> dict:
        if not confirmed:
            raise ValueError("Confirme a prévia para movimentar arquivos.")
        started = time.monotonic()
        operation = {
            "id": uuid4().hex, "date": now(), "root": str(plan.root), "mode": plan.mode,
            "root_identity": list(plan.root_identity),
            "warnings": list(plan.warnings), "created": [], "seconds": 0.0, "files": [],
        }
        root = self._root(operation)
        for entry in plan.entries:
            status = entry.status
            if status == "ready":
                status = "queued" if entry.selected else "excluded"
            elif status == "decision":
                status = "skipped"
            operation["files"].append({
                "source": str(entry.source.relative_to(root)), "target": str(entry.target.relative_to(root)),
                "category": entry.category, "size": entry.size, "status": status,
                "conflict": entry.conflict, "detail": entry.detail,
            })

        with self.storage.lock():
            records = self.history()
            self._recover(records)
            records.insert(0, operation)
            self._persist(records)
            for index, (entry, row) in enumerate(zip(plan.entries, operation["files"]), 1):
                if row["status"] == "queued":
                    try:
                        self._root(operation)
                        directories(entry.source.parent)
                        if stamp(checked_file(entry.source)) != entry.stamp:
                            raise ValueError("O arquivo mudou desde a prévia.")
                        expected = fingerprint(entry.source)
                        if tuple(expected["stamp"]) != entry.stamp:
                            raise ValueError("O arquivo mudou desde a prévia.")
                        directories(entry.target.parent.parent, create=True)
                        try:
                            entry.target.parent.mkdir()
                        except FileExistsError:
                            pass
                        else:
                            operation["created"].append(str(entry.target.parent.relative_to(root)))
                        directories(entry.target.parent)
                    except (OSError, ValueError) as exc:
                        self._failed(row, exc)
                    else:
                        row.update(status="pending", fingerprint=expected)
                        self._persist(records)
                        try:
                            move_exclusive(entry.source, entry.target, expected)
                        except (OSError, ValueError) as exc:
                            self._failed(row, exc)
                        else:
                            row["status"] = "moved"
                    operation["seconds"] = time.monotonic() - started
                    self._persist(records)
                if progress:
                    progress(index, len(plan.entries))
            operation["seconds"] = time.monotonic() - started
            self._persist(records)
        return operation

    @staticmethod
    def _failed(row: dict, exc: Exception) -> None:
        logger.warning("Falha na movimentação de %s: %s", row["source"], exc)
        if isinstance(exc, FileExistsError):
            row.update(status="conflict", conflict=True, detail="Destino ocupado após a prévia.")
        else:
            row.update(status="error", detail=str(exc))

    def undo(self, identifier: str, *, confirmed: bool = False,
             progress: Callable[[int, int], None] | None = None) -> dict:
        if not confirmed:
            raise ValueError("Confirme a restauração.")
        with self.storage.lock():
            records = self.history()
            self._recover(records)
            operation = next((record for record in records if record["id"] == identifier), None)
            if operation is None:
                raise ValueError("Operação não encontrada.")
            root = self._root(operation)
            rows = [row for row in reversed(operation["files"]) if row["status"] == "moved"
                    and row.get("undo") != "restored"]
            result = {"restored": [], "failed": []}
            for index, row in enumerate(rows, 1):
                try:
                    self._root(operation)
                    source = relative_path(root, row["target"])
                    target = relative_path(root, row["source"])
                    directories(source.parent)
                    expected = fingerprint(source)
                    if expected != row["fingerprint"]:
                        raise ValueError("O arquivo no destino foi alterado ou substituído.")
                    directories(target.parent, create=True)
                    if os.path.lexists(target):
                        raise ValueError("O caminho original está ocupado.")
                except (OSError, ValueError) as exc:
                    row.update(undo="error", undo_detail=str(exc))
                else:
                    row.update(undo="pending", undo_detail="")
                    self._persist(records)
                    try:
                        move_exclusive(source, target, expected)
                    except (OSError, ValueError) as exc:
                        row.update(undo="error", undo_detail=str(exc))
                    else:
                        row.update(undo="restored", undo_detail="")
                row["undo_date"] = now()
                self._persist(records)
                result["restored" if row["undo"] == "restored" else "failed"].append(row)
                if progress:
                    progress(index, len(rows))
        return result
