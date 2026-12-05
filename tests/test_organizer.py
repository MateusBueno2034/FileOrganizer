import os
from datetime import datetime
from pathlib import Path

import pytest

from fileorganizer.operations import Organizer, export_csv, report
from fileorganizer.planner import build_plan
from fileorganizer.rules import Settings
from fileorganizer.storage import Storage


@pytest.fixture
def workspace(tmp_path):
    root = tmp_path / "entrada"
    root.mkdir()
    return root, Organizer(Storage(tmp_path / "dados"))


def put(path: Path, content="fictício") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


@pytest.mark.parametrize(("filename", "category", "unmatched"), [
    ("FOTO.PNG", "Imagens", False), ("foto.png", "Imagens", False),
    ("arquivo", "Outros", True), (".gitignore", "Outros", True),
    ("projeto.py", "Código-fonte", False), ("música.mp3", "Áudios", False),
])
def test_categories(workspace, filename, category, unmatched):
    root, service = workspace
    put(root / filename)
    entry, = build_plan(root, service.settings()).entries
    assert (entry.category, entry.unmatched) == (category, unmatched)


@pytest.mark.parametrize("name", ["../fora", "C:disco", "NUL.txt", ".", "pasta.", "x/y", "outros"])
def test_invalid_category(name):
    with pytest.raises(ValueError):
        Settings({name: ["xyz"]})


def test_custom_rules_persist(workspace):
    root, service = workspace
    service.save_settings(Settings({"Projetos": [".XYZ"]}, "ask", "light"))
    settings = service.settings()
    assert settings.policy == "ask" and settings.theme == "light"
    put(root / "documento.XYZ")
    assert build_plan(root, settings).entries[0].target == root / "Projetos" / "documento.XYZ"
    with pytest.raises(ValueError, match="já está"):
        Settings({"Projetos": ["xyz"], "Documentos": ["XYZ"]})


@pytest.mark.parametrize(("mode", "expected"), [
    ("category", Path("Documentos")), ("extension", Path("pdf")),
    ("date", Path("2022/06")),
])
def test_preview_apply_undo(workspace, mode, expected):
    root, service = workspace
    path = put(root / "relatorio.PDF")
    modified = datetime(2022, 6, 12, 12).timestamp()
    os.utime(path, (modified, modified))
    plan = build_plan(root, service.settings(), mode=mode)
    target = root / expected / path.name
    assert plan.entries[0].target == target
    assert path.is_file() and not target.exists()
    assert not service.storage.path.exists()
    with pytest.raises(ValueError, match="Confirme"):
        service.apply(plan)
    record = service.apply(plan, confirmed=True)
    assert not path.exists()
    assert target.read_bytes() == "fictício".encode()
    assert target.stat().st_mtime == modified
    assert report(record)["Movimentados"] == 1
    assert service.history() == [record]
    assert build_plan(root, service.settings(), mode=mode, recursive=True).entries[0].status == "organized"
    assert len(service.undo(record["id"], confirmed=True)["restored"]) == 1
    assert service.undo(record["id"], confirmed=True) == {"restored": [], "failed": []}
    assert path.exists() and not target.exists()


@pytest.mark.parametrize(("policy", "status"), [
    ("skip", "conflict"), ("rename", "ready"), ("ask", "decision"),
])
def test_collision_policies(workspace, policy, status):
    root, service = workspace
    original = put(root / "arquivo.pdf", "novo")
    existing = put(root / "Documentos" / original.name, "anterior")
    put(existing.with_name("arquivo (1).pdf"))
    entry, = (plan := build_plan(root, service.settings(), policy=policy)).entries
    assert entry.status == status
    if policy != "skip":
        assert entry.target.name == "arquivo (2).pdf"
    result = service.apply(plan, confirmed=True)
    assert existing.read_text() == "anterior"
    assert report(result)["Conflitos"] == 1
    assert original.exists() == (policy != "rename")


def test_plan_reserves_duplicate_destinations(workspace):
    root, service = workspace
    put(root / "A" / "arquivo.txt")
    put(root / "B" / "arquivo.txt")
    assert build_plan(root, service.settings()).entries == []
    plan = build_plan(root, service.settings(), recursive=True)
    assert {entry.target.name for entry in plan.entries} == {"arquivo.txt", "arquivo (1).txt"}
    plan.entries[0].selected = False
    result = service.apply(plan, confirmed=True)
    assert report(result)["Movimentados"] == report(result)["Ignorados"] == 1


def test_late_collision_and_partial_failure(workspace):
    root, service = workspace
    sources = [put(root / name) for name in ("a.pdf", "b.pdf", "c.pdf")]
    plan = build_plan(root, service.settings())
    occupied = put(root / "Documentos" / "b.pdf", "preservar")
    sources[2].unlink()
    result = service.apply(plan, confirmed=True)
    assert [row["status"] for row in result["files"]] == ["moved", "conflict", "error"]
    assert sources[1].exists() and occupied.read_text() == "preservar"
    assert len(service.undo(result["id"], confirmed=True)["restored"]) == 1
    assert sources[0].exists()


@pytest.mark.parametrize("scenario", ["changed", "missing", "occupied"])
def test_undo_conflicts(workspace, scenario):
    root, service = workspace
    path = put(root / "arquivo.txt", "abc")
    plan = build_plan(root, service.settings())
    result = service.apply(plan, confirmed=True)
    target = plan.entries[0].target
    if scenario == "changed":
        info = target.stat()
        target.write_text("xyz")
        os.utime(target, ns=(info.st_atime_ns, info.st_mtime_ns))
    elif scenario == "missing":
        target.unlink()
    else:
        put(path, "ocupado")
    restored = service.undo(result["id"], confirmed=True)
    assert len(restored["failed"]) == 1 and not restored["restored"]
    if scenario == "occupied":
        assert path.read_text() == "ocupado"
        path.unlink()
        assert service.undo(result["id"], confirmed=True)["restored"]


def test_protected_and_invalid_paths(workspace):
    root, service = workspace
    with pytest.raises(FileNotFoundError):
        build_plan(root / "inexistente", Settings())
    for path in (Path(root.anchor), Path.home()):
        with pytest.raises(ValueError, match="protegida"):
            build_plan(path, Settings())
    service.save_settings(Settings())
    with pytest.raises(ValueError, match="protegida"):
        build_plan(service.storage.path, Settings(), data=service.storage.path)


def test_symlink_ignored_and_destination_rejected(workspace):
    root, service = workspace
    outside = root.parent / "outro"
    original = put(outside / "remoto.txt")
    try:
        (root / "atalho.txt").symlink_to(original)
        (root / "Documentos").symlink_to(outside, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"Links simbólicos indisponíveis: {exc}")
    source = put(root / "relatorio.txt")
    plan = build_plan(root, service.settings(), recursive=True)
    assert len(plan.warnings) == 2
    assert [entry.status for entry in plan.entries] == ["error"]
    service.apply(plan, confirmed=True)
    assert source.exists() and set(outside.iterdir()) == {original}


@pytest.mark.skipif(os.name != "nt", reason="Junctions são específicas do Windows.")
def test_junction_created_after_preview(workspace):
    from _winapi import CreateJunction

    root, service = workspace
    source = put(root / "relatorio.txt")
    outside = root.parent / "outro"
    outside.mkdir()
    plan = build_plan(root, Settings())
    destination = root / "Documentos"
    CreateJunction(str(outside), str(destination))
    try:
        result = service.apply(plan, confirmed=True)
        assert report(result)["Erros"] == 1
        assert source.exists() and not list(outside.iterdir())
        assert build_plan(root, Settings(), recursive=True).warnings
    finally:
        destination.rmdir()


def test_locked_file_preserves_source_and_continues(workspace, monkeypatch):
    root, service = workspace
    blocked = put(root / "bloqueado.txt")
    put(root / "livre.txt")
    original_link = os.link

    def link(source, target, **options):
        if source == blocked:
            raise PermissionError("Arquivo bloqueado")
        return original_link(source, target, **options)

    monkeypatch.setattr(os, "link", link)
    operation = service.apply(build_plan(root, Settings()), confirmed=True)
    assert [row["status"] for row in operation["files"]] == ["error", "moved"]
    assert blocked.is_file() and (root / "Documentos" / "livre.txt").is_file()


def test_recover_interrupted_write(workspace, monkeypatch):
    root, service = workspace
    source = put(root / "relatorio.txt")
    second = put(root / "segundo.txt")
    plan = build_plan(root, service.settings())
    original = service._persist

    def interrupted(records):
        if records[0]["files"][0]["status"] == "moved":
            raise OSError("Falha simulada de gravação")
        original(records)

    with monkeypatch.context() as patch:
        patch.setattr(service, "_persist", interrupted)
        with pytest.raises(OSError, match="simulada"):
            service.apply(plan, confirmed=True)
    operation, = service.history()
    assert operation["files"][0]["status"] == "pending"
    assert not source.exists() and second.exists()
    assert service.undo(operation["id"], confirmed=True)["restored"]
    assert source.exists()
    assert service.history()[0]["files"][1]["status"] == "skipped"


def test_csv_has_only_summary_and_never_overwrites(workspace):
    root, service = workspace
    put(root / "arquivo-privado.txt")
    operation = service.apply(build_plan(root, Settings()), confirmed=True)
    target = root.parent / "relatorio.csv"
    export_csv(operation, target)
    csv = target.read_text(encoding="utf-8-sig")
    assert "Movimentados;1" in csv
    assert "arquivo-privado" not in csv and str(root) not in csv
    with pytest.raises(FileExistsError):
        export_csv(operation, target)
