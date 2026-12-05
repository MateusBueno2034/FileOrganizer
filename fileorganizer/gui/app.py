"""Janela principal e coordenação de tarefas em segundo plano."""
import sys
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
from tkinter import filedialog, messagebox

import customtkinter as ctk

from ..cli import STATUSES
from ..operations import Organizer, export_csv, report
from ..planner import Entry, Plan, build_plan
from ..rules import FALLBACK, Settings
from .widgets import BACKGROUND, MUTED, SURFACE, Table, button, format_size, style_tables

MODES = {"Categoria": "category", "Extensão": "extension", "Data de modificação": "date"}
POLICIES = {"Renomear automaticamente": "rename", "Ignorar": "skip", "Perguntar": "ask"}
THEMES = {"Escuro": "dark", "Claro": "light"}
PAGES = ("Visão geral", "Organização", "Histórico", "Configurações")


class App(ctk.CTk):
    def __init__(self, organizer: Organizer | None = None):
        if sys.platform == "win32":
            from ctypes import windll

            windll.shell32.SetCurrentProcessExplicitAppUserModelID("FileOrganizer.Desktop")
        super().__init__()
        self.title("FileOrganizer")
        if sys.platform == "win32":
            icon = Path(__file__).with_name("assets") / "fileorganizer.ico"
            self.iconbitmap(default=str(icon))
            self.iconbitmap(str(icon))
        self.geometry("1200x800")
        self.minsize(820, 620)
        self.organizer = organizer or Organizer()
        self.plan: Plan | None = None
        self.last_operation: dict | None = None
        self.records: list[dict] = []
        self.folder: Path | None = None
        self.busy = False
        self.events: Queue = Queue()
        self.status = ctk.StringVar(value="Selecione uma pasta para começar.")
        self.protocol("WM_DELETE_WINDOW", self.close)
        try:
            self.settings = self.organizer.settings()
        except (OSError, ValueError, TypeError) as exc:
            self.settings = Settings()
            self.after(100, lambda error=str(exc): self.error(error))
        self.set_theme(self.settings.theme)
        self.configure(fg_color=BACKGROUND)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        sidebar = ctk.CTkFrame(self, width=190, corner_radius=0, fg_color=SURFACE)
        sidebar.grid(row=0, column=0, sticky="ns")
        ctk.CTkLabel(sidebar, text="FileOrganizer", font=("Segoe UI", 23, "bold")).pack(
            anchor="w", padx=20, pady=(24, 28))
        self.navigation = {}
        for name in PAGES:
            item = button(sidebar, name, lambda page=name: self.show(page), width=154, anchor="w")
            item.pack(fill="x", padx=16, pady=4)
            self.navigation[name] = item

        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.grid(row=0, column=1, sticky="nsew", padx=24, pady=(20, 0))
        self.pages = {name: ctk.CTkFrame(self.content, fg_color="transparent") for name in PAGES}
        footer = ctk.CTkFrame(self, corner_radius=0, fg_color=SURFACE)
        footer.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(12, 0))
        ctk.CTkLabel(footer, textvariable=self.status, text_color=MUTED, anchor="w").pack(
            side="left", padx=20, pady=9)
        self.progress = ctk.CTkProgressBar(footer, width=140)
        self.progress.pack(side="right", padx=20)
        self.progress.set(0)

        self.build_overview()
        self.build_preview()
        self.build_history()
        self.build_settings()
        self.show(PAGES[0])
        self.after(40, self.poll)

    def set_theme(self, theme: str) -> None:
        ctk.set_appearance_mode(theme)
        style_tables(theme)

    def heading(self, parent, title: str) -> None:
        ctk.CTkLabel(parent, text=title, font=("Segoe UI", 30, "bold")).pack(
            anchor="w", pady=(0, 15))

    def toolbar(self, parent):
        bar = ctk.CTkFrame(parent, fg_color="transparent")
        bar.pack(fill="x", pady=(0, 12))
        return bar

    def show(self, name: str) -> None:
        if self.busy:
            return
        for page in self.pages.values():
            page.pack_forget()
        for label, item in self.navigation.items():
            item.configure(state="disabled" if label == name else "normal")
        self.pages[name].pack(fill="both", expand=True)
        if name == "Histórico":
            self.refresh_history()

    def build_overview(self) -> None:
        page = self.pages[PAGES[0]]
        self.heading(page, PAGES[0])
        folder_bar = self.toolbar(page)
        self.folder_label = ctk.CTkLabel(folder_bar, text="Nenhuma pasta selecionada",
                                         font=("Segoe UI", 14), anchor="w")
        self.folder_label.pack(side="left", padx=(0, 12))
        button(folder_bar, "Selecionar pasta", self.select_folder).pack(side="right")

        controls = self.toolbar(page)
        self.mode = ctk.StringVar(value="Categoria")
        self.recursive = ctk.BooleanVar(value=False)
        self.mode_control = ctk.CTkOptionMenu(controls, values=list(MODES), variable=self.mode,
                                             width=175, command=lambda _: self.invalidate())
        self.mode_control.pack(side="left", padx=(0, 14))
        self.recursive_control = ctk.CTkCheckBox(controls, text="Incluir subpastas",
                                               variable=self.recursive, command=self.invalidate)
        self.recursive_control.pack(side="left")
        button(controls, "Analisar pasta", self.scan, primary=True).pack(side="right")
        self.metrics = []
        cards = self.toolbar(page)
        for column, label in enumerate(("Arquivos analisados", "Tamanho total", "Categorias", "Sem regra")):
            cards.grid_columnconfigure(column, weight=1, uniform="metric")
            card = ctk.CTkFrame(cards, fg_color=SURFACE)
            card.grid(row=0, column=column, sticky="ew", padx=(0, 8))
            ctk.CTkLabel(card, text=label, text_color=MUTED).pack(anchor="w", padx=12, pady=(8, 0))
            value = ctk.CTkLabel(card, text="—", font=("Segoe UI", 23, "bold"))
            value.pack(anchor="w", padx=12, pady=(0, 8))
            self.metrics.append(value)

        self.analysis = Table(page, [("Categoria ou arquivo sem regra", 360), ("Quantidade", 110)])
        self.analysis.pack(fill="both", expand=True)

    def build_preview(self) -> None:
        page = self.pages[PAGES[1]]
        self.heading(page, PAGES[1])
        actions = self.toolbar(page)
        button(actions, "Alternar inclusão", self.toggle, width=126).pack(side="left", padx=(0, 8))
        button(actions, "Exportar CSV", self.export, width=105).pack(side="left", padx=(0, 8))
        button(actions, "Organizar arquivos", self.apply, primary=True).pack(side="right")
        self.summary = ctk.CTkLabel(page, text="Analise uma pasta para preparar a prévia.",
                                    anchor="w", justify="left", text_color=MUTED)
        self.summary.pack(fill="x", pady=(0, 10))
        self.preview = Table(page, [("Arquivo", 150), ("Local atual", 125), ("Destino planejado", 210),
                                    ("Categoria", 100), ("Tamanho", 75), ("Situação", 130)], multi=True)
        self.preview.pack(fill="both", expand=True)
        self.preview.tree.bind("<<TreeviewSelect>>", self.preview_detail)
        self.detail = ctk.CTkLabel(page, text="", anchor="w", justify="left", text_color=MUTED)
        self.detail.pack(fill="x", pady=(6, 0))
        self.preview.tree.bind("<space>", lambda _: self.toggle())

    def build_history(self) -> None:
        page = self.pages[PAGES[2]]
        self.heading(page, PAGES[2])
        bar = self.toolbar(page)
        button(bar, "Ver detalhes", self.history_details).pack(side="left", padx=(0, 8))
        button(bar, "Desfazer operação", self.undo, primary=True).pack(side="right")
        self.history_table = Table(page, [("Data e hora", 165), ("Pasta", 185), ("Modo", 135),
                                          ("Movimentados", 105), ("Restaurados", 100)])
        self.history_table.pack(fill="both", expand=True)

    def build_settings(self) -> None:
        page = self.pages[PAGES[3]]
        self.heading(page, PAGES[3])
        bar = self.toolbar(page)
        policy_name = next(k for k, v in POLICIES.items() if v == self.settings.policy)
        theme_name = next(k for k, v in THEMES.items() if v == self.settings.theme)
        self.policy = ctk.StringVar(value=policy_name)
        self.theme = ctk.StringVar(value=theme_name)
        ctk.CTkOptionMenu(bar, values=list(POLICIES), variable=self.policy, width=205,
                          command=lambda _: self.save_preferences()).pack(side="left", padx=(0, 10))
        ctk.CTkOptionMenu(bar, values=list(THEMES), variable=self.theme, width=110,
                          command=lambda _: self.save_preferences()).pack(side="left")
        actions = self.toolbar(page)
        for label, action in (("Adicionar categoria", lambda: self.edit_category(False)),
                              ("Editar categoria", lambda: self.edit_category(True)),
                              ("Remover categoria", self.remove_category)):
            button(actions, label, action).pack(side="left", padx=(0, 8))
        self.categories = Table(page, [("Categoria", 165), ("Extensões", 520)])
        self.categories.pack(fill="both", expand=True)
        self.refresh_categories()

    def select_folder(self) -> None:
        if self.busy:
            return
        selected = filedialog.askdirectory(parent=self, mustexist=True)
        if selected:
            self.set_folder(Path(selected))

    def set_folder(self, path: Path) -> None:
        self.folder = path
        self.folder_label.configure(text=path.name)
        self.invalidate()

    def invalidate(self) -> None:
        self.plan = None
        self.preview.clear()
        self.analysis.clear()
        for metric in self.metrics:
            metric.configure(text="—")
        self.detail.configure(text="")
        self.summary.configure(text="Analise a pasta para preparar uma nova prévia.")

    def scan(self) -> None:
        if self.busy:
            return
        if self.folder is None:
            self.error("Selecione uma pasta primeiro.")
            return
        folder, settings = self.folder, self.settings
        mode, recursive = MODES[self.mode.get()], self.recursive.get()
        self.run("Analisando a pasta…", lambda _: build_plan(
            folder, settings, mode=mode, recursive=recursive, data=self.organizer.storage.path
        ), self.show_plan)

    def show_plan(self, plan: Plan) -> None:
        self.plan = plan
        unmatched = [entry for entry in plan.entries if entry.unmatched]
        for metric, value in zip(self.metrics, (len(plan.entries), format_size(plan.size),
                                                len(plan.counts), len(unmatched))):
            metric.configure(text=str(value))
        self.analysis.clear()
        for index, (category, count) in enumerate(sorted(plan.counts.items())):
            self.analysis.add(f"category-{index}", (category, count))
        for index, entry in enumerate(unmatched):
            self.analysis.add(f"unmatched-{index}", (str(entry.source.relative_to(plan.root)), "Sem regra"))
        for index, warning in enumerate(plan.warnings):
            self.analysis.add(f"warning-{index}", (warning, "Aviso"))
        self.preview.clear()
        self.detail.configure(text="")
        for index, entry in enumerate(plan.entries):
            location = entry.source.parent.relative_to(plan.root)
            self.preview.add(str(index), (
                entry.source.name, "Pasta selecionada" if not location.parts else str(location),
                str(entry.target.relative_to(plan.root)), entry.category, format_size(entry.size),
                self.entry_status(entry),
            ))
        count = sum(entry.status in ("ready", "decision") for entry in plan.entries)
        self.summary.configure(text=f"{count} arquivo(s) para revisar · "
                                    f"{sum(entry.conflict for entry in plan.entries)} conflito(s)")
        self.status.set(f"Análise concluída · {len(plan.entries)} arquivo(s)")
        self.show("Organização")

    def preview_detail(self, _event=None) -> None:
        selected = self.preview.tree.selection()
        if self.plan and selected:
            entry = self.plan.entries[int(selected[0])]
            self.detail.configure(text=entry.detail or
                                  f"{entry.source.relative_to(self.plan.root)} → "
                                  f"{entry.target.relative_to(self.plan.root)}")

    def toggle(self) -> None:
        if self.busy or self.plan is None:
            return
        for key in self.preview.tree.selection():
            entry = self.plan.entries[int(key)]
            if entry.status in ("ready", "decision"):
                entry.selected = not entry.selected
                self.preview.tree.set(key, "Situação", self.entry_status(entry))

    @staticmethod
    def entry_status(entry: Entry) -> str:
        if not entry.selected:
            return STATUSES["excluded"]
        if entry.conflict and entry.status == "ready":
            return "Renomear"
        return STATUSES[entry.status]

    def apply(self) -> None:
        if self.busy or self.plan is None:
            return
        plan = self.plan
        for key, entry in enumerate(plan.entries):
            if entry.selected and entry.status == "decision":
                entry.selected = messagebox.askyesno(
                    "Conflito de nomes", f'Movimentar para "{entry.target.relative_to(plan.root)}"?',
                    parent=self,
                )
                entry.status = "ready" if entry.selected else "skipped"
                self.preview.tree.set(str(key), "Situação", STATUSES[entry.status])
        count = sum(entry.selected and entry.status == "ready" for entry in plan.entries)
        if count == 0:
            self.status.set("Nenhum arquivo selecionado para movimentação.")
        elif messagebox.askyesno("Confirmar organização", f"Movimentar {count} arquivo(s) conforme a prévia?",
                                 parent=self):
            self.run("Organizando arquivos…", lambda progress: self.organizer.apply(
                plan, confirmed=True, progress=progress), self.show_result)

    def show_result(self, operation: dict) -> None:
        self.last_operation = operation
        self.plan = None
        for index, row in enumerate(operation["files"]):
            self.preview.tree.set(str(index), "Situação", STATUSES[row["status"]])
        totals = report(operation)
        self.summary.configure(text="   ·   ".join(f"{key}  {totals[key]}" for key in
                                                   ("Analisados", "Movimentados", "Ignorados",
                                                    "Conflitos", "Erros")))
        self.detail.configure(text=f'Categorias criadas  {totals["Categorias criadas"]}   ·   '
                                   f'Tempo  {totals["Tempo (s)"]} s')
        self.status.set("Organização concluída. Consulte o histórico para ver os detalhes.")

    def export(self) -> None:
        if self.busy or self.last_operation is None:
            return
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".csv",
                                            filetypes=[("CSV", "*.csv")], initialfile="relatorio.csv")
        if path:
            try:
                export_csv(self.last_operation, Path(path))
                self.status.set("Relatório CSV exportado.")
            except (OSError, ValueError) as exc:
                self.error(str(exc))

    def refresh_history(self) -> None:
        try:
            self.records = self.organizer.history()
            self.history_table.clear()
            for operation in self.records:
                self.history_table.add(operation["id"], (
                    operation["date"][:19].replace("T", " "), Path(operation["root"]).name,
                    next((name for name, mode in MODES.items() if mode == operation["mode"]),
                         operation["mode"]), report(operation)["Movimentados"],
                    sum(row.get("undo") == "restored" for row in operation["files"]),
                ))
        except (OSError, ValueError) as exc:
            self.error(str(exc))

    def selected_operation(self) -> dict | None:
        selected = self.history_table.tree.selection()
        return next((record for record in self.records if selected and record["id"] == selected[0]), None)

    def history_details(self) -> None:
        operation = self.selected_operation()
        if self.busy or operation is None:
            return
        window = ctk.CTkToplevel(self)
        window.title("Detalhes da operação")
        window.geometry("760x500")
        area = ctk.CTkTextbox(window, wrap="word", font=("Segoe UI", 13))
        area.pack(fill="both", expand=True, padx=14, pady=14)
        area.insert("end", f'{operation["id"]}\n{operation["root"]}\n\n')
        for label, value in report(operation).items():
            area.insert("end", f"{label}: {value}\n")
        for warning in operation["warnings"]:
            area.insert("end", f"\nAviso: {warning}")
        for row in operation["files"]:
            area.insert("end", f'\n\n{STATUSES[row["status"]]} · {row["source"]} → {row["target"]}')
            if row["detail"]:
                area.insert("end", f'\n{row["detail"]}')
            if row.get("undo") == "restored":
                area.insert("end", "\nRestaurado.")
            elif row.get("undo"):
                area.insert("end", f'\nRestauração: {row.get("undo_detail") or "pendente"}')
        area.configure(state="disabled")

    def undo(self) -> None:
        operation = self.selected_operation()
        if self.busy or operation is None:
            return
        if messagebox.askyesno("Confirmar restauração", "Restaurar os arquivos desta operação?",
                               parent=self):
            self.run("Restaurando arquivos…", lambda progress: self.organizer.undo(
                operation["id"], confirmed=True, progress=progress), self.show_undo)

    def show_undo(self, result: dict) -> None:
        self.invalidate()
        self.refresh_history()
        restored, failed = result["restored"], result["failed"]
        self.status.set(f"{len(restored)} restaurado(s) · {len(failed)} falha(s)")
        if failed:
            messagebox.showwarning("Restauração", self.status.get() +
                                   ". Consulte os detalhes no histórico.", parent=self)

    def refresh_categories(self) -> None:
        self.categories.clear()
        for category, extensions in self.settings.categories.items():
            self.categories.add(category, (category, ", ".join(extensions)))

    def save_preferences(self, categories: dict | None = None) -> bool:
        if self.busy:
            return False
        try:
            updated = Settings(self.settings.categories if categories is None else categories,
                               POLICIES[self.policy.get()], THEMES[self.theme.get()])
            self.organizer.save_settings(updated)
        except (OSError, ValueError) as exc:
            self.error(str(exc))
            return False
        self.settings = updated
        self.set_theme(updated.theme)
        self.refresh_categories()
        self.invalidate()
        self.status.set("Configurações salvas.")
        return True

    def edit_category(self, editing: bool) -> None:
        selection = self.categories.tree.selection()
        if self.busy or (editing and not selection):
            return
        old = selection[0] if editing else None
        window = ctk.CTkToplevel(self)
        window.title("Editar categoria" if editing else "Adicionar categoria")
        window.geometry("460x245")
        window.transient(self)
        window.grab_set()
        name = ctk.CTkEntry(window, placeholder_text="Nome da categoria")
        name.pack(fill="x", padx=18, pady=(18, 10))
        extensions = ctk.CTkEntry(window, placeholder_text="Extensões separadas por vírgula")
        extensions.pack(fill="x", padx=18, pady=(0, 10))
        ctk.CTkLabel(window, text="Exemplo de extensões: png, jpg, webp", text_color=MUTED).pack()
        if old:
            name.insert(0, old)
            extensions.insert(0, ", ".join(self.settings.categories[old]))
        if old == FALLBACK:
            name.configure(state="disabled")

        def save() -> None:
            category = name.get().strip()
            updated = dict(self.settings.categories)
            if category in updated and category != old:
                self.error("Já existe uma categoria com esse nome.", window)
                return
            if old:
                del updated[old]
            updated[category] = [item.strip() for item in extensions.get().split(",") if item.strip()]
            if self.save_preferences(updated):
                window.destroy()

        button(window, "Salvar categoria", save, primary=True).pack(pady=10)

    def remove_category(self) -> None:
        selection = self.categories.tree.selection()
        if self.busy or not selection:
            return
        category = selection[0]
        if category == FALLBACK:
            self.error("Outros é a categoria padrão para arquivos sem regra.")
        elif messagebox.askyesno("Remover categoria", f'Remover a regra "{category}"?', parent=self):
            updated = dict(self.settings.categories)
            del updated[category]
            self.save_preferences(updated)

    def close(self) -> None:
        if self.busy:
            self.status.set("Aguarde a conclusão da operação para fechar.")
        else:
            self.destroy()

    def error(self, message: str, parent=None) -> None:
        messagebox.showerror("FileOrganizer", message, parent=parent or self)

    def run(self, label, work, done) -> None:
        self.busy = True
        self.mode_control.configure(state="disabled")
        self.recursive_control.configure(state="disabled")
        self.status.set(label)
        self.progress.configure(mode="indeterminate")
        self.progress.start()

        def worker():
            try:
                result = work(lambda step, total: self.events.put(("progress", (step, total))))
                self.events.put(("done", (done, result)))
            except Exception as exc:
                self.events.put(("error", str(exc)))

        Thread(target=worker, daemon=True).start()

    def poll(self) -> None:
        latest = None
        try:
            for _ in range(500):
                kind, data = self.events.get_nowait()
                if kind == "progress":
                    latest = data
                    continue
                self.busy = False
                self.mode_control.configure(state="normal")
                self.recursive_control.configure(state="normal")
                self.progress.stop()
                self.progress.configure(mode="determinate")
                self.progress.set(1 if kind == "done" else 0)
                latest = None
                if kind == "done":
                    callback, result = data
                    callback(result)
                else:
                    self.status.set("A operação foi interrompida.")
                    self.error(data)
        except Empty:
            pass
        if latest:
            self.progress.stop()
            self.progress.configure(mode="determinate")
            self.progress.set(latest[0] / latest[1])
        self.after(40, self.poll)


def main() -> None:
    App().mainloop()
