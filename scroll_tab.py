"""Onglet défilant : une barre fine apparaît à droite seulement si le contenu dépasse."""
import tkinter as tk
from tkinter import ttk

THIN_STYLE = "KLM.Thin.Vertical.TScrollbar"

# Widgets qui gèrent eux-mêmes la molette : on ne fait pas défiler l'onglet à leur place
_SELF_SCROLLING = {"Text", "Listbox", "Treeview", "TCombobox", "TSpinbox", "Spinbox"}


def setup_thin_scrollbar_style(style: ttk.Style) -> None:
    """Barre verticale fine, sans flèches."""
    try:
        style.layout(THIN_STYLE, [
            ("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
                ("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"}),
            ]}),
        ])
        style.configure(THIN_STYLE, arrowsize=8, width=8, borderwidth=0, gripcount=0)
    except tk.TclError:
        pass


def theme_thin_scrollbar(style: ttk.Style, trough: str, thumb: str) -> None:
    try:
        style.configure(THIN_STYLE, troughcolor=trough, background=thumb,
                        bordercolor=trough, lightcolor=thumb, darkcolor=thumb)
        style.map(THIN_STYLE, background=[("active", thumb)])
    except tk.TclError:
        pass


class ScrollableTab:
    """outer : à ajouter au Notebook ; inner : parent du contenu de l'onglet."""

    def __init__(self, master):
        self.outer = ttk.Frame(master)
        self.canvas = tk.Canvas(self.outer, highlightthickness=0, borderwidth=0)
        self.scrollbar = ttk.Scrollbar(self.outer, orient="vertical", command=self.canvas.yview,
                                       style=THIN_STYLE)
        self.inner = ttk.Frame(self.canvas)
        self._window = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.outer.rowconfigure(0, weight=1)
        self.outer.columnconfigure(0, weight=1)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.scrollbar.grid(row=0, column=1, sticky="ns")
        self.scrollbar.grid_remove()
        self._visible = False
        self._pending = False

        self.inner.bind("<Configure>", self._schedule, add="+")
        self.canvas.bind("<Configure>", self._schedule, add="+")

    def set_background(self, color: str) -> None:
        self.canvas.configure(bg=color)

    def _schedule(self, _event=None):
        if not self._pending:
            self._pending = True
            self.canvas.after_idle(self._update)

    def _update(self):
        self._pending = False
        width = self.canvas.winfo_width()
        height = self.canvas.winfo_height()
        needed = self.inner.winfo_reqheight()
        # Le contenu occupe au moins toute la hauteur (les zones extensibles restent pleines)
        self.canvas.itemconfigure(self._window, width=width, height=max(needed, height))
        self.canvas.configure(scrollregion=(0, 0, width, max(needed, height)))
        overflow = needed > height + 1
        if overflow != self._visible:
            self._visible = overflow
            if overflow:
                self.scrollbar.grid()
            else:
                self.scrollbar.grid_remove()
                self.canvas.yview_moveto(0)

    def contains(self, widget) -> bool:
        while widget is not None:
            if widget is self.inner or widget is self.canvas:
                return True
            widget = getattr(widget, "master", None)
        return False

    def on_wheel(self, event) -> None:
        if not self._visible:
            return
        if getattr(event, "num", None) == 4 or getattr(event, "delta", 0) > 0:
            self.canvas.yview_scroll(-1, "units")
        elif getattr(event, "num", None) == 5 or getattr(event, "delta", 0) < 0:
            self.canvas.yview_scroll(1, "units")


def install_wheel(root, tabs) -> None:
    """Molette globale : fait défiler l'onglet survolé (sauf widgets défilants)."""
    def handler(event):
        widget = event.widget
        if not isinstance(widget, tk.Misc):
            return  # widgets Tcl (dialogues natifs)
        try:
            if widget.winfo_class() in _SELF_SCROLLING:
                return
        except tk.TclError:
            return
        for tab in tabs:
            if tab.contains(widget):
                tab.on_wheel(event)
                return

    for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
        root.bind_all(seq, handler, add="+")
