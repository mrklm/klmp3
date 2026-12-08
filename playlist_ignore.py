"""Exclusion de titres d'une playlist YouTube (bouton « Ignorer »)."""
import tkinter as tk
from tkinter import ttk


def entries_from_info(info: dict) -> list[tuple[int, str]]:
    """Liste (position dans la playlist, titre) depuis une extraction « flat »."""
    result = []
    for index, entry in enumerate(info.get("entries") or [], 1):
        entry = entry or {}
        title = (entry.get("title") or "").strip() or f"Vidéo {entry.get('id') or index}"
        result.append((index, title))
    return result


def build_playlist_items(excluded, count: int, open_end: bool) -> str:
    """Positions 1..count sans les exclues, en plages yt-dlp (« 1:2,4:10 »).

    open_end ajoute la suite de la playlist au-delà de count (« 11: »).
    """
    excluded = set(excluded)
    ranges, start = [], None
    for i in range(1, count + 2):
        keep = i <= count and i not in excluded
        if keep and start is None:
            start = i
        elif not keep and start is not None:
            ranges.append(str(start) if start == i - 1 else f"{start}:{i - 1}")
            start = None
    if open_end:
        ranges.append(f"{count + 1}:")
    return ",".join(ranges)


def ask_excluded(parent, entries, excluded, colors: dict):
    """Fenêtre de sélection ; renvoie l'ensemble des positions exclues, ou None si annulé."""
    bg = colors.get("BG", "#202020")
    win = tk.Toplevel(parent)
    win.title("Ignorer des titres")
    win.configure(bg=bg)
    win.transient(parent)
    win.geometry("560x520")
    win.minsize(380, 300)

    result = {"value": None}
    variables = [(index, tk.BooleanVar(master=win, value=index not in excluded)) for index, _ in entries]

    top = ttk.Frame(win)
    top.pack(fill="x", padx=10, pady=(10, 6))
    ttk.Label(top, text="Décochez les titres à ne pas télécharger :").pack(side="left")
    count_var = tk.StringVar(master=win)
    ttk.Label(top, textvariable=count_var).pack(side="right")

    tools = ttk.Frame(win)
    tools.pack(fill="x", padx=10)

    def set_all(value: bool):
        for _, var in variables:
            var.set(value)
        refresh()

    ttk.Button(tools, text="Tout cocher", command=lambda: set_all(True)).pack(side="left")
    ttk.Button(tools, text="Tout décocher", command=lambda: set_all(False)).pack(side="left", padx=(8, 0))

    body = ttk.Frame(win)
    body.pack(fill="both", expand=True, padx=10, pady=8)
    canvas = tk.Canvas(body, bg=bg, highlightthickness=0)
    scroll = ttk.Scrollbar(body, orient="vertical", command=canvas.yview)
    inner = ttk.Frame(canvas)
    inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas.create_window((0, 0), window=inner, anchor="nw")
    canvas.configure(yscrollcommand=scroll.set)
    canvas.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")

    pad = max(2, len(str(len(entries))))
    for (index, title), (_, var) in zip(entries, variables):
        ttk.Checkbutton(inner, text=f"{index:0{pad}d} - {title}", variable=var,
                        command=lambda: refresh()).pack(anchor="w", pady=1)

    def on_wheel(event):
        if getattr(event, "num", None) == 4:
            canvas.yview_scroll(-3, "units")
        elif getattr(event, "num", None) == 5:
            canvas.yview_scroll(3, "units")
        elif event.delta:
            canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")

    for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
        win.bind_all(seq, on_wheel)

    bottom = ttk.Frame(win)
    bottom.pack(fill="x", padx=10, pady=(0, 10))

    def close(value):
        result["value"] = value
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            win.unbind_all(seq)
        win.grab_release()
        win.destroy()

    btn_ok = ttk.Button(bottom, text="Ok",
                        command=lambda: close({i for i, var in variables if not var.get()}))
    ttk.Button(bottom, text="Annuler", command=lambda: close(None)).pack(side="right")
    btn_ok.pack(side="right", padx=(0, 8))

    def refresh():
        selected = sum(1 for _, var in variables if var.get())
        count_var.set(f"{selected} / {len(variables)} sélectionné(s)")
        btn_ok.configure(state="normal" if selected else "disabled")

    refresh()
    win.protocol("WM_DELETE_WINDOW", lambda: close(None))
    win.bind("<Escape>", lambda e: close(None))
    win.wait_visibility()
    win.grab_set()
    win.focus_set()
    parent.wait_window(win)
    return result["value"]
