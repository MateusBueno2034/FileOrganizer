"""Ponto de entrada da interface de linha de comando."""
import argparse
import logging
import sys
from pathlib import Path

from .operations import Organizer, export_csv, report
from .planner import Plan, build_plan
from .rules import MODES, POLICIES

STATUSES = {
    "ready": "Pronto", "decision": "Decisão necessária", "organized": "Já organizado",
    "error": "Erro", "conflict": "Conflito", "excluded": "Excluído",
    "moved": "Movimentado", "skipped": "Ignorado", "queued": "Em fila", "pending": "Pendente",
}


def parser_for_cli() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Organize arquivos locais com prévia e restauração.")
    parser.add_argument("--verbose", action="store_true", help="Exibe registros de diagnóstico.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, description in (("scan", "Analisa a pasta"), ("organize", "Planeja ou aplica a organização")):
        command = commands.add_parser(name, help=description)
        command.add_argument("path", type=Path, metavar="CAMINHO")
        command.add_argument("--recursive", action="store_true", help="Inclui subpastas.")
        if name == "organize":
            command.add_argument("--mode", default="category", choices=MODES)
            command.add_argument("--conflict", choices=POLICIES, help="Política para nomes repetidos.")
            command.add_argument("--exclude", action="append", default=[], metavar="ARQUIVO",
                                 help="Exclui um caminho relativo da prévia. Pode ser repetido.")
            authorization = command.add_mutually_exclusive_group()
            authorization.add_argument("--dry-run", action="store_true", help="Exibe somente a prévia.")
            authorization.add_argument("--apply", action="store_true", help="Autoriza as movimentações.")
            command.add_argument("--csv", type=Path, help="Exporta indicadores após --apply.")
    commands.add_parser("history", help="Lista operações anteriores.")
    undo = commands.add_parser("undo", help="Restaura uma operação após confirmação.")
    undo.add_argument("id", metavar="IDENTIFICADOR")
    undo.add_argument("--apply", action="store_true", help="Autoriza a restauração sem pergunta.")
    commands.add_parser("gui", help="Abre a interface gráfica.")
    return parser


def print_analysis(plan: Plan) -> None:
    print(f"{len(plan.entries)} arquivo(s) | {plan.size} bytes")
    for category, count in sorted(plan.counts.items()):
        print(f"  {category}: {count}")
    unmatched = [str(entry.source.relative_to(plan.root)) for entry in plan.entries if entry.unmatched]
    print(f"Sem regra: {len(unmatched)}")
    for path in unmatched:
        print(f"  {path}")
    for warning in plan.warnings:
        print(f"Aviso: {warning}")


def print_preview(plan: Plan) -> None:
    for entry in plan.entries:
        status = STATUSES[entry.status] if entry.selected else STATUSES["excluded"]
        print(f"[{status}] {entry.source.relative_to(plan.root)} -> "
              f"{entry.target.relative_to(plan.root)} | {entry.category} | {entry.size} bytes")
        if entry.detail:
            print(f"  {entry.detail}")


def confirm(prompt: str) -> bool:
    try:
        return input(prompt).strip().lower() == "s"
    except EOFError:
        return False


def main(argv: list[str] | None = None) -> int:
    parser = parser_for_cli()
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.ERROR)
    organizer = Organizer()
    try:
        if args.command == "gui":
            from .gui.app import main as gui_main

            gui_main()
            return 0
        if args.command == "history":
            records = organizer.history()
            for operation in records:
                print(f'{operation["id"]} | {operation["date"]} | {operation["mode"]} | '
                      f'{report(operation)["Movimentados"]} movimentado(s) | {operation["root"]}')
            if not records:
                print("Histórico vazio.")
            return 0
        if args.command == "undo":
            if not args.apply and not confirm(f"Restaurar os arquivos da operação {args.id}? [s/N] "):
                print("Restauração cancelada.")
                return 0
            result = organizer.undo(args.id, confirmed=True)
            for row in result["restored"]:
                print(f'Restaurado: {row["source"]}')
            for row in result["failed"]:
                print(f'Falha: {row["source"]} | {row["undo_detail"]}')
            print(f'{len(result["restored"])} restaurado(s), {len(result["failed"])} falha(s).')
            return int(bool(result["failed"]))
        if args.command == "organize" and args.csv and not args.apply:
            parser.error("--csv exige --apply.")
        plan = build_plan(args.path, organizer.settings(), recursive=args.recursive,
                          mode=getattr(args, "mode", "category"),
                          policy=getattr(args, "conflict", None), data=organizer.storage.path)
        print_analysis(plan)
        if args.command == "scan":
            return int(bool(plan.warnings))
        excluded = {Path(path) for path in args.exclude}
        for entry in plan.entries:
            entry.selected = entry.source.relative_to(plan.root) not in excluded
        print_preview(plan)
        if not args.apply:
            return int(bool(plan.warnings or any(entry.status == "error" for entry in plan.entries)))
        for entry in plan.entries:
            if entry.selected and entry.status == "decision":
                if confirm(f'Renomear para "{entry.target.relative_to(plan.root)}"? [s/N] '):
                    entry.status = "ready"
        operation = organizer.apply(plan, confirmed=True)
        print(f'Operação {operation["id"]}')
        for label, value in report(operation).items():
            print(f"{label}: {value}")
        for row in operation["files"]:
            if row["detail"]:
                print(f'{row["source"]}: {row["detail"]}')
        if args.csv:
            export_csv(operation, args.csv)
        return int(bool(report(operation)["Erros"]))
    except (OSError, ValueError, RuntimeError, ImportError, TypeError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
