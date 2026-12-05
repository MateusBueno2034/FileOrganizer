"""Componentes compartilhados da interface."""
import tkinter.ttk as ttk

import customtkinter as ctk

SURFACE = ("#ffffff", "#1c232f")
BACKGROUND = ("#edf2f8", "#131923")
MUTED = ("#45566c", "#a5b5cc")
BLUE = ("#215dc2", "#285fce")


def format_size(size: int) -> str:
    value = float(size)
    for unit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if value < 1024 or unit == "TiB":
            return f"{size} B" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return str(size)


def style_tables(theme: str) -> None:
    dark = theme == "dark"
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("Organizer.Treeview", background=SURFACE[dark], fieldbackground=SURFACE[dark],
                    foreground="#e3ecfb" if dark else "#18283d", borderwidth=0,
                    rowheight=34, font=("Segoe UI", 10))
    style.configure("Organizer.Treeview.Heading", background="#263244" if dark else "#e3ebf6",
                    foreground="#dde8f9" if dark else "#263852", relief="flat",
                    padding=(7, 9), font=("Segoe UI", 10, "bold"))
    style.map("Organizer.Treeview", background=[("selected", BLUE[dark])],
              foreground=[("selected", "white")])
    style.map("Organizer.Treeview.Heading", background=[("active", "#34445c" if dark else "#cfddf0")])


class Table(ctk.CTkFrame):
    def __init__(self, parent, columns: list[tuple[str, int]], *, multi: bool = False):
        super().__init__(parent, fg_color=SURFACE)
        keys = [name for name, _ in columns]
        self.tree = ttk.Treeview(self, columns=keys, show="headings", style="Organizer.Treeview",
                                 selectmode="extended" if multi else "browse")
        for name, width in columns:
            self.tree.heading(name, text=name, anchor="w")
            self.tree.column(name, width=width, minwidth=65, anchor="w")
        ybar = ctk.CTkScrollbar(self, command=self.tree.yview, width=13)
        xbar = ctk.CTkScrollbar(self, command=self.tree.xview, height=13, orientation="horizontal")
        self.tree.configure(yscrollcommand=ybar.set, xscrollcommand=xbar.set)
        self.tree.grid(row=0, column=0, sticky="nsew", padx=(8, 0), pady=(8, 0))
        ybar.grid(row=0, column=1, sticky="ns", padx=3, pady=(8, 0))
        xbar.grid(row=1, column=0, sticky="ew", padx=8, pady=3)
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

    def clear(self) -> None:
        self.tree.delete(*self.tree.get_children())

    def add(self, key: str, values: tuple) -> None:
        self.tree.insert("", "end", iid=key, values=values)


def button(parent, label, command, *, primary=False, **kwargs):
    return ctk.CTkButton(parent, text=label, command=command, height=36, corner_radius=7,
                         fg_color=BLUE if primary else ("#dce6f3", "#2c394d"),
                         hover_color=("#164fae", "#3876ec") if primary else ("#c9d8ec", "#394a63"),
                         text_color="white" if primary else ("#253751", "#e0eafb"), **kwargs)
