"""Sélection de fichiers multiple, avec le sélecteur natif sous Linux.

Le dialogue Tk sous Linux rend la multi-sélection peu pratique : on utilise
zenity (GTK) ou kdialog (KDE) lorsqu'ils sont présents, sinon Tk.
"""
import os
import shutil
import subprocess
import sys
from tkinter import filedialog

_last_dir = ""


def _clean_env() -> dict:
    """Environnement sans les bibliothèques embarquées par PyInstaller."""
    env = dict(os.environ)
    for key in ("LD_LIBRARY_PATH",):
        orig = env.pop(key + "_ORIG", None)
        if orig is not None:
            env[key] = orig
        else:
            env.pop(key, None)
    return env


def _zenity_cmd(exe: str, title: str, filetypes, start_dir: str) -> list[str]:
    cmd = [exe, "--file-selection", "--multiple", "--separator=\n", f"--title={title}"]
    if start_dir:
        cmd.append(f"--filename={os.path.join(start_dir, '')}")
    for label, patterns in filetypes:
        cmd.append(f"--file-filter={label} | {patterns}")
    return cmd


def _kdialog_cmd(exe: str, title: str, filetypes, start_dir: str) -> list[str]:
    filters = "\n".join(f"{patterns}|{label}" for label, patterns in filetypes)
    return [exe, "--title", title, "--getopenfilename", start_dir or os.path.expanduser("~"),
            filters, "--multiple", "--separate-output"]


def _native_linux(title: str, filetypes, start_dir: str):
    """Liste des chemins, [] si annulé, None si aucun sélecteur natif utilisable."""
    for name, build in (("zenity", _zenity_cmd), ("kdialog", _kdialog_cmd)):
        exe = shutil.which(name)
        if not exe:
            continue
        try:
            res = subprocess.run(build(exe, title, filetypes, start_dir), capture_output=True,
                                 text=True, env=_clean_env())
        except OSError:
            continue
        if res.returncode == 0:
            return [p for p in res.stdout.splitlines() if p.strip()]
        if res.returncode == 1:  # annulation
            return []
    return None


def ask_open_files(parent, title: str, filetypes) -> list[str]:
    """Demande un ou plusieurs fichiers ; renvoie toujours une liste de chemins."""
    global _last_dir
    paths = None
    if sys.platform.startswith("linux"):
        paths = _native_linux(title, filetypes, _last_dir)
    if paths is None:
        kwargs = {"title": title, "filetypes": filetypes}
        if _last_dir:
            kwargs["initialdir"] = _last_dir
        raw = filedialog.askopenfilenames(parent=parent, **kwargs)
        paths = list(parent.tk.splitlist(raw)) if raw else []
    if paths:
        _last_dir = os.path.dirname(os.path.abspath(paths[0]))
    return paths
