"""Sélection de fichiers multiple (dialogue Tk), commune aux onglets.

Multi-sélection : Ctrl + clic (ajout/retrait) ou Maj + clic (plage).
"""
import os
from tkinter import filedialog

_last_dir = ""


def ask_open_files(parent, title: str, filetypes) -> list[str]:
    """Demande un ou plusieurs fichiers ; renvoie toujours une liste de chemins."""
    global _last_dir
    kwargs = {"title": title, "filetypes": filetypes}
    if _last_dir and os.path.isdir(_last_dir):
        kwargs["initialdir"] = _last_dir
    raw = filedialog.askopenfilenames(parent=parent, **kwargs)
    # Selon les versions de Tk, le résultat peut être une chaîne Tcl à découper
    paths = [p for p in parent.tk.splitlist(raw) if p] if raw else []
    if paths:
        _last_dir = os.path.dirname(os.path.abspath(paths[0]))
    return paths
