#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
KLmp3 - Extracteur audio YouTube/Twitch (Tkinter)
- Télécharge l'audio avec yt-dlp, puis convertit avec ffmpeg selon le format choisi.
- YouTube : bestaudio/best
- Twitch VOD : Audio_Only
Notes:
- Nécessite: ffmpeg + ffprobe (dans le PATH ou dans tools/<platform>/).
- yt-dlp est utilisé via le module Python "yt_dlp" (recommandé pour la distribution).
  En secours, un binaire "yt-dlp" dans le PATH peut aussi être utilisé.
- Interface en français avec vouvoiement (préférence utilisateur)
"""

import base64
import io
import os
import re
import urllib.parse
import urllib.request
import sys
import shutil
import tempfile
from app_updates import find_update
from audiomeans import is_audiomeans, resolve as resolve_audiomeans
from web_podcast import resolve as resolve_web_podcast
from playlist_ignore import ask_excluded, build_playlist_items, entries_from_info
from download_tags import tags_for_file, write_tags
from scroll_tab import ScrollableTab, install_wheel, setup_thin_scrollbar_style, theme_thin_scrollbar
import threading
import subprocess
import random
import platform
import json
from dataclasses import dataclass
from datetime import datetime
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from ffmpeg_locator import find_ffmpeg_tools_first
from tab_tags import TagsTab
from tab_help import HelpTab
from tab_convert import ConvertTab

from PIL import Image, ImageTk

from io import BytesIO

# Pochette (insertion tags)
from mutagen.id3 import ID3, APIC
from mutagen.mp4 import MP4, MP4Cover
from mutagen.flac import FLAC, Picture
from mutagen.oggopus import OggOpus
from mutagen.oggvorbis import OggVorbis

# --- YouTube cookies-from-browser: labels for UI/log ---
YTB_BROWSER_TOKEN_TO_LABEL = {
    "firefox": "Firefox",
    "chrome": "Chrome",
    "chromium": "Chromium",
    "edge": "Edge",
    "safari": "Safari",
}


def _setup_ssl_certificates() -> None:
    """Configure un bundle de certificats CA pour éviter les erreurs SSL en app packagée.

    Sur macOS (et parfois Windows), une app PyInstaller peut se retrouver sans accès
    aux certificats racines du système. Le module `certifi` fournit un bundle CA fiable.
    """
    try:
        import certifi  # type: ignore

        ca_path = certifi.where()
        # Utilisés par ssl/urllib et certains clients HTTP.
        os.environ.setdefault("SSL_CERT_FILE", ca_path)
        os.environ.setdefault("REQUESTS_CA_BUNDLE", ca_path)
    except Exception:
        # Si certifi n'est pas installé/embarqué, on ne casse pas le programme.
        pass


# Important : faire ça le plus tôt possible, avant tout accès réseau.
_setup_ssl_certificates()

# Téléchargement : modes
DL_MODE_SINGLE = "Un seul fichier"
DL_MODE_PLAYLIST = "La playlist complète"

# Normalisation : modes
NORM_MODE_FAST = "Rapide (1 passe)"
NORM_MODE_TWO_PASS = "Deux passes (avec analyse)"
NORM_MODE_PRECISE = "Précis (LUFS / TP / LRA)"



# Bibli de thèmes (issus de Garage)

# --- Version de l'application (utilisée pour le titre + vérification MAJ) ---
APP_VERSION = "2.10.10"
__version__ = APP_VERSION

# --- Dépôt GitHub (release) pour la vérification MAJ ---
APP_GITHUB_OWNER = "mrklm"
APP_GITHUB_REPO = "klmp3"

THEMES = {
    # ===== Thèmes sombres (sobres / quotidiens) =====
    "[Sombre] Midnight Garage": dict(
        BG="#151515", PANEL="#1F1F1F", FIELD="#2A2A2A",
        FG="#EAEAEA", FIELD_FG="#F0F0F0", ACCENT="#FF9800"
    ),
    "[Sombre] AIR-KLM Night flight": dict(
        BG="#0B1E2D", PANEL="#102A3D", FIELD="#16384F",
        FG="#EAF6FF", FIELD_FG="#FFFFFF", ACCENT="#00A1DE"
    ),
    "[Sombre] Café Serré": dict(
        BG="#1B120C", PANEL="#2A1C14", FIELD="#3A281D",
        FG="#F2E6D8", FIELD_FG="#FFF4E6", ACCENT="#C28E5C"
    ),
    "[Sombre] Matrix Déjà Vu": dict(
        BG="#000A00", PANEL="#001F00", FIELD="#003300",
        FG="#00FF66", FIELD_FG="#66FF99", ACCENT="#00FF00"
    ),
    "[Sombre] Miami Vice 1987": dict(
        BG="#14002E", PANEL="#2B0057", FIELD="#004D4D",
        FG="#FFF0FF", FIELD_FG="#FFFFFF", ACCENT="#00FFD5"
    ),
    "[Sombre] Cyber Licorne": dict(
        BG="#1A0026", PANEL="#2E004F", FIELD="#3D0066",
        FG="#F6E7FF", FIELD_FG="#FFFFFF", ACCENT="#FF2CF7"
    ),
    # ===== Thèmes clairs =====
    "[Clair] AIR-KLM Day flight": dict(
        BG="#EAF6FF", PANEL="#D6EEF9", FIELD="#FFFFFF",
        FG="#0B2A3F", FIELD_FG="#0B2A3F", ACCENT="#00A1DE"
    ),
    "[Clair] Matin Brumeux": dict(
        BG="#E6E7E8", PANEL="#D4D7DB", FIELD="#FFFFFF",
        FG="#1E1F22", FIELD_FG="#1E1F22", ACCENT="#6B7C93"
    ),
    "[Clair] Latte Vanille": dict(
        BG="#FAF6F1", PANEL="#EFE6DC", FIELD="#FFFFFF",
        FG="#3D2E22", FIELD_FG="#3D2E22", ACCENT="#D8B892"
    ),
    "[Clair] Miellerie La Divette": dict(
        BG="#E6B65C", PANEL="#F5E6CC", FIELD="#FFFFFF",
        FG="#50371A", FIELD_FG="#50371A", ACCENT="#F2B705"
    ),
    # ===== Thèmes Pouêt-Pouêt =====
    "[Pouêt] Chewing-gum Océan": dict(
        BG="#00A6C8", PANEL="#0083A1", FIELD="#00C7B7",
        FG="#082026", FIELD_FG="#082026", ACCENT="#FF4FD8"
    ),
    "[Pouêt] Pamplemousse": dict(
        BG="#FF4A1C", PANEL="#E63B10", FIELD="#FF7A00",
        FG="#1A0B00", FIELD_FG="#1A0B00", ACCENT="#00E5FF"
    ),
    "[Pouêt] Raisin Toxique": dict(
        BG="#7A00FF", PANEL="#5B00C9", FIELD="#B000FF",
        FG="#0F001A", FIELD_FG="#0F001A", ACCENT="#39FF14"
    ),
    "[Pouêt] Citron qui pique": dict(
        BG="#FFF200", PANEL="#E6D800", FIELD="#FFF7A6",
        FG="#1A1A00", FIELD_FG="#1A1A00", ACCENT="#0066FF"
    ),
    "[Pouêt] Barbie Apocalypse": dict(
        BG="#FF1493", PANEL="#004D40", FIELD="#1B5E20",
        FG="#E8FFF8", FIELD_FG="#FFFFFF", ACCENT="#FFEB3B"
    ),
    "[Pouêt] Compagnie Créole": dict(
        BG="#8B3A1A", PANEL="#F2C94C", FIELD="#FFFFFF",
        FG="#5A2E0C", FIELD_FG="#5A2E0C", ACCENT="#8B3A1A"
    ),
}


# Formats proposés dans l'UI (clé interne -> label)
FORMAT_LABELS = {
    "mp3": "MP3",
    "m4a": "M4A (AAC)",
    "opus": "OPUS",
    "flac": "FLAC",
    "ogg": "OGG (Vorbis)",
    "wav": "WAV",
}
FORMAT_KEYS_IN_ORDER = ["mp3", "m4a", "opus", "flac", "ogg", "wav"]


def is_twitch(url: str) -> bool:
    return "twitch.tv" in url.lower()


def is_youtube(url: str) -> bool:
    u = url.lower()
    return ("youtube.com" in u) or ("youtu.be" in u)


def which_or_none(cmd: str) -> str | None:
    return shutil.which(cmd)


@dataclass(frozen=True)
class ToolPath:
    path: str | None
    source: str  # "PATH" or "TOOLS" or "MISSING"


def _app_base_dir() -> str:
    """
    Dossier de base où se trouvent assets/ et tools/.
    Compatible PyInstaller (sys._MEIPASS) si un jour tu bundles.
    """
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return os.path.abspath(sys._MEIPASS)
    return os.path.dirname(os.path.abspath(__file__))


def _platform_tag() -> str:
    """Retourne un tag de dossier dans tools/ (même logique que ffmpeg_locator)."""
    arch = platform.machine().lower()
    if arch in ("x86_64", "amd64"):
        a = "x86_64"
    elif arch in ("arm64", "aarch64"):
        a = "arm64"
    else:
        a = arch

    if sys.platform == "darwin":
        return f"macos-{a}"
    if sys.platform.startswith("win"):
        return f"windows-{a}"
    return f"linux-{a}"


def _is_executable(path: str) -> bool:
    return os.path.isfile(path) and os.access(path, os.X_OK)

def ytdlp_module_available() -> bool:
    """Retourne True si le module Python yt_dlp est importable.

    Pour la distribution (Option 1), on privilégie le module plutôt que le binaire yt-dlp,
    afin d'éviter les soucis d'embarquement PyInstaller sur macOS.
    """
    try:
        import yt_dlp  # noqa: F401
        return True
    except Exception:
        return False
    
def _user_tools_base_dir(app_name: str = "KLMp3") -> str:
    """Retourne un dossier écrivable pour stocker des outils mis à jour par l'utilisateur."""
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        return os.path.join(base, app_name, "tools")
    if sys.platform == "darwin":
        return os.path.join(os.path.expanduser("~/Library/Application Support"), app_name, "tools")
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, app_name, "tools")


def _user_tool_path(tool_name: str) -> str:
    """Chemin complet d'un outil utilisateur (séparé par plateforme)."""
    base = _user_tools_base_dir("KLMp3")
    tag = _platform_tag()
    return os.path.join(base, tag, tool_name)


def _ytdlp_release_asset_name() -> str:
    """Nom de l'asset officiel yt-dlp (GitHub releases) selon l'OS."""
    if sys.platform.startswith("win"):
        return "yt-dlp.exe"
    if sys.platform == "darwin":
        return "yt-dlp_macos"
    return "yt-dlp_linux"


def ytdlp_standalone_update_allowed() -> bool:
    """The upstream macOS standalone requires macOS 10.15 or newer."""
    if sys.platform != "darwin":
        return True
    parts = platform.mac_ver()[0].split(".")
    try:
        return tuple(int(p) for p in parts[:2]) >= (10, 15)
    except ValueError:
        return False


YTDLP_LEGACY_MESSAGE = (
    "La mise à jour autonome de yt-dlp n’est pas disponible pour cette version de macOS "
    "(minimum 10.15). KLMP3 conserve le yt-dlp fourni avec l’application. "
    "Pour le mettre à jour, utilisez un nouveau paquet KLMP3 compatible."
)


def download_latest_ytdlp_to(target_path: str, log_fn) -> bool:
    """Télécharge la dernière release yt-dlp et l'installe dans target_path."""
    if not ytdlp_standalone_update_allowed():
        log_fn(YTDLP_LEGACY_MESSAGE)
        return False
    api_url = "https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest"
    asset_name = _ytdlp_release_asset_name()

    log_fn(f"🌐 Vérification de la dernière version yt-dlp ({asset_name})…")

    try:
        req = urllib.request.Request(api_url, headers={"User-Agent": "KLMp3"})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read().decode("utf-8", errors="replace"))
    except Exception as e:
        log_fn(f"❌ Impossible d'interroger GitHub : {e}")
        return False

    download_url = None
    for a in data.get("assets", []):
        if a.get("name") == asset_name:
            download_url = a.get("browser_download_url")
            break

    if not download_url:
        log_fn(f"❌ Asset introuvable dans la release : {asset_name}")
        return False

    target_dir = os.path.dirname(target_path)
    os.makedirs(target_dir, exist_ok=True)

    tmp_path = target_path + ".download"

    log_fn("⬇️ Téléchargement en cours…")
    try:
        req = urllib.request.Request(download_url, headers={"User-Agent": "KLMp3"})
        with urllib.request.urlopen(req, timeout=60) as r, open(tmp_path, "wb") as f:
            shutil.copyfileobj(r, f)
    except Exception as e:
        log_fn(f"❌ Téléchargement échoué : {e}")
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except Exception:
            pass
        return False

    # Remplacement atomique + permissions
    try:
        bak = target_path + ".bak"
        if os.path.exists(bak):
            try:
                os.remove(bak)
            except Exception:
                pass
        if os.path.exists(target_path):
            os.replace(target_path, bak)

        os.replace(tmp_path, target_path)

        if not sys.platform.startswith("win"):
            os.chmod(target_path, 0o755)

        log_fn(f"✅ yt-dlp mis à jour : {target_path}")
        return True

    except Exception as e:
        log_fn(f"❌ Installation échouée : {e}")
        return False
    


def find_ytdlp_tools_first() -> ToolPath:
    """
    Stratégie :
    1) Cherche yt-dlp dans le dossier utilisateur (écrivable) : Application Support / AppData / ~/.local/share
    2) Ensuite dans le PATH
    3) Sinon dans tools/<platform>/yt-dlp (ou .exe sur Windows)
    """
    if not ytdlp_standalone_update_allowed():
        # Do not select a stale standalone from USER or PATH on legacy macOS.
        if ytdlp_module_available():
            return ToolPath(path=None, source="MODULE")
        bundled = os.path.join(_app_base_dir(), "tools", _platform_tag(), "yt-dlp")
        return ToolPath(path=bundled if _is_executable(bundled) else None, source="TOOLS" if _is_executable(bundled) else "MISSING")
    user_name = "yt-dlp.exe" if sys.platform.startswith("win") else "yt-dlp"
    user_cand = _user_tool_path(user_name)
    if _is_executable(user_cand):
        return ToolPath(path=user_cand, source="USER")
    if os.path.isfile(user_cand):
        return ToolPath(path=user_cand, source="MISSING")

    p = shutil.which("yt-dlp")
    if p:
        return ToolPath(path=p, source="PATH")


    base = _app_base_dir()
    tag = _platform_tag()
    name = "yt-dlp.exe" if sys.platform.startswith("win") else "yt-dlp"
    cand = os.path.join(base, "tools", tag, name)

    if _is_executable(cand):
        return ToolPath(path=cand, source="TOOLS")

    # Dernier recours : présent mais pas exécutable
    if os.path.isfile(cand):
        return ToolPath(path=cand, source="MISSING")

    return ToolPath(path=None, source="MISSING")

def find_deno_tools_first() -> ToolPath:
    """Cherche Deno dans tools/<platform>/ (pas dans le PATH volontairement)."""
    base = _app_base_dir()
    tag = _platform_tag()
    name = "deno.exe" if sys.platform.startswith("win") else "deno"
    cand = os.path.join(base, "tools", tag, name)

    if _is_executable(cand):
        return ToolPath(path=cand, source="TOOLS")

    if os.path.isfile(cand):
        # Fichier présent mais pas exécutable / pas trouvé
        return ToolPath(path=cand, source="MISSING")

    return ToolPath(path=None, source="MISSING")


def find_js_runtime_tools_first() -> tuple[str, ToolPath]:
    """Prefer an executable bundled QuickJS; otherwise keep Deno discovery."""
    name = "qjs.exe" if sys.platform.startswith("win") else "qjs"
    candidate = os.path.join(_app_base_dir(), "tools", _platform_tag(), name)
    if _is_executable(candidate):
        return "quickjs", ToolPath(path=candidate, source="TOOLS")
    return "deno", find_deno_tools_first()


def run_subprocess(cmd: list[str], on_line, stop_flag: threading.Event, set_proc=None, clear_proc=None) -> int:

    """Run a subprocess, stream stdout+stderr line by line to on_line()."""

    popen_kwargs = dict(
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )

    # Windows : empêcher l'apparition d'une console (PowerShell/Terminal) pour yt-dlp/ffmpeg.
    if sys.platform.startswith("win"):
        try:
            popen_kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW  # type: ignore[attr-defined]
        except Exception:
            # Fallback si la constante n'existe pas (rare)
            popen_kwargs["creationflags"] = 0x08000000  # CREATE_NO_WINDOW

        try:
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = 0  # SW_HIDE
            popen_kwargs["startupinfo"] = si
        except Exception:
            pass

    proc = subprocess.Popen(cmd, **popen_kwargs)

    if callable(set_proc):
        try:
            set_proc(proc)
        except Exception:
            pass

    try:
        assert proc.stdout is not None
        for line in proc.stdout:
            if stop_flag.is_set():
                try:
                    proc.terminate()
                    try:
                        proc.wait(timeout=2)
                    except Exception:
                        proc.kill()
                except Exception:
                    pass
                return 130

            on_line(line.rstrip("\n"))

        return proc.wait()

    finally:
        if callable(clear_proc):
            try:
                clear_proc(proc)
            except Exception:
                pass

        try:
            if proc.stdout:
                proc.stdout.close()
        except Exception:
            pass


def default_outdir() -> str:
    """Dossier de sortie par défaut.

    Souhait : **un seul dossier daté sur le Bureau**.
    Exemple : ~/Bureau/klmp3-25-01-16 (Linux FR) ou ~/Desktop/... (EN/macOS).
    """
    home = os.path.expanduser("~")
    desktop = None

    # --- Linux : utiliser XDG (répertoire Bureau réel) ---
    if not sys.platform.startswith("win") and sys.platform != "darwin":
        # 1) xdg-user-dir (le plus fiable)
        try:
            p = subprocess.check_output(["xdg-user-dir", "DESKTOP"], text=True).strip()
            if p and os.path.isdir(p):
                desktop = p
        except Exception:
            pass

        # 2) ~/.config/user-dirs.dirs (fallback)
        if not desktop:
            try:
                cfg = os.path.join(home, ".config", "user-dirs.dirs")
                if os.path.isfile(cfg):
                    with open(cfg, "r", encoding="utf-8") as f:
                        for line in f:
                            line = line.strip()
                            if line.startswith("XDG_DESKTOP_DIR="):
                                v = line.split("=", 1)[1].strip().strip('"')
                                v = v.replace("$HOME", home)
                                if os.path.isdir(v):
                                    desktop = v
                                break
            except Exception:
                pass

        # 3) derniers fallbacks “classiques”
        if not desktop:
            for cand in (os.path.join(home, "Desktop"), os.path.join(home, "Bureau")):
                if os.path.isdir(cand):
                    desktop = cand

    # --- macOS / Windows / fallback général ---
    if not desktop:
        cand = os.path.join(home, "Desktop")
        desktop = cand if os.path.isdir(cand) else home

    stamp = datetime.now().strftime("%y-%m-%d")
    return os.path.join(desktop, f"klmp3-{stamp}")

def _config_dir() -> str:
    """Dossier de config utilisateur (écrivable), multi-OS."""
    home = os.path.expanduser("~")
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or os.path.join(home, "AppData", "Roaming")
        return os.path.join(base, "KLMP3")
    if sys.platform == "darwin":
        return os.path.join(home, "Library", "Application Support", "KLMP3")
    xdg = os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config")
    return os.path.join(xdg, "klmp3")


def _config_path() -> str:
    return os.path.join(_config_dir(), "config.json")


def _load_config() -> dict:
    try:
        with open(_config_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _save_config(data: dict) -> None:
    try:
        os.makedirs(_config_dir(), exist_ok=True)
        with open(_config_path(), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# ---------------- MAJ application (GitHub Releases) ----------------
def _parse_semver_any(v: str) -> tuple[int, int, int]:
    """Parse une version tolérante (ex: 'v2.9', '2.9.1', '2.9-beta')."""
    v = (v or "").strip().lstrip("v").split("+")[0].split("-")[0]
    parts = [p for p in v.split(".") if p != ""]
    nums: list[int] = []
    for p in parts[:3]:
        try:
            nums.append(int(p))
        except Exception:
            nums.append(0)
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums[:3])

def _is_newer_version(remote: str, local: str) -> bool:
    return _parse_semver_any(remote) > _parse_semver_any(local)

def _downloads_dir() -> str:
    """Dossier Téléchargements (simple, multi-OS)."""
    return os.path.join(os.path.expanduser("~"), "Downloads")

def _download_file(url: str, dst_path: str, timeout: int = 60) -> None:
    """Télécharge une URL vers dst_path (stream)."""
    req = urllib.request.Request(url, headers={"User-Agent": "KLMp3"})
    with urllib.request.urlopen(req, timeout=timeout) as r, open(dst_path, "wb") as f:
        while True:
            chunk = r.read(1024 * 64)
            if not chunk:
                break
            f.write(chunk)

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        # Localise ffmpeg/ffprobe (PATH sinon tools/)
        self.ff = find_ffmpeg_tools_first()
        self.ffmpeg_path = self.ff.ffmpeg
        self.ffprobe_path = self.ff.ffprobe
        self.APP_VERSION = APP_VERSION
        self.title(f"KLMP3 - v{self.APP_VERSION}")
        self.geometry("820x620")
        self.minsize(780, 560)

        # Theme
        self.style = ttk.Style()
        self.theme_var = tk.StringVar()
        self.current_theme_name = random.choice(list(THEMES.keys()))
        self.theme_var.set(self.current_theme_name)

        # State
        self.worker_thread: threading.Thread | None = None
        self.stop_flag = threading.Event()
        self.active_proc = None  # subprocess.Popen courant (yt-dlp/ffmpeg)

        # --- Thread-safe UI log ---
        self._log_queue: list[str] = []
        self._log_flush_scheduled = False

        # URL (mono)
        self.url_var = tk.StringVar(value="")
        self.url_entry: ttk.Entry | None = None

        # Playlist / single
        self.download_mode_var = tk.StringVar(value=DL_MODE_SINGLE)
        self.playlist_limit_enabled_var = tk.BooleanVar(value=False)
        self.playlist_limit_n_var = tk.IntVar(value=50)
        # Bouton « Ignorer » : titres exclus d'une playlist YouTube
        # {"url": str, "excluded": set[int], "count": int} ou None
        self._yt_ignore = None
        self._yt_ignore_loading = False
        self._run_playlist_items = None
        # UI vars
        self.outdir_var = tk.StringVar(value=default_outdir())

        # Config persistée (config.json dans dossier utilisateur)
        self._config = _load_config()

        # Format (6 formats) — MP3 par défaut
        self.audio_format_var = tk.StringVar(value="mp3")

        # Réglages avancés par format
        self.mp3_quality_var = tk.StringVar(value="0")           # 0 best, 9 smaller
        self.aac_bitrate_var = tk.StringVar(value="192k")         # 96k..320k
        self.opus_bitrate_var = tk.StringVar(value="128k")        # 64k..192k
        self.vorbis_quality_var = tk.StringVar(value="5")         # 0..10
        self.flac_level_var = tk.StringVar(value="5")             # 0..8
        
        # Normalisation (audio)
        self.normalize_enabled_var = tk.BooleanVar(value=False)
        self.normalization_mode_var = tk.StringVar(value=NORM_MODE_FAST)
        # Cibles LUFS / TP / LRA (utilisées uniquement en mode "Précis")
        self.norm_target_i_var = tk.StringVar(value="-16.0")
        self.norm_target_tp_var = tk.StringVar(value="-1.5")
        self.norm_target_lra_var = tk.StringVar(value="11.0")

        # Options → Métadonnées (centralisées)
        self.square_cover_var = tk.BooleanVar(value=True)
        self.track_from_filename_var = tk.BooleanVar(value=True)
        self.title_from_filename_var = tk.BooleanVar(value=True)
        self.fetch_cover_var = tk.BooleanVar(value=False)  # décoché par défaut
        # Options : intégrer les champs de l'onglet Métadonnées au téléchargement
        self.embed_tags_download_var = tk.BooleanVar(value=False)
        self._run_meta = None  # instantané pris au démarrage du téléchargement

        # UI refs
        self._logo_img = None  # keep ref
        self.has_aac_at = False

        # Messages à afficher dans le journal après construction de l'UI
        self._startup_msgs: list[str] = []

        # yt-dlp : détection binaire
        self.ytdlp = find_ytdlp_tools_first()
        self.ytdlp_path = self.ytdlp.path

        # État lié à yt-dlp / proposition de mise à jour
        self._ytdlp_update_running = False
        self._last_download_error_msg = ""
        self._last_download_error_kind = ""

        # Mode par défaut
        # - si un binaire yt-dlp est disponible (tools/…), on préfère
        #   "binary" pour que le bouton Arrêter puisse tuer le process
        # - sinon on utilise le module si disponible
        self.ytdlp_mode = "binary" if getattr(self, "ytdlp_path", None) else ("module" if ytdlp_module_available() else "binary")

        if getattr(sys, "frozen", False):
            # En bundle PyInstaller :
            # - Windows : éviter sys.executable -m yt_dlp (double instance) => binaire recommandé
            # - macOS/Linux : module OK (avec certifi collecté) => pas besoin de binaire
            if sys.platform.startswith("win"):
                self.ytdlp_mode = "binary"
                if not self.ytdlp_path:
                    self._startup_msgs.append("❌ Mode packagé : yt-dlp introuvable dans tools/<platform>/")

        # Runtime selected by package contents (no OS-version special case).
        self.js_runtime_name, self.js_runtime = find_js_runtime_tools_first()
        self.js_runtime_path = self.js_runtime.path

        self._build_ui()

        # Affiche les messages de démarrage une fois que le widget de log (self.txt) existe
        for m in self._startup_msgs:
            self.log(m)
        self._startup_msgs.clear()


        # Détection encoder aac_at (macOS)
        self.has_aac_at = self._ffmpeg_has_encoder("aac_at")

        # Applique le thème aléatoire au démarrage
        self.apply_theme(self.current_theme_name)

        # UI dépendant format
        self._update_advanced_controls()

        # Vérifie au démarrage que yt-dlp local est sain
        self._ensure_working_ytdlp_on_startup()

        self._check_tools()
        # Vérification MAJ de l'application (non bloquant) — une fois au démarrage
        self._check_app_update_on_startup()

        # Onglet par défaut : Général
        self.nb.select(self._scroll_tabs["general"].outer)

    # ---------------- UI ----------------

    def _build_ui(self):
        pad = {"padx": 10, "pady": 8}

        self._setup_styles()
        setup_thin_scrollbar_style(self.style)

        # Logo + Theme selector (hors onglets)
        self._build_logo_and_theme_selector()

        # Notebook (tabs)
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=10, pady=(4, 10))

        # Onglets défilants : barre fine à droite si le contenu dépasse
        # (l'Aide a déjà son propre défilement)
        self._scroll_tabs = {name: ScrollableTab(self.nb) for name in ("general", "tags", "convert", "options")}
        self.tab_general = self._scroll_tabs["general"].inner
        self.tab_tags = self._scroll_tabs["tags"].inner
        self.tab_convert = self._scroll_tabs["convert"].inner
        self.tab_options = self._scroll_tabs["options"].inner
        self.tab_help = ttk.Frame(self.nb)

        self.nb.add(self._scroll_tabs["general"].outer, text="Général")
        self.nb.add(self._scroll_tabs["tags"].outer, text="Métadonnées")
        self.nb.add(self._scroll_tabs["convert"].outer, text="Conversion")
        self.nb.add(self._scroll_tabs["options"].outer, text="Options")
        self.nb.add(self.tab_help, text="Aide")
        install_wheel(self, list(self._scroll_tabs.values()))



        # Construit l'onglet Conversion (UI + logique) depuis le module séparé
        self.convert_tab_ui = ConvertTab(parent=self.tab_convert, app=self)
        self.convert_tab_ui.pack(fill="both", expand=True)

        # Construit l'onglet Tags (UI + logique) depuis le module séparé
        self.tags_tab = TagsTab(parent=self.tab_tags, app=self)
   
        # Construit l'onglet Aide (affiche AIDE.md)
        self.help_tab = HelpTab(parent=self.tab_help, md_filename=os.path.join("assets", "AIDE.md"))
        self.help_tab.pack(fill="both", expand=True)

        # ---- Contenu onglet Général ----

        # URLs block
        frm_urls = ttk.Frame(self.tab_general)
        frm_urls.pack(fill="x", padx=10, pady=(0, 10))

        ttk.Label(frm_urls, text="⬇️ Copier l'URL ici :", anchor="center").grid(row=0, column=0, columnspan=3, sticky="ew")

        # Ligne URL : [Coller] | [URL(s)] | [Effacer]

        frm_actions = ttk.Frame(frm_urls)
        frm_actions.grid(row=1, column=0, sticky="ns", padx=(0, 8))

        # Ordre voulu : Coller puis Couper
        self.btn_paste = ttk.Button(frm_actions, text="Coller", command=self.paste_urls, width=8)
        self.btn_paste.grid(row=0, column=0, sticky="ew")

        self.frm_url_entries = ttk.Frame(frm_urls)
        self.frm_url_entries.grid(row=1, column=1, sticky="ew")
        
        frm_clear = ttk.Frame(frm_urls)
        frm_clear.grid(row=1, column=2, sticky="ns", padx=(8, 0))

        self.btn_clear = ttk.Button(frm_clear, text="Effacer", command=self.cut_url, width=8)
        self.btn_clear.grid(row=0, column=0, sticky="ew")

        frm_urls.columnconfigure(1, weight=1)

        self._rebuild_url_entries()

        # Ligne "Télécharger" (single vs playlist)
        frm_dl = ttk.Frame(self.tab_general)
        frm_dl.pack(fill="x", padx=10, pady=(0, 10))

        ttk.Label(frm_dl, text="Télécharger :").grid(row=0, column=0, sticky="w")
        self.cb_download_mode = ttk.Combobox(
            frm_dl,
            textvariable=self.download_mode_var,
            values=[DL_MODE_SINGLE, DL_MODE_PLAYLIST],
            state="readonly",
            width=22
        )
        self.cb_download_mode.grid(row=0, column=1, sticky="w", padx=(8, 0))
        self.cb_download_mode.bind("<<ComboboxSelected>>", lambda e: self._update_download_controls())

        self.chk_playlist_limit = ttk.Checkbutton(
            frm_dl,
            text="Limiter à",
            variable=self.playlist_limit_enabled_var,
            command=self._update_download_controls
        )
        self.chk_playlist_limit.grid(row=0, column=2, sticky="w", padx=(18, 0))

        self.spin_playlist_limit = ttk.Spinbox(frm_dl, from_=2, to=1000, textvariable=self.playlist_limit_n_var, width=6)
        self.spin_playlist_limit.grid(row=0, column=3, sticky="w", padx=(8, 0))
        ttk.Label(frm_dl, text="fichiers").grid(row=0, column=4, sticky="w", padx=(6, 0))

        # Bouton « Ignorer » (playlist YouTube) : visible seulement en mode playlist
        self.btn_ignore = ttk.Button(frm_dl, text="Ignorer", command=self._on_ignore_clicked)
        self.btn_ignore.grid(row=0, column=5, sticky="w", padx=(18, 0))
        self.url_var.trace_add("write", lambda *_: self._reset_yt_ignore_if_url_changed())

        self.chk_normalize = ttk.Checkbutton(
            frm_dl,
            text="Normaliser",
            variable=self.normalize_enabled_var
        )
        self.chk_normalize.grid(row=0, column=6, sticky="w", padx=(18, 0))


        self._update_download_controls()
        frm_mid = ttk.Frame(self.tab_general)
        frm_mid.pack(fill="x", **pad)

        ttk.Label(frm_mid, text="Dossier de sortie :").grid(row=0, column=0, sticky="w")

        btn_browse = ttk.Button(frm_mid, text="Parcourir…", command=self.choose_outdir)
        btn_browse.grid(row=1, column=0, padx=(0, 8), sticky="ew", pady=(4, 0))

        self.out_ent = ttk.Entry(frm_mid, textvariable=self.outdir_var)
        self.out_ent.grid(row=1, column=1, sticky="ew", pady=(4, 0))

        frm_mid.columnconfigure(0, weight=0)
        frm_mid.columnconfigure(1, weight=1)


        # Controls
        frm_ctrl = ttk.Frame(self.tab_general)
        frm_ctrl.pack(fill="x", **pad)

        # Ligne de contrôle : Démarrer — Progression — Arrêter
        frm_ctrl.columnconfigure(0, weight=0)  # Démarrer
        frm_ctrl.columnconfigure(1, weight=1)  # Progression
        frm_ctrl.columnconfigure(2, weight=0)  # Arrêter

        self.btn_start = ttk.Button(
            frm_ctrl,
            text="Démarrer",
            command=self.start,
            style="KLM.Big.TButton"
        )
        self.btn_start.grid(row=0, column=0, sticky="w")

        self.progress = ttk.Progressbar(
            frm_ctrl,
            mode="indeterminate"
        )
        self.progress.grid(
            row=0,
            column=1,
            sticky="ew",
            padx=(14, 14)
        )

        self.btn_stop = ttk.Button(
            frm_ctrl,
            text="Arrêter",
            command=self.stop,
            state="disabled",
            style="KLM.Big.TButton"
        )
        self.btn_stop.grid(row=0, column=2, sticky="e")

        # Largeur fixe des boutons (optionnel mais cohérent avec ton style)
        self.btn_start.configure(width=14)
        self.btn_stop.configure(width=14)


        # Log
        self.frm_log = ttk.LabelFrame(self.tab_general, text="Journal")
        self.frm_log.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        # Hauteur minimale réduite : le journal s’agrandit pour remplir l’espace disponible
        self.txt = tk.Text(self.frm_log, wrap="word", height=5, borderwidth=0, highlightthickness=0)
        self.txt.pack(fill="both", expand=True, padx=10, pady=10)
        self.txt.configure(state="disabled")

        # ---- Contenu onglet Options ----
        self._build_options_tab(self.tab_options)

    def _setup_styles(self):
        # IMPORTANT (macOS) : le thème "aqua" ignore beaucoup de backgrounds.
        # "clam" accepte bien les couleurs -> thèmes vraiment visibles.
        try:
            self.style.theme_use("clam")
        except Exception:
            try:
                self.style.theme_use("alt")
            except Exception:
                pass

        # Bigger buttons: padding increases height
        self.style.configure("KLM.Big.TButton", padding=(18, 18))

    def _build_logo_and_theme_selector(self):
        script_dir = os.path.dirname(os.path.abspath(__file__))
        logo_path = os.path.join(script_dir, "assets", "logo.png")

        top = ttk.Frame(self, height=150)
        top.pack(fill="x", padx=10, pady=(10, 4))
        top.pack_propagate(False)

        top.columnconfigure(0, weight=1)
        top.columnconfigure(1, weight=0)

        logo_holder = ttk.Frame(top, height=150)
        logo_holder.grid(row=0, column=0, sticky="nsew")
        logo_holder.pack_propagate(False)

        if os.path.isfile(logo_path):
            try:
                img = Image.open(logo_path).convert("RGBA")
                max_w, max_h = 680, 140
                w, h = img.size
                scale = min(max_w / w, max_h / h, 1.0)
                new_w = max(1, int(w * scale))
                new_h = max(1, int(h * scale))
                img = img.resize((new_w, new_h), Image.LANCZOS)

                self._logo_img = ImageTk.PhotoImage(img)
                lbl = ttk.Label(logo_holder, image=self._logo_img)
                lbl.pack(anchor="center", pady=2)
            except Exception:
                ttk.Label(logo_holder, text="(Logo non affichable : problème PNG/Pillow)").pack(anchor="w")
        else:
            ttk.Label(logo_holder, text="").pack()

        theme_box_holder = ttk.Frame(top)
        theme_box_holder.grid(row=0, column=1, sticky="ne", padx=(10, 0), pady=(6, 0))

        self.cb_theme = ttk.Combobox(
            theme_box_holder,
            textvariable=self.theme_var,
            values=list(THEMES.keys()),
            state="readonly",
            width=28
        )
        self.cb_theme.pack(anchor="ne")
        self.cb_theme.bind("<<ComboboxSelected>>", self._on_theme_change)

    def _build_options_tab(self, parent):
        pad = {"padx": 10, "pady": 8}

        frm_opts = ttk.LabelFrame(parent, text="Options")
        frm_opts.pack(fill="x", **pad)

        # --- Ligne Format audio (combobox) ---
        row_fmt = ttk.Frame(frm_opts)
        row_fmt.pack(fill="x", padx=10, pady=(8, 4))

        ttk.Label(row_fmt, text="Format :").pack(side="left")

        self.cb_format = ttk.Combobox(
            row_fmt,
            state="readonly",
            width=18,
            values=[FORMAT_LABELS[k] for k in FORMAT_KEYS_IN_ORDER]
        )
        self.cb_format.pack(side="left", padx=(10, 0))
        
        ttk.Label(row_fmt, text="").pack(side="left", padx=(16, 6))

        # Holder qui affiche 1 seul réglage qualité selon le format
        self.quality_holder = ttk.Frame(row_fmt)
        self.quality_holder.pack(side="left")

        
        # Synchronise combobox UI <-> var interne
        # On stocke la clé interne dans audio_format_var, mais on affiche un label.
        self._format_label_to_key = {FORMAT_LABELS[k]: k for k in FORMAT_KEYS_IN_ORDER}
        self._format_key_to_label = {k: FORMAT_LABELS[k] for k in FORMAT_KEYS_IN_ORDER}
        self.cb_format.set(self._format_key_to_label[self.audio_format_var.get()])

        self.cb_format.bind("<<ComboboxSelected>>", self._on_format_change)

        # Widgets avancés (un par format) : on affiche/cache selon le format
        # MP3
        self.w_mp3 = ttk.Frame(self.quality_holder)
        ttk.Label(self.w_mp3, text="Qualité MP3 (VBR) :").grid(row=0, column=0, sticky="w")
        self.cb_mp3q = ttk.Combobox(
            self.w_mp3,
            width=6,
            textvariable=self.mp3_quality_var,
            values=["0", "1", "2", "3", "4", "5", "6", "7", "8", "9"],
            state="readonly",
        )
        self.cb_mp3q.grid(row=0, column=1, sticky="w", padx=(10, 0))
        ttk.Label(self.w_mp3, text="(0 = meilleure qualité, 9 = plus léger)").grid(row=0, column=2, sticky="w", padx=(10, 0))

        # AAC
        self.w_aac = ttk.Frame(self.quality_holder)
        ttk.Label(self.w_aac, text="Bitrate AAC :").grid(row=0, column=0, sticky="w")
        self.cb_aac = ttk.Combobox(
            self.w_aac,
            width=10,
            textvariable=self.aac_bitrate_var,
            values=["96k", "128k", "160k", "192k", "256k", "320k"],
            state="readonly",
        )
        self.cb_aac.grid(row=0, column=1, sticky="w", padx=(10, 0))
        ttk.Label(self.w_aac, text="(recommandé : 192k)").grid(row=0, column=2, sticky="w", padx=(10, 0))

        # OPUS
        self.w_opus = ttk.Frame(self.quality_holder)
        ttk.Label(self.w_opus, text="Bitrate OPUS :").grid(row=0, column=0, sticky="w")
        self.cb_opus = ttk.Combobox(
            self.w_opus,
            width=10,
            textvariable=self.opus_bitrate_var,
            values=["64k", "96k", "128k", "160k", "192k"],
            state="readonly",
        )
        self.cb_opus.grid(row=0, column=1, sticky="w", padx=(10, 0))
        ttk.Label(self.w_opus, text="(recommandé : 128k)").grid(row=0, column=2, sticky="w", padx=(10, 0))

        # OGG Vorbis
        self.w_ogg = ttk.Frame(self.quality_holder)
        ttk.Label(self.w_ogg, text="Qualité OGG (Vorbis) :").grid(row=0, column=0, sticky="w")
        self.cb_ogg = ttk.Combobox(
            self.w_ogg,
            width=6,
            textvariable=self.vorbis_quality_var,
            values=[str(i) for i in range(0, 11)],
            state="readonly",
        )
        self.cb_ogg.grid(row=0, column=1, sticky="w", padx=(10, 0))
        ttk.Label(self.w_ogg, text="(0 = plus léger, 10 = meilleure qualité)").grid(row=0, column=2, sticky="w", padx=(10, 0))

        # FLAC
        self.w_flac = ttk.Frame(self.quality_holder)
        ttk.Label(self.w_flac, text="Compression FLAC :").grid(row=0, column=0, sticky="w")
        self.cb_flac = ttk.Combobox(
            self.w_flac,
            width=6,
            textvariable=self.flac_level_var,
            values=[str(i) for i in range(0, 9)],
            state="readonly",
        )
        self.cb_flac.grid(row=0, column=1, sticky="w", padx=(10, 0))
        ttk.Label(self.w_flac, text="(impacte la taille/CPU, pas la qualité)").grid(row=0, column=2, sticky="w", padx=(10, 0))

        # WAV
        self.w_wav = ttk.Frame(self.quality_holder)
        ttk.Label(self.w_wav, text="WAV = non compressé (16-bit), pas de réglage.").grid(row=0, column=0, sticky="w")

        # --- Réglages avancés : Normalisation ---
        frm_norm = ttk.LabelFrame(parent, text="Réglages avancés")
        frm_norm.pack(fill="x", padx=10, pady=(0, 8))

        row_norm = ttk.Frame(frm_norm)
        row_norm.pack(fill="x", padx=10, pady=(8, 4))

        ttk.Label(row_norm, text="Normalisation :").pack(side="left")

        self.cb_normalization_mode = ttk.Combobox(
            row_norm,
            textvariable=self.normalization_mode_var,
            values=[NORM_MODE_FAST, NORM_MODE_TWO_PASS, NORM_MODE_PRECISE],
            state="readonly",
            width=26
        )
        self.cb_normalization_mode.pack(side="left", padx=(10, 0))

        ttk.Label(row_norm, text="(réglage utilisé si 'Normaliser' est coché)").pack(side="left", padx=(10, 0))

        # Frame “Précis” (on ne la pack PAS ici : la visibilité est gérée par la fonction)
        row_norm_precise = ttk.Frame(frm_norm)

        ttk.Label(row_norm_precise, text="LUFS :").pack(side="left")
        self.spin_lufs = ttk.Spinbox(
            row_norm_precise, textvariable=self.norm_target_i_var,
            from_=-30.0, to=-5.0, increment=0.5, width=6
        )
        self.spin_lufs.pack(side="left", padx=(6, 16))

        ttk.Label(row_norm_precise, text="TP :").pack(side="left")
        self.spin_tp = ttk.Spinbox(
            row_norm_precise, textvariable=self.norm_target_tp_var,
            from_=-6.0, to=0.0, increment=0.1, width=6
        )
        self.spin_tp.pack(side="left", padx=(6, 16))

        ttk.Label(row_norm_precise, text="LRA :").pack(side="left")
        self.spin_lra = ttk.Spinbox(
            row_norm_precise, textvariable=self.norm_target_lra_var,
            from_=1, to=20, increment=1, width=5
        )
        self.spin_lra.pack(side="left", padx=(6, 0))

        def _update_norm_precise_visibility(*_):
            visible = (self.normalization_mode_var.get() == NORM_MODE_PRECISE)
            if visible:
                row_norm_precise.pack(fill="x", padx=10, pady=(0, 8))
            else:
                row_norm_precise.pack_forget()

        # Un seul trace_add (et APRES la définition)
        self.normalization_mode_var.trace_add("write", _update_norm_precise_visibility)
        _update_norm_precise_visibility()

        # --- Options → Métadonnées (auto) ---
        frm_meta_auto = ttk.LabelFrame(parent, text="Métadonnées (automatique)")
        frm_meta_auto.pack(fill="x", padx=10, pady=(0, 8))

        # --- Récupération pochette (YouTube) ---
        row_fetch_cover = ttk.Frame(frm_meta_auto)
        row_fetch_cover.pack(fill="x", padx=10, pady=(8, 4))

        ttk.Checkbutton(
            row_fetch_cover,
            text="Récupérer la pochette",
            variable=self.fetch_cover_var
        ).pack(side="left")

        ttk.Label(
            row_fetch_cover,
            text="(Extrait/recadre/insère la pochette + playlist/série : cover.jpg à la racine)"
        ).pack(side="left", padx=(10, 0))


        row_m1 = ttk.Frame(frm_meta_auto)
        row_m1.pack(fill="x", padx=10, pady=(8, 4))
        ttk.Checkbutton(
            row_m1,
            text="N° de piste = N° de fichier",
            variable=self.track_from_filename_var
        ).pack(side="left")

        row_m2 = ttk.Frame(frm_meta_auto)
        row_m2.pack(fill="x", padx=10, pady=(0, 4))
        ttk.Checkbutton(
            row_m2,
            text="Titre = Nom du fichier",
            variable=self.title_from_filename_var
        ).pack(side="left")

        row_m3 = ttk.Frame(frm_meta_auto)
        row_m3.pack(fill="x", padx=10, pady=(0, 8))
        ttk.Checkbutton(
            row_m3,
            text="Intégrer les métadonnées au téléchargement",
            variable=self.embed_tags_download_var
        ).pack(side="left")
        ttk.Label(
            row_m3,
            text="(champs et couverture de l’onglet Métadonnées)"
        ).pack(side="left", padx=(10, 0))


        # --- Mise à jour yt-dlp (pour l'utilisateur) ---
        frm_updates = ttk.LabelFrame(parent, text="Mise à jour")
        frm_updates.pack(fill="x", padx=10, pady=(0, 8))

        row_up = ttk.Frame(frm_updates)
        row_up.pack(fill="x", padx=10, pady=(8, 8))

        ttk.Button(
            row_up,
            text="Mettre à jour yt-dlp",
            command=self.update_ytdlp_for_user
        ).pack(side="left")

        ttk.Label(
            row_up,
            text="(Télécharge la dernière version officielle et l'installe dans un dossier utilisateur.)"
        ).pack(side="left", padx=(10, 0))

        # --- MAJ de l'application (information + téléchargement) ---
        ttk.Separator(frm_updates, orient="horizontal").pack(fill="x", padx=10, pady=(8, 8))

        row_app_up = ttk.Frame(frm_updates)
        row_app_up.pack(fill="x", padx=10, pady=(0, 8))

        self.btn_app_download = ttk.Button(
            row_app_up,
            text="Télécharger",
            command=self._download_app_update,
            state="disabled"
        )
        self.btn_app_download.pack(side="left")

        self.lbl_app_update = ttk.Label(row_app_up, text="⏳ Vérification des mises à jour…")
        self.lbl_app_update.pack(side="left", padx=(10, 0))




        # --- Cookies YouTube (optionnel) ---


        ttk.Frame(parent).pack(fill="both", expand=True)
        
    # ---------------- MAJ application ----------------
    def _set_app_update_status(self, status: str, tag: str | None = None, asset: tuple[str, str] | None = None, page_url: str | None = None):
        """Met à jour la ligne + le bouton dans l'onglet Options."""
        # status: 'checking' | 'none' | 'available' | 'incompatible' | 'error'
        self._app_update_info = {
            "tag": tag,
            "asset": asset,
            "page_url": page_url,
        }

        if not hasattr(self, "lbl_app_update") or not hasattr(self, "btn_app_download"):
            return

        self.lbl_app_update.unbind("<Button-1>")
        self.lbl_app_update.configure(cursor="")

        if status == "checking":
            self.lbl_app_update.configure(text="⏳ Vérification des mises à jour…")
            self.btn_app_download.configure(state="disabled", text="Télécharger")
            return

        if status == "none":
            self.lbl_app_update.configure(text="✅ Aucune nouvelle version compatible avec votre système")
            self.btn_app_download.configure(state="disabled", text="Télécharger")
            return

        if status == "available" and tag and asset:
            self.lbl_app_update.configure(text=f"🆕 Nouvelle version de KLmp3 disponible ({tag}), cliquez ici pour la télécharger")
            # Clic sur le texte = téléchargement
            self.lbl_app_update.bind("<Button-1>", lambda _e: self._download_app_update())
            self.lbl_app_update.configure(cursor="hand2")
            self.btn_app_download.configure(state="normal", text="Télécharger")
            return

        if status == "incompatible":
            self.lbl_app_update.configure(text="ℹ️ Aucune nouvelle version dont la compatibilité avec votre système est confirmée")
            self.btn_app_download.configure(state="disabled", text="Télécharger")
            return

        # error (silencieux côté utilisateur, on évite de spammer)
        self.lbl_app_update.configure(text="ℹ️ Vérification des mises à jour indisponible")
        self.btn_app_download.configure(state="disabled", text="Télécharger")

    def _check_app_update_on_startup(self):
        """Recherche une release compatible sans bloquer l'UI (une fois au démarrage)."""
        self._set_app_update_status("checking")

        def worker():
            try:
                status, release, asset = find_update(APP_GITHUB_OWNER, APP_GITHUB_REPO, self.APP_VERSION)
                tag = release.get("tag_name") if release else None
                self.after(0, lambda: self._set_app_update_status(status, tag=tag, asset=asset))
            except Exception:
                self.after(0, lambda: self._set_app_update_status("error"))

        threading.Thread(target=worker, daemon=True).start()

    def _download_app_update(self):
        """Télécharge l'asset de MAJ dans le dossier Téléchargements."""
        info = getattr(self, "_app_update_info", None) or {}
        asset = info.get("asset")
        page_url = info.get("page_url")

        if not asset:
            return

        filename, url = asset
        dl_dir = _downloads_dir()
        os.makedirs(dl_dir, exist_ok=True)
        dst_path = os.path.join(dl_dir, filename)

        # UI : désactive pendant le download
        if hasattr(self, "btn_app_download"):
            self.btn_app_download.configure(state="disabled")

        def worker():
            try:
                _download_file(url, dst_path, timeout=120)
                self.after(0, lambda: messagebox.showinfo(
                    "Téléchargement terminé",
                    "Fichier téléchargé dans le dossier Téléchargements."
                ))
            except Exception as e:
                self.after(0, lambda: messagebox.showerror(
                    "Erreur",
                    f"Le téléchargement a échoué.\n\nDétail : {e}"
                ))
            finally:
                # Réactive le bouton si update toujours dispo
                def _restore():
                    info2 = getattr(self, "_app_update_info", None) or {}
                    if info2.get("asset"):
                        self.btn_app_download.configure(state="normal")
                self.after(0, _restore)

        threading.Thread(target=worker, daemon=True).start()


    def update_ytdlp_for_user(self):
        """Met à jour yt-dlp pour l'utilisateur (binaire) dans un dossier écrivable."""
        if not ytdlp_standalone_update_allowed():
            self.log(YTDLP_LEGACY_MESSAGE)
            messagebox.showinfo("Mise à jour yt-dlp", YTDLP_LEGACY_MESSAGE)
            return
        if getattr(self, "_ytdlp_update_running", False):
            self.log("ℹ️ Une mise à jour yt-dlp est déjà en cours.")
            return

        def worker():
            self._ytdlp_update_running = True
            try:
                self.log("🧩 Mise à jour yt-dlp (utilisateur)…")
                name = "yt-dlp.exe" if sys.platform.startswith("win") else "yt-dlp"
                target = _user_tool_path(name)

                ok = download_latest_ytdlp_to(target, self.log)
                if not ok:
                    self.log("❌ Mise à jour échouée.")
                    return

                # Recharge immédiatement l'état runtime
                self._refresh_ytdlp_runtime_state()

                # Forcer explicitement l'usage du binaire nouvellement téléchargé
                self.ytdlp_path = target
                self.ytdlp_mode = "binary"

                probe_ok, detail = self._probe_ytdlp_binary(target)
                if probe_ok:
                    self.log(f"✅ Mise à jour terminée. yt-dlp prêt : {detail}")
                else:
                    self.log(f"❌ yt-dlp téléchargé mais invalide : {detail}")

            finally:
                self._ytdlp_update_running = False

        threading.Thread(target=worker, daemon=True).start()
        
        
    def _probe_ytdlp_binary(self, path: str | None) -> tuple[bool, str]:
        """Teste rapidement un binaire yt-dlp via --version."""
        if not path:
            return False, "Chemin yt-dlp vide."
        if not os.path.isfile(path):
            return False, f"Fichier introuvable : {path}"
        if not os.access(path, os.X_OK):
            return False, f"Fichier non exécutable : {path}"

        try:
            rc, out = self._run_subprocess_collect([path, "--version"])
        except Exception as e:
            return False, str(e)

        if rc != 0:
            detail = (out or "").strip() or f"Code retour {rc}"
            return False, detail

        version = (out or "").strip().splitlines()
        version_txt = version[-1].strip() if version else "version inconnue"
        return True, version_txt

    def _refresh_ytdlp_runtime_state(self) -> None:
        """Recharge le chemin yt-dlp et choisit explicitement le mode d'utilisation."""
        self.ytdlp = find_ytdlp_tools_first()
        self.ytdlp_path = self.ytdlp.path

        if self.ytdlp_path:
            self.ytdlp_mode = "binary"
        elif ytdlp_module_available():
            self.ytdlp_mode = "module"
        else:
            self.ytdlp_mode = "binary"

    def _ensure_working_ytdlp_on_startup(self) -> None:
        """
        Au démarrage :
        1) si un binaire utilisateur existe et fonctionne -> on le garde
        2) s'il existe mais est cassé -> on le supprime
        3) si le binaire embarqué existe et fonctionne -> on l'utilise
        4) sinon on retombe sur le module Python si disponible
        """
        self._refresh_ytdlp_runtime_state()

        user_name = "yt-dlp.exe" if sys.platform.startswith("win") else "yt-dlp"
        user_path = _user_tool_path(user_name)

        # 1) Vérifier le binaire utilisateur s'il est sélectionné
        if self.ytdlp_path and os.path.normpath(self.ytdlp_path) == os.path.normpath(user_path):
            ok, detail = self._probe_ytdlp_binary(self.ytdlp_path)
            if ok:
                self.log(f"✅ yt-dlp utilisateur OK : {detail}")
                self.ytdlp_mode = "binary"
                return

            self.log(f"⚠️ yt-dlp utilisateur invalide : {detail}")
            try:
                os.remove(self.ytdlp_path)
                self.log("🧹 Copie utilisateur yt-dlp supprimée (binaire invalide).")
            except Exception as e:
                self.log(f"⚠️ Impossible de supprimer le binaire utilisateur invalide : {e}")

            self._refresh_ytdlp_runtime_state()

        # 2) Vérifier le binaire courant si présent
        if self.ytdlp_path:
            ok, detail = self._probe_ytdlp_binary(self.ytdlp_path)
            if ok:
                self.log(f"✅ yt-dlp binaire OK : {detail}")
                self.ytdlp_mode = "binary"
                return
            self.log(f"⚠️ yt-dlp binaire détecté mais invalide : {detail}")

        # 3) Fallback module
        if ytdlp_module_available():
            self.ytdlp_mode = "module"
            self.log("🐍 Repli sur yt-dlp module Python.")
        else:
            self.ytdlp_mode = "binary"

    def _error_looks_like_ytdlp_issue(self, msg: str) -> bool:
        """Retourne True si le message ressemble à un yt-dlp cassé/obsolète."""
        m = (msg or "").lower()

        suspicious = (
            "yt-dlp (module) a échoué",
            "yt-dlp a échoué",
            "requested format is not available",
            "signature extraction failed",
            "unable to extract",
            "extractorerror",
            "unsupported url",
            "http error 403",
            "unable to download api page",
            "could not load pyinstaller's embedded pkg archive",
            "ffmpeg is not installed",
            "no such file or directory",
        )
        return any(s in m for s in suspicious)

    def _offer_ytdlp_update_after_failure(self, msg: str) -> None:
        """Propose une mise à jour yt-dlp si l'erreur y ressemble vraiment."""
        if not self._error_looks_like_ytdlp_issue(msg):
            return
        if not ytdlp_standalone_update_allowed():
            self.log(YTDLP_LEGACY_MESSAGE)
            return
        if getattr(self, "_ytdlp_update_running", False):
            return

        ask = messagebox.askyesno(
            "Mise à jour yt-dlp",
            "Le téléchargement a échoué.\n\n"
            "Il est possible que yt-dlp soit obsolète ou endommagé.\n\n"
            "Voulez-vous télécharger la dernière version de yt-dlp maintenant ?"
        )
        if ask:
            self.update_ytdlp_for_user()    

    # -------------- Theme system --------------

    def _on_theme_change(self, _event=None):
        # Empêche de changer le thème pendant un traitement (Tk/ttk peut segfault)
        if self.worker_thread and self.worker_thread.is_alive():
            self.log("⚠️ Changement de thème désactivé pendant un téléchargement.")
            # Remet la combobox sur le thème courant (sinon l'UI affiche un choix non appliqué)
            try:
                self.theme_var.set(self.current_theme_name)
            except Exception:
                pass
            return

        name = self.theme_var.get().strip()
        if name in THEMES:
            self.apply_theme(name)


    def apply_theme(self, theme_name: str):
        theme = THEMES.get(theme_name)
        if not theme:
            return

        self.current_theme_name = theme_name

        BG = theme["BG"]
        PANEL = theme["PANEL"]
        FIELD = theme["FIELD"]
        FG = theme["FG"]
        FIELD_FG = theme["FIELD_FG"]
        ACCENT = theme["ACCENT"]

        self.configure(bg=BG)

        self.style.configure("TFrame", background=BG)
        self.style.configure("TLabel", background=BG, foreground=FG)
        self.style.configure("TLabelframe", background=BG, foreground=FG)
        self.style.configure("TLabelframe.Label", background=BG, foreground=FG)

        self.style.configure("TEntry", fieldbackground=FIELD, foreground=FIELD_FG)
        self.style.configure("TCombobox", fieldbackground=FIELD, foreground=FIELD_FG)

        self.txt.configure(bg=FIELD, fg=FIELD_FG, insertbackground=ACCENT)

        for tab in getattr(self, "_scroll_tabs", {}).values():
            tab.set_background(BG)
        theme_thin_scrollbar(self.style, trough=BG, thumb=ACCENT)

        try:
            self.style.configure("TNotebook", background=BG, borderwidth=0)

            # Base = onglets inactifs (neutres)
            self.style.configure(
                "TNotebook.Tab",
                background=BG,          # inactif = fond de l'app
                foreground=FG,
                padding=(10, 6)
            )

            # Map = onglet actif coloré (accent)
            self.style.map(
                "TNotebook.Tab",
                background=[
                    ("selected", ACCENT),
                    ("!selected", BG),
                ],
                foreground=[
                    ("selected", PANEL),      # texte sur accent (lisible en général)
                    ("!selected", FG),
                ],
            )
        except Exception:
            pass


    # -------------- Format UI ----------------

    def _on_format_change(self, _event=None):
        label = self.cb_format.get().strip()
        key = self._format_label_to_key.get(label, "mp3")
        self.audio_format_var.set(key)
        self._update_advanced_controls()

    def _update_advanced_controls(self):
        fmt = self.audio_format_var.get().strip().lower()

        # cache tout (on est maintenant sur pack, plus sur grid)
        for w in (self.w_mp3, self.w_aac, self.w_opus, self.w_flac, self.w_ogg, self.w_wav):
            w.pack_forget()

        if fmt == "mp3":
            self.w_mp3.pack(side="left")
        elif fmt == "m4a":
            self.w_aac.pack(side="left")
        elif fmt == "opus":
            self.w_opus.pack(side="left")
        elif fmt == "flac":
            self.w_flac.pack(side="left")
        elif fmt == "ogg":
            self.w_ogg.pack(side="left")
        elif fmt == "wav":
            self.w_wav.pack(side="left")
        else:
            self.w_mp3.pack(side="left")

    # ----------------Mono URL ----------------

    def _rebuild_url_entries(self):
        # Un seul champ URL (mono)
        for child in self.frm_url_entries.winfo_children():
            child.destroy()

        ent = ttk.Entry(self.frm_url_entries, textvariable=self.url_var)
        ent.grid(row=0, column=0, sticky="ew", pady=(4, 0))
        ent.bind("<KeyRelease>", lambda e: self._update_download_controls())
        self.frm_url_entries.columnconfigure(0, weight=1)

        self.url_entry = ent  # mémorise le champ unique


    def paste_urls(self):
        """Colle une URL (mono). Si plusieurs URLs sont détectées, on ne garde que la première."""
        try:
            clip = self.clipboard_get()
        except Exception:
            return

        clip = (clip or "").strip()
        if not clip:
            return

        urls = re.findall(r"https?://\S+", clip)
        if urls:
            u = urls[0]
        else:
            # fallback : 1ère ligne du presse-papiers
            u = clip.splitlines()[0].strip()

        u = (u or "").strip().strip('"').strip("'")
        if not u:
            return

        self.url_var.set(u)
        self._update_download_controls()


    def cut_url(self):
        """Efface l'URL (mono)."""
        self.url_var.set("")
        self._update_download_controls()


    def _get_active_url(self) -> str:
        """Retourne l'URL active (mono)."""
        return (self.url_var.get() or "").strip()


    def _classify_url(self, url: str) -> str:
        """Retourne 'single', 'playlist', ou 'ambiguous' (surtout pour YouTube)."""
        try:
            pu = urllib.parse.urlparse(url)
            q = urllib.parse.parse_qs(pu.query or "")
            host = (pu.netloc or "").lower()
            path = (pu.path or "").lower()
        except Exception:
            return "ambiguous"

        if is_audiomeans(url):
            return "single"

        has_v = bool(q.get("v", [""])[0])
        has_list = bool(q.get("list", [""])[0])

        if "youtube." in host and "/playlist" in path and has_list:
            return "playlist"
        if "youtu.be" in host and has_v is False:
            # youtu.be/<id> (pas de query v)
            if has_list:
                return "ambiguous"
            return "single"
        if "/watch" in path and has_v:
            if has_list:
                return "ambiguous"
            return "single"
        if has_list and not has_v:
            return "playlist"
        return "ambiguous"

    def _update_download_controls(self):
        # Grise/force la sélection selon l'URL active
        url = self._get_active_url()
        kind = self._classify_url(url) if url else "ambiguous"

        if kind == "single":
            self.download_mode_var.set(DL_MODE_SINGLE)
            try:
                self.cb_download_mode.configure(state="disabled")
            except Exception:
                pass
        else:
            try:
                self.cb_download_mode.configure(state="readonly")
            except Exception:
                pass
            if kind == "playlist" and self.download_mode_var.get() != DL_MODE_PLAYLIST:
                self.download_mode_var.set(DL_MODE_PLAYLIST)

        mode = self.download_mode_var.get()
        in_playlist = (mode == DL_MODE_PLAYLIST)
        try:
            self.chk_playlist_limit.configure(state=("normal" if in_playlist else "disabled"))
        except Exception:
            pass
        if not in_playlist:
            self.playlist_limit_enabled_var.set(False)

        limit_on = bool(self.playlist_limit_enabled_var.get()) and in_playlist
        try:
            self.spin_playlist_limit.configure(state=("normal" if limit_on else "disabled"))
        except Exception:
            pass

        btn_ignore = getattr(self, "btn_ignore", None)
        if btn_ignore is not None:
            if in_playlist:
                btn_ignore.grid()
            else:
                btn_ignore.grid_remove()
            self._refresh_ignore_button()

    # -------------- Playlist : bouton « Ignorer » ----------------

    def _reset_yt_ignore_if_url_changed(self):
        if self._yt_ignore and self._yt_ignore["url"] != self._get_active_url():
            self._yt_ignore = None
            self.log("🔄 Nouvelle URL : la sélection « Ignorer » est réinitialisée.")
        self._refresh_ignore_button()

    def _refresh_ignore_button(self):
        btn = getattr(self, "btn_ignore", None)
        if btn is None:
            return
        url = self._get_active_url()
        n = len(self._yt_ignore["excluded"]) if self._yt_ignore else 0
        if self._yt_ignore_loading:
            text, state = "Chargement…", "disabled"
        else:
            text = f"Ignorer ({n})" if n else "Ignorer"
            state = "normal" if (url and is_youtube(url)) else "disabled"
        try:
            btn.configure(text=text, state=state)
        except Exception:
            pass

    def _playlist_fetch_limit(self) -> int:
        if self.playlist_limit_enabled_var.get():
            try:
                return max(2, min(int(self.playlist_limit_n_var.get()), 1000))
            except Exception:
                pass
        return 1000

    def _on_ignore_clicked(self):
        url = self._get_active_url()
        if not (url and is_youtube(url)) or self._yt_ignore_loading:
            return
        limit = self._playlist_fetch_limit()
        self._yt_ignore_loading = True
        self._refresh_ignore_button()
        self.log("📋 Récupération de la liste des titres de la playlist…")

        def work():
            try:
                entries = self._fetch_playlist_entries(url, limit)
                error = None if entries else "Aucun titre trouvé : cette URL n’est peut-être pas une playlist."
            except Exception as e:
                entries, error = [], f"Impossible de récupérer la playlist : {e}"
            self.after(0, self._open_ignore_dialog, url, entries, error)

        threading.Thread(target=work, daemon=True).start()

    def _fetch_playlist_entries(self, url: str, limit: int) -> list[tuple[int, str]]:
        import yt_dlp  # type: ignore

        ydl_opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "extract_flat": "in_playlist",
            "noplaylist": False,
            "playlistend": limit,
            "socket_timeout": 30,
            "retries": 5,
        }
        runtime_path = getattr(self, "js_runtime_path", None)
        if runtime_path:
            ydl_opts["js_runtimes"] = {getattr(self, "js_runtime_name", "deno"): {"path": runtime_path}}
            ydl_opts["remote_components"] = ["ejs:github"]
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False) or {}
        return entries_from_info(info)

    def _open_ignore_dialog(self, url: str, entries, error):
        self._yt_ignore_loading = False
        self._refresh_ignore_button()
        if url != self._get_active_url():
            return  # URL modifiée pendant le chargement
        if error:
            self.log("❌ " + error)
            messagebox.showerror("Ignorer", error)
            return

        previous = self._yt_ignore["excluded"] if self._yt_ignore else set()
        colors = THEMES.get(getattr(self, "current_theme_name", ""), {})
        excluded = ask_excluded(self, entries, previous, colors)
        if excluded is None or url != self._get_active_url():
            return
        excluded &= {index for index, _ in entries}
        self._yt_ignore = {"url": url, "excluded": excluded, "count": len(entries)} if excluded else None
        if excluded:
            self.log(f"🚫 {len(excluded)} titre(s) ignoré(s) sur {len(entries)}.")
        else:
            self.log("✅ Aucun titre ignoré.")
        self._refresh_ignore_button()

    def _snapshot_download_meta(self):
        """Instantané (thread principal) des métadonnées à intégrer, ou None."""
        if not self.embed_tags_download_var.get():
            return None
        tab = self.tags_tab
        fields = {
            "track": tab.track_var.get(), "title": tab.title_var.get(),
            "artist": tab.artist_var.get(), "album": tab.album_var.get(),
            "year": tab.year_var.get(), "genre": tab.genre_var.get(),
        }
        meta = {
            "fields": fields,
            "title_from_filename": bool(self.title_from_filename_var.get()),
            "track_from_filename": bool(self.track_from_filename_var.get()),
            "cover": None,
        }
        if tab.enable_cover_var.get():
            cover_path = tab.cover_path_var.get().strip()
            if not cover_path or not os.path.isfile(cover_path):
                raise ValueError("« Ajouter une couverture » est coché dans l’onglet Métadonnées :\n"
                                 "veuillez choisir une image de couverture valide.")
            tmp = tab._prepare_cover_tmp(cover_path, bool(tab.square_cover_var.get()))
            try:
                with open(tmp, "rb") as f:
                    meta["cover"] = f.read()
            finally:
                try:
                    os.remove(tmp)
                except OSError:
                    pass

        summary = [f"{k} = {v.strip()}" for k, v in fields.items()
                   if v.strip() and not (k == "title" and meta["title_from_filename"])
                   and not (k == "track" and meta["track_from_filename"])]
        if meta["title_from_filename"]:
            summary.append("titre = nom du fichier")
        if meta["track_from_filename"]:
            summary.append("n° = n° du fichier")
        if meta["cover"]:
            summary.append("couverture personnalisée")
        self.log("🏷️ Métadonnées intégrées : " + (", ".join(summary) or "aucun champ renseigné"))
        return meta

    def _write_folder_cover(self, folder: str, jpeg_bytes: bytes) -> None:
        """Écrit cover.jpg dans le dossier (une fois par téléchargement, remplace l'existant)."""
        done = getattr(self, "_cover_dirs_written", None)
        if done is None:
            done = self._cover_dirs_written = set()
        key = os.path.abspath(folder)
        if key in done:
            return
        cover_path = os.path.join(folder, "cover.jpg")
        try:
            with open(cover_path, "wb") as f:
                f.write(jpeg_bytes)
            done.add(key)
            self.log(f"🖼️ Pochette : cover.jpg écrit ({cover_path})")
        except Exception as e:
            self.log(f"🖼️ Pochette : impossible d’écrire cover.jpg ({e})")

    def _apply_download_meta(self, final_path: str) -> None:
        meta = self._run_meta
        if not meta or not final_path:
            return
        if meta["cover"]:
            if self._embed_cover_into_audio(final_path, meta["cover"]):
                self.log("🖼️ Couverture personnalisée : insérée")
            else:
                self.log("🖼️ Couverture personnalisée : format non géré (mp3, m4a, flac, ogg, opus uniquement)")
        values = tags_for_file(final_path, meta["fields"], meta["title_from_filename"], meta["track_from_filename"])
        ok, detail = write_tags(final_path, values)
        self.log(("🏷️ Métadonnées : " if ok else "⚠️ Métadonnées non intégrées : ") + detail)

    def _playlist_items_for_run(self, url: str, dl_mode: str, limit_on: bool, limit_n: int):
        """Chaîne playlist_items yt-dlp tenant compte des titres ignorés, ou None."""
        sel = self._yt_ignore
        if dl_mode != DL_MODE_PLAYLIST or not sel or sel["url"] != url or not sel["excluded"]:
            return None
        if limit_on:
            try:
                count = max(2, min(int(limit_n), 1000))
            except Exception:
                count = sel["count"]
            return build_playlist_items(sel["excluded"], count, open_end=False)
        return build_playlist_items(sel["excluded"], sel["count"], open_end=True)

    def _ensure_playlist_subdir(self, base_outdir: str, url: str) -> str:
        """Crée un sous-dossier au nom de la playlist et renvoie son chemin (best effort)."""
        title = ""
        list_id = ""

        # 1) Extraire le list_id si présent
        try:
            pu = urllib.parse.urlparse(url)
            q = urllib.parse.parse_qs(pu.query or "")
            list_id = (q.get("list") or [""])[0]
        except Exception:
            list_id = ""

        # 2) Best effort : récupérer un titre lisible via yt_dlp (si dispo)
        try:
            import yt_dlp  # type: ignore

            ydl_opts = {
                "quiet": True,
                "no_warnings": True,
                "skip_download": True,
                "extract_flat": True,      # évite la résolution lourde
                "playlist_items": "1",     # juste pour obtenir le titre, pas toute la playlist
                "socket_timeout": 30,
                "retries": 5,
                "fragment_retries": 5,
            }
            runtime_path = getattr(self, "js_runtime_path", None)
            if runtime_path:
                ydl_opts["js_runtimes"] = {getattr(self, "js_runtime_name", "deno"): {"path": runtime_path}}
                ydl_opts["remote_components"] = ["ejs:github"]
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)

            if isinstance(info, dict):
                title = (info.get("title") or info.get("playlist_title") or info.get("playlist") or "").strip()
        except Exception:
            title = ""

        # 3) Nom du dossier
        name = (title or list_id or "playlist").strip()
        name = name.replace("/", "_").replace("\\", "_").replace(":", "_")
        name = re.sub(r"[\x00-\x1f\x7f]", "", name).strip()
        name = re.sub(r"\s+", " ", name)[:120].strip() or "playlist"

        out = os.path.join(base_outdir, name)
        try:
            os.makedirs(out, exist_ok=True)
            return out
        except Exception:
            return base_outdir
        
    def _normalize_playlist_double_numbering(self, downloaded_path: str) -> str:
        """
        Corrige le cas où un fichier de playlist se retrouve numéroté 2 fois, ex:
            "01 - 01 - Titre.ext"   -> "01 - Titre.ext"
            "001 - 001 - Titre.ext" -> "001 - Titre.ext"
        Best effort : si pas de match, retourne le chemin original.
        """
        try:
            folder = os.path.dirname(downloaded_path)
            name = os.path.basename(downloaded_path)

            # Exemple ciblé : "01 - 01 - ..."
            # On garde la 2e numérotation + le reste.
            m = re.match(r"^(\d{1,3})\s*-\s*(\d{1,3})\s*-\s*(.+)$", name)
            if not m:
                return downloaded_path

            n1 = m.group(1)
            n2 = m.group(2)
            rest = m.group(3)

            # On ne corrige que si les deux numéros sont identiques.
            if n1 != n2:
                return downloaded_path

            new_name = f"{n2} - {rest}"
            new_path = os.path.join(folder, new_name)

            # Évite d'écraser un fichier existant
            if os.path.exists(new_path):
                return downloaded_path

            os.rename(downloaded_path, new_path)
            self.log(f"🔧 Renommage playlist : {name} → {new_name}")
            return new_path

        except Exception:
            return downloaded_path


    def _embed_cover_into_audio(self, filepath: str, jpeg_bytes: bytes) -> bool:
        """Insère une pochette JPEG dans un fichier audio (MP3, M4A, FLAC, OGG, Opus)."""
        try:
            ext = os.path.splitext(filepath)[1].lower()

            if ext == ".mp3":
                audio = ID3(filepath)
                audio.delall("APIC")
                audio.add(APIC(
                    encoding=3,
                    mime="image/jpeg",
                    type=3,
                    desc="Cover",
                    data=jpeg_bytes
                ))
                audio.save(v2_version=3)
                return True

            elif ext in (".m4a", ".mp4"):
                audio = MP4(filepath)
                audio["covr"] = [MP4Cover(jpeg_bytes, imageformat=MP4Cover.FORMAT_JPEG)]
                audio.save()
                return True

            elif ext in (".flac", ".ogg", ".opus"):
                pic = Picture()
                pic.type = 3  # couverture (recto)
                pic.mime = "image/jpeg"
                pic.desc = "Cover"
                pic.data = jpeg_bytes
                try:
                    with Image.open(io.BytesIO(jpeg_bytes)) as im:
                        pic.width, pic.height = im.size
                    pic.depth = 24
                except Exception:
                    pass
                if ext == ".flac":
                    audio = FLAC(filepath)
                    audio.clear_pictures()
                    audio.add_picture(pic)
                else:
                    # Ogg Vorbis / Opus : image en base64 dans METADATA_BLOCK_PICTURE
                    audio = OggOpus(filepath) if ext == ".opus" else OggVorbis(filepath)
                    audio["metadata_block_picture"] = [base64.b64encode(pic.write()).decode("ascii")]
                audio.save()
                return True

            return False

        except Exception as e:
            self.log(f"🖼️ Pochette : échec insertion ({e})")
            return False




    def choose_outdir(self):
        """Choisit le dossier de sortie (sans rajouter de sous-dossier automatique)."""
        d = filedialog.askdirectory(
            initialdir=self.outdir_var.get() or os.path.expanduser("~")
        )
        if d:
            self.outdir_var.set(d)


    def log(self, msg: str):
        """Thread-safe: le worker peut appeler log() sans toucher Tk directement."""
        if msg is None:
            return
        s = str(msg)

        # Si on est dans le thread UI: write direct
        if threading.current_thread() is threading.main_thread():
            self._log_ui(s)
            return

        # Sinon: on queue et on schedule un flush dans le thread UI
        self._log_queue.append(s)
        if not self._log_flush_scheduled:
            self._log_flush_scheduled = True
            try:
                self.after(0, self._flush_log_queue)
            except Exception:
                pass

    def _log_ui(self, s: str):
        try:
            self.txt.configure(state="normal")
            self.txt.insert("end", s + "\n")
            self.txt.see("end")
            self.txt.configure(state="disabled")
        except Exception:
            # fenêtre peut être fermée
            pass

    def _flush_log_queue(self):
        self._log_flush_scheduled = False
        if not self._log_queue:
            return
        batch = self._log_queue[:]
        self._log_queue.clear()
        for s in batch:
            self._log_ui(s)


    def _check_tools(self):
        missing = []

        runtime_label = "QuickJS" if self.js_runtime_name == "quickjs" else "Deno"
        if not self.js_runtime_path:
            self.log("ℹ️ Runtime JavaScript embarqué absent : certaines vidéos YouTube peuvent échouer.")
        else:
            self.log(f"📦 {runtime_label} embarqué : support YouTube (JS challenge)")

        # ffmpeg/ffprobe via PATH ou tools/
        if not self.ffmpeg_path:
            missing.append("ffmpeg")
        if not self.ffprobe_path:
            missing.append("ffprobe")

        # yt-dlp : thon (recommandé) ou binaire (secours)
        ytdlp_ok = (getattr(self, "ytdlp_mode", "binary") == "module") or bool(getattr(self, "ytdlp_path", None))
        if not ytdlp_ok:
            missing.append("yt-dlp")

        if missing:
            self.log("⚠️ Outils manquants : " + ", ".join(missing))
            self.log("   - Installez le module Python yt-dlp (recommandé) : python -m pip install -U yt-dlp")
            self.log("   - (secours) installez le binaire yt-dlp dans le PATH")
            self.log("   - Installez ffmpeg/ffprobe OU mettez-les dans tools/<platform>/")
        else:
            # info sur la source
            if getattr(self, "ff", None) and self.ff.source == "TOOLS":
                self.log("📦 ffmpeg/ffprobe embarqués : utilisés depuis tools/")
            else:
                self.log("🧭 ffmpeg/ffprobe : trouvés dans le PATH")
            if getattr(self, "ytdlp_mode", "binary") == "module":
                self.log("🐍 yt-dlp : module Python (yt_dlp)")
            else:
                if getattr(self, "ytdlp", None) and self.ytdlp.source == "USER":
                    self.log("👤 yt-dlp utilisateur : utilisé depuis Application Support / AppData / .local/share")
                elif getattr(self, "ytdlp", None) and self.ytdlp.source == "TOOLS":
                    self.log("📦 yt-dlp embarqué : utilisé depuis tools/")
                else:
                    self.log("🧭 yt-dlp : trouvé dans le PATH")

            self.log("✅ Outils détectés : yt-dlp, ffmpeg, ffprobe.")

        self.log(f"📁 Dossier de sortie actuel : {self.outdir_var.get()}")

    def _ffmpeg_has_encoder(self, encoder_name: str) -> bool:
        """Retourne True si l'encodeur est listé par ffmpeg -encoders."""
        if not self.ffmpeg_path:
            return False
        try:
            out = subprocess.check_output(
                [self.ffmpeg_path, "-hide_banner", "-encoders"],
                text=True,
                stderr=subprocess.STDOUT,
            )
            return encoder_name in out
        except Exception:
            return False

    # ----------------- Run logic -----------------

    def start(self):
        # (Option UX) Toujours revenir sur Général quand on démarre (pour voir le journal)
        self.nb.select(self._scroll_tabs["general"].outer)

        base_out = self.outdir_var.get().strip()
        if not base_out:
            messagebox.showwarning("Dossier manquant", "Veuillez choisir un dossier de sortie.")
            return

        outdir = base_out


        u = (self.url_var.get() or "").strip()
        urls = [u] if u else []

        if not urls:
            messagebox.showwarning("URL manquante", "Veuillez saisir une URL vidéo, un lecteur Audiomeans ou une page de podcast.")
            return


        if not os.path.isdir(outdir):
            try:
                os.makedirs(outdir, exist_ok=True)
            except Exception as e:
                messagebox.showerror("Erreur dossier", f"Impossible de créer le dossier :\n{outdir}\n\n{e}")
                return

        try:
            valid_urls = all(urllib.parse.urlsplit(u).scheme in ("http", "https") and urllib.parse.urlsplit(u).hostname for u in urls)
        except ValueError:
            valid_urls = False
        if not valid_urls:
            messagebox.showwarning("URL invalide", "Veuillez saisir une adresse HTTP ou HTTPS complète.")
            return

        self.btn_start.configure(state="disabled")
        self.btn_stop.configure(state="normal")
        self.stop_flag.clear()
        self.progress.start(10)

        # Mode téléchargement (playlist / single) + limite éventuelle
        dl_mode = (self.download_mode_var.get().strip() if hasattr(self, "download_mode_var") else DL_MODE_SINGLE) or DL_MODE_SINGLE
        limit_on = bool(self.playlist_limit_enabled_var.get()) if hasattr(self, "playlist_limit_enabled_var") else False
        try:
            limit_n = int(self.playlist_limit_n_var.get() or 0) if hasattr(self, "playlist_limit_n_var") else 0
        except Exception:
            limit_n = 0

        self._run_playlist_items = self._playlist_items_for_run(u, dl_mode, limit_on, limit_n)
        self._cover_dirs_written = set()

        try:
            self._run_meta = self._snapshot_download_meta()
        except Exception as e:
            self.btn_start.configure(state="normal")
            self.btn_stop.configure(state="disabled")
            self.progress.stop()
            messagebox.showerror("Métadonnées", str(e))
            return
        if self._run_playlist_items:
            self.log(f"🚫 Titres ignorés : {len(self._yt_ignore['excluded'])} (renumérotation à la suite).")

        self.worker_thread = threading.Thread(
            target=self._worker_queue,
            args=(urls, outdir, dl_mode, limit_on, limit_n),
            daemon=True
        )
        self.worker_thread.start()
        
    def _set_active_proc(self, proc):
        self.active_proc = proc

    def _clear_active_proc(self, proc):
        if self.active_proc is proc:
            self.active_proc = None

        
    def stop(self):
        # 1️⃣ Signal coopératif global
        self.stop_flag.set()
        self.log("⏹️ Arrêt demandé…")

        proc = getattr(self, "active_proc", None)
        if proc is None:
            # Rien à tuer immédiatement, mais le stop_flag suffira à interrompre les boucles / hooks
            return

        try:
            # 2️⃣ Tentative d’arrêt propre
            self.log("🛑 Tentative d’arrêt du processus en cours…")
            proc.terminate()

            # 3️⃣ On laisse une courte chance de sortie propre
            try:
                proc.wait(timeout=3)
                self.log("✅ Processus arrêté proprement")
            except Exception:
                # 4️⃣ Si bloqué → exécution forcée
                self.log("⚠️ Processus bloqué, arrêt forcé")
                proc.kill()

                # IMPORTANT: fermer les pipes pour débloquer la lecture côté run_subprocess()
                try:
                    if getattr(proc, "stdout", None):
                        proc.stdout.close()
                except Exception:
                    pass
                try:
                    if getattr(proc, "stderr", None):
                        proc.stderr.close()
                except Exception:
                    pass


        except Exception as e:
            self.log(f"⚠️ Erreur lors de l’arrêt du processus : {e}")

        finally:
            self.active_proc = None



    def _finish(self, ok: bool, msg: str):
        self.progress.stop()
        self.btn_start.configure(state="normal")
        self.btn_stop.configure(state="disabled")

        if ok:
            self._last_download_error_msg = ""
            self._last_download_error_kind = ""
            self.log("✅ Terminé : " + msg)
            messagebox.showinfo("Terminé", msg)
            return

        # Si l'utilisateur a demandé l'arrêt, on ne traite pas ça comme une "erreur"
        # (l'échec du processus tué par l'arrêt ne doit pas proposer de mise à jour yt-dlp)
        user_stopped = self.stop_flag.is_set()
        if user_stopped or msg.strip().startswith("⏹️") or "Arrêté par l’utilisateur" in msg or "Annulé" in msg:
            self._last_download_error_msg = ""
            self._last_download_error_kind = ""
            if user_stopped:
                msg = "Arrêté par l’utilisateur."
            self.log("⏹️ " + msg)
            messagebox.showinfo("Arrêt", msg)
            return

        self._last_download_error_msg = msg
        self._last_download_error_kind = "ytdlp" if self._error_looks_like_ytdlp_issue(msg) else ""

        self.log("❌ Erreur : " + msg)
        messagebox.showerror("Erreur", msg)

        # Après affichage de l'erreur, proposer une mise à jour si cela y ressemble vraiment
        self._offer_ytdlp_update_after_failure(msg)

    def _worker_queue(self, urls: list[str], outdir: str, dl_mode: str, limit_on: bool, limit_n: int):
        try:
            fmt = self.audio_format_var.get().strip().lower()

            for idx, url in enumerate(urls, start=1):
                if self.stop_flag.is_set():
                    self.after(0, self._finish, False, "Arrêté par l’utilisateur.")
                    return

                self.log("")
                self.log(f"==================== {idx}/{len(urls)} ====================")
                self.log(f"URL : {url}")

                if is_twitch(url):
                    self.log("🎯 Plateforme détectée : Twitch (VOD) — téléchargement Audio_Only")
                    ok, final_msg = self._pipeline_download_and_convert(url, outdir, fmt, platform="twitch", dl_mode=dl_mode, limit_on=limit_on, limit_n=limit_n)
                else:
                    self.log("🎯 Recherche de la source audio…")
                    ok, final_msg = self._pipeline_download_and_convert(url, outdir, fmt, platform="youtube" if is_youtube(url) else "generic", dl_mode=dl_mode, limit_on=limit_on, limit_n=limit_n)

                if not ok:
                    self.after(0, self._finish, False, final_msg)
                    return

            self.after(0, self._finish, True, f"{len(urls)} URL traitée(s) avec succès.")

        except Exception as e:
            self.after(0, self._finish, False, str(e))

    # -------------- Download + Convert (unifié) --------------
    
    def _yt_thumbnail_url_best_effort(self, url: str) -> str | None:
        """Retourne une URL de miniature YouTube (best effort).

        Stratégie:
        - Essaie via le module yt_dlp si disponible.
        - Sinon, essaie via le binaire yt-dlp (si présent).
        - Choisit la meilleure miniature (surface max) si la liste 'thumbnails' existe,
        sinon fallback sur le champ 'thumbnail'.
        """
        if self.stop_flag.is_set():
            return None

        # -------- 1) via module yt_dlp --------
        try:
            import yt_dlp  # type: ignore

            ydl_opts = {
                "quiet": True,
                "no_warnings": True,
                "skip_download": True,
                "socket_timeout": 10,
                "retries": 3,
                "fragment_retries": 3,
                # éviter de dérouler toute une playlist si jamais l’URL est ambiguë
                "noplaylist": True,
            }

            runtime_path = getattr(self, "js_runtime_path", None)
            if runtime_path:
                ydl_opts["js_runtimes"] = {getattr(self, "js_runtime_name", "deno"): {"path": runtime_path}}
                ydl_opts["remote_components"] = ["ejs:github"]
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)

            if isinstance(info, dict) and info.get("entries"):
                # parfois, certaines URLs renvoient une structure playlist; on prend le 1er
                try:
                    first = next(iter(info["entries"]))
                    if isinstance(first, dict):
                        info = first
                except Exception:
                    pass

            if not isinstance(info, dict):
                return None

            thumbs = info.get("thumbnails") or []
            best_url = None
            best_score = -1

            for t in thumbs:
                if self.stop_flag.is_set():
                    return None
                if not isinstance(t, dict):
                    continue
                u = t.get("url")
                if not u:
                    continue
                w = int(t.get("width") or 0)
                h = int(t.get("height") or 0)
                score = w * h
                if score > best_score:
                    best_score = score
                    best_url = u

            if best_url:
                return str(best_url)

            u2 = info.get("thumbnail")
            return str(u2) if u2 else None

        except Exception:
            pass

        if self.stop_flag.is_set():
            return None

        # -------- 2) via binaire yt-dlp (secours) --------
        try:
            ytdlp_path = getattr(self, "ytdlp_path", None)
            if not ytdlp_path:
                return None

            cmd = [
                ytdlp_path,
                "-J",
                "--no-warnings",
                "--no-playlist",
                url,
            ]
            runtime_path = getattr(self, "js_runtime_path", None)
            if runtime_path:
                runtime_name = getattr(self, "js_runtime_name", "deno")
                if runtime_name == "quickjs":
                    cmd += ["--ignore-config", "--no-js-runtimes"]
                cmd += ["--js-runtimes", f"{runtime_name}:{runtime_path}", "--remote-components", "ejs:github"]
            rc, out = self._run_subprocess_collect(cmd)
            if rc != 0 or not out:
                return None

            data = json.loads(out)
            if isinstance(data, dict) and data.get("entries"):
                try:
                    first = next(iter(data["entries"]))
                    if isinstance(first, dict):
                        data = first
                except Exception:
                    pass

            if not isinstance(data, dict):
                return None

            thumbs = data.get("thumbnails") or []
            best_url = None
            best_score = -1

            for t in thumbs:
                if self.stop_flag.is_set():
                    return None
                if not isinstance(t, dict):
                    continue
                u = t.get("url")
                if not u:
                    continue
                w = int(t.get("width") or 0)
                h = int(t.get("height") or 0)
                score = w * h
                if score > best_score:
                    best_score = score
                    best_url = u

            if best_url:
                return str(best_url)

            u2 = data.get("thumbnail")
            return str(u2) if u2 else None

        except Exception:
            return None


    def _cover_jpeg_bytes_from_url(self, img_url: str) -> bytes | None:
        """
        Télécharge l'image, recadre au carré centré, resize 1000x1000, encode en JPEG.

        Important:
        - Respecte self.stop_flag (annulation utilisateur)
        - Lecture réseau en "chunks" (évite un read() bloquant trop longtemps)
        - Taille max de sécurité
        """
        if self.stop_flag.is_set():
            return None

        try:
            req = urllib.request.Request(
                img_url,
                headers={"User-Agent": "Mozilla/5.0"}
            )

            # Timeout plus court: si le réseau/serveur traîne, on ne fige pas l'app trop longtemps
            with urllib.request.urlopen(req, timeout=6) as r:
                chunks: list[bytes] = []
                total = 0
                max_bytes = 20 * 1024 * 1024  # 20 MB (sécurité)

                while True:
                    if self.stop_flag.is_set():
                        return None

                    buf = r.read(64 * 1024)  # 64 KB
                    if not buf:
                        break

                    total += len(buf)
                    if total > max_bytes:
                        return None

                    chunks.append(buf)

                raw = b"".join(chunks)

        except Exception:
            return None

        if self.stop_flag.is_set():
            return None

        try:
            im = Image.open(BytesIO(raw)).convert("RGB")
        except Exception:
            return None

        if self.stop_flag.is_set():
            return None

        w, h = im.size
        s = min(w, h)
        left = (w - s) // 2
        top = (h - s) // 2
        im = im.crop((left, top, left + s, top + s))

        if self.stop_flag.is_set():
            return None

        im = im.resize((1000, 1000))

        out = BytesIO()
        try:
            im.save(out, format="JPEG", quality=92, optimize=True)
        except Exception:
            return None

        return out.getvalue()

    

    def _pipeline_download_and_convert(
        self,
        url: str,
        outdir: str,
        fmt: str,
        platform: str,
        dl_mode: str,
        limit_on: bool,
        limit_n: int,
        audio_info=None
    ):
        """
        Télécharge un fichier audio (intermédiaire) avec yt-dlp,
        puis convertit avec ffmpeg.
        """

        if self.stop_flag.is_set():
            return False, "⏹️ Annulé par l’utilisateur"
        # Dossier « album » (playlist/série) où écrire cover.jpg ; jamais pour un fichier seul
        album_dir = None
        if audio_info and "_klmp3_album_dir" in audio_info:
            audio_info = dict(audio_info)
            album_dir = audio_info.pop("_klmp3_album_dir")
        if audio_info is None and platform not in ("youtube", "twitch"):
            audio_info = resolve_audiomeans(url, self.log)
            if audio_info:
                platform = "audiomeans"
                dl_mode = DL_MODE_SINGLE
            else:
                audio_info = resolve_web_podcast(url, self.log)
                if audio_info:
                    platform = "web_podcast"
                    self.log("🎙️ Podcasts web : audio détecté.")
        if audio_info and "entries" in audio_info:
            entries = audio_info["entries"]
            if dl_mode != DL_MODE_PLAYLIST:
                entries = entries[:1]
            elif limit_on:
                entries = entries[:max(1, min(int(limit_n), 1000))]
            else:
                entries = entries[:1000]
            multiple_files = len(entries) > 1
            from yt_dlp.utils import sanitize_filename
            if multiple_files:
                folder = sanitize_filename(audio_info["title"], restricted=False)[:150].strip(" .") or "Podcast"
                outdir = os.path.join(outdir, folder)
                os.makedirs(outdir, exist_ok=True)
            for index, entry in enumerate(entries, 1):
                if self.stop_flag.is_set():
                    return False, "⏹️ Annulé par l’utilisateur"
                item = dict(entry)
                if item.get("episode_url"):
                    self.log(f"🎙️ Résolution de l’épisode {index}/{len(entries)}…")
                    item = resolve_web_podcast(item["episode_url"], self.log)
                    if not item or "entries" in item:
                        return False, f"Podcasts web : audio introuvable pour l’épisode {index}."
                    item = dict(item)
                    item.setdefault("album", audio_info["title"])
                if multiple_files:
                    item["title"] = f"{index:0{max(2, len(str(len(entries))))}d} - {item['title']}"
                    item["_klmp3_album_dir"] = outdir
                ok, message = self._pipeline_download_and_convert(
                    url, outdir, fmt, "web_podcast", DL_MODE_SINGLE, False, 0, audio_info=item)
                if not ok:
                    return False, message
            return True, f"✅ {len(entries)} épisode(s) téléchargé(s) et converti(s)."
        if audio_info:
            dl_mode = DL_MODE_SINGLE
        if self.stop_flag.is_set():
            return False, "⏹️ Annulé par l’utilisateur"

        url_outdir = outdir

        if platform == "youtube" and dl_mode == DL_MODE_PLAYLIST:
            self.log("📁 Préparation du dossier de playlist…")
            url_outdir = self._ensure_playlist_subdir(outdir, url)

        if platform == "youtube" and dl_mode == DL_MODE_PLAYLIST:
            album_dir = url_outdir

        # Template nom de fichier
        if platform == "youtube" and dl_mode == DL_MODE_PLAYLIST:
            pad = 3
            if limit_on:
                try:
                    n = int(limit_n)
                except Exception:
                    n = 0
                if 1 <= n <= 99:
                    pad = 2

            # Titres ignorés : numérotation à la suite (1..N) et non position d'origine
            number_field = "playlist_autonumber" if self._run_playlist_items else "playlist_index"
            outtmpl = os.path.join(
                url_outdir,
                f"%({number_field})0{pad}d - %(title).200s.%(ext)s"
            )
        else:
            outtmpl = os.path.join(url_outdir, "%(title).200s.%(ext)s")

        if audio_info:
            # Isolate source files from existing outputs, including other recent
            # downloads. Keep the original title through yt-dlp's sanitization.
            with tempfile.TemporaryDirectory(prefix="klmp3-podcast-") as staging:
                ok, downloaded = self._download_audio(
                    url, os.path.join(staging, "%(title).180s.%(ext)s"),
                    platform, dl_mode, limit_on, limit_n, audio_info=audio_info,
                )
                if ok:
                    name = os.path.splitext(os.path.basename(downloaded))[0]
                    candidate = name
                    index = 2
                    while any(os.path.exists(os.path.join(outdir, candidate + ext))
                              for ext in ("." + fmt, ".klmp3-source")):
                        candidate = f"{name} ({index:02d})"
                        index += 1
                    source = os.path.join(outdir, candidate + ".klmp3-source")
                    shutil.move(downloaded, source)
                    downloaded = source
                    if platform == "web_podcast":
                        try:
                            from mutagen import File as AudioFile
                            tags = AudioFile(source, easy=True)
                            if tags is not None:
                                if tags.tags is None:
                                    tags.add_tags()
                                for key, value in {
                                    "title": audio_info.get("track") or audio_info.get("title"),
                                    "artist": audio_info.get("artist"),
                                    "album": audio_info.get("album"),
                                    "date": audio_info.get("release_date"),
                                }.items():
                                    if value:
                                        tags[key] = [str(value)]
                                tags.save()
                        except Exception:
                            self.log("Métadonnées du podcast non insérées ; poursuite de la conversion.")
        else:
            ok, downloaded = self._download_audio(
                url, outtmpl, platform=platform, dl_mode=dl_mode,
                limit_on=limit_on, limit_n=limit_n,
            )

        if not ok:
            return False, downloaded

        downloaded_paths = (
            [downloaded] if isinstance(downloaded, str)
            else list(downloaded)
        )

        converted = 0
        final_path = ""

        for downloaded_path in downloaded_paths:

            if platform == "youtube" and dl_mode == DL_MODE_PLAYLIST:
                downloaded_path = self._normalize_playlist_double_numbering(downloaded_path)

            # Annulation AVANT conversion
            if self.stop_flag.is_set():
                self.log("⏹️ Annulation demandée — nettoyage en cours…")
                self._cleanup_partials_for(downloaded_path, platform)
                return False, "⏹️ Annulé par l’utilisateur\n🧹 Fichiers temporaires nettoyés"

            self.log(f"📦 Intermédiaire : {downloaded_path}")

            # Conversion
            if self.normalize_enabled_var.get():
                mode = self.normalization_mode_var.get().strip()
                if mode == NORM_MODE_TWO_PASS:
                    ok2, msg_or_final = self.normalize_two_pass(downloaded_path, fmt)
                else:
                    ok2, msg_or_final = self.normalize_one_pass(downloaded_path, fmt)
            else:
                ok2, msg_or_final = self._convert_audio(downloaded_path, fmt)

            if not ok2:
                if self.stop_flag.is_set():
                    self.log("🧹 Annulation pendant conversion — nettoyage…")
                    self._cleanup_partials_for(downloaded_path, platform)
                    return False, "⏹️ Annulé par l’utilisateur\n🧹 Fichiers temporaires nettoyés"

                if platform in ("audiomeans", "web_podcast"):
                    self._cleanup_partials_for(downloaded_path, platform)
                return False, msg_or_final

            final_path = msg_or_final
            self.log(f"🎧 Sortie : {final_path}")
            converted += 1

            # Annulation AVANT pochette
            if self.stop_flag.is_set():
                self.log("⏹️ Annulation demandée — arrêt avant traitement pochette…")
                self._cleanup_partials_for(downloaded_path, platform)
                return False, "⏹️ Annulé par l’utilisateur\n🧹 Fichiers temporaires nettoyés"

                        # --- Pochette YouTube (best effort) ---
            try:
                run_meta = getattr(self, "_run_meta", None)
                custom_cover = bool(run_meta and run_meta["cover"])
                if custom_cover and album_dir:
                    self._write_folder_cover(album_dir, run_meta["cover"])
                if platform in ("youtube", "audiomeans", "web_podcast") and bool(self.fetch_cover_var.get()) and not custom_cover:

                    if self.stop_flag.is_set():
                        self.log("⏹️ Annulation demandée — arrêt avant récupération miniature…")
                        self._cleanup_partials_for(downloaded_path, platform)
                        return False, "⏹️ Annulé par l’utilisateur\n🧹 Fichiers temporaires nettoyés"

                    self.log("🖼️ Pochette : récupération du visuel…")
                    thumb_url = audio_info.get("thumbnail") if audio_info else self._yt_thumbnail_url_best_effort(url)

                    if thumb_url:
                        self.log("🖼️ Pochette : miniature OK")
                        jpeg_bytes = self._cover_jpeg_bytes_from_url(thumb_url)

                        if jpeg_bytes:

                            # Playlist / série : cover.jpg à la racine du dossier
                            if album_dir:
                                self._write_folder_cover(album_dir, jpeg_bytes)

                            try:
                                ok_cover = self._embed_cover_into_audio(final_path, jpeg_bytes)
                                if ok_cover:
                                    self.log("🖼️ Pochette : insérée dans le fichier")
                                else:
                                    self.log("🖼️ Pochette : format non géré (mp3, m4a, flac, ogg, opus uniquement)")
                            except Exception as e:
                                self.log(f"🖼️ Pochette : échec insertion ({e})")

                        else:
                            self.log("🖼️ Pochette : échec téléchargement/traitement image")
                    else:
                        self.log("🖼️ Pochette : miniature introuvable (best effort)")

            finally:
                # Nettoyage intermédiaire (robuste)
                self._safe_remove(downloaded_path)

                # Nettoyage “large” : .part + variantes usuelles autour du fichier intermédiaire
                try:
                    folder = os.path.dirname(downloaded_path)
                    base = os.path.basename(downloaded_path)
                    stem, _ext = os.path.splitext(base)

                    # Fichiers partiels classiques
                    self._safe_remove(os.path.join(folder, base + ".part"))
                    self._safe_remove(os.path.join(folder, stem + ".part"))

                    # Variantes d’extensions possibles (selon ce que yt-dlp sort)
                    for ext in (() if platform in ("audiomeans", "web_podcast") else (".webm", ".m4a", ".mp4", ".opus", ".ogg", ".mkv")):
                        candidate = os.path.join(folder, stem + ext)
                        # sécurité : ne jamais supprimer le fichier final
                        if os.path.abspath(candidate) != os.path.abspath(final_path):
                            self._safe_remove(candidate)

                except Exception:
                    pass


            # Options : métadonnées de l'onglet Métadonnées (fin d'extraction + conversion)
            if getattr(self, "_run_meta", None):
                self._apply_download_meta(final_path)

            # Nettoyage fragments Twitch éventuels
            if platform == "twitch":
                try:
                    folder = os.path.dirname(downloaded_path)
                    base = os.path.basename(downloaded_path)

                    prefix_a = base + ".part-Frag"
                    prefix_b = base + "-Frag"

                    for name in os.listdir(folder):
                        if name.startswith(prefix_a) or name.startswith(prefix_b):
                            self._safe_remove(os.path.join(folder, name))
                except Exception:
                    pass

        # Résumé final
        folder = os.path.dirname(final_path) if converted else ""
        msg_lines = [
            "✅ Conversion terminée",
            f"🎧 {converted} fichier{'s' if converted > 1 else ''} converti{'s' if converted > 1 else ''}",
        ]

        if folder:
            msg_lines.append(f"📁 Dossier : {folder}")

        return True, "\n".join(msg_lines)


    def _download_audio(self, url: str, outtmpl: str, platform: str, dl_mode: str, limit_on: bool, limit_n: int, audio_info=None):

        """
        Retourne (ok, path_ou_message).
        """
        # yt-dlp : on ne convertit pas ici, on télécharge la meilleure piste audio.
        # Twitch : Audio_Only
        # YouTube : bestaudio/best
        if platform == "twitch":
            fmt_sel = "Audio_Only"
        else:
            fmt_sel = "bestaudio[protocol!*=m3u8]/bestaudio/best"

        t0 = time.time()  # repère temporel pour retrouver tous les fichiers (playlist)

        # YouTube : sur Windows on peut préférer le mode binaire (cookies/JS).
        # Sous Windows : en venv, on préfère le module (plus souple).
        # En app packagée (PyInstaller), on force le binaire pour éviter les effets de bord.
        frozen = getattr(sys, "frozen", False)
        if platform == "youtube" and sys.platform.startswith("win") and frozen:
            self.ytdlp_mode = "binary"

        # lazy resolve yt-dlp path when switching to binary at runtime
        if self.ytdlp_mode == "binary":
            self.ytdlp = find_ytdlp_tools_first()
            self.ytdlp_path = self.ytdlp.path

            # Si un binaire est trouvé mais invalide, on retombe sur le module si possible
            if self.ytdlp_path:
                ok_probe, _detail_probe = self._probe_ytdlp_binary(self.ytdlp_path)
                if not ok_probe and ytdlp_module_available():
                    self.log("⚠️ yt-dlp binaire invalide au moment du téléchargement : repli sur le module Python.")
                    self.ytdlp_mode = "module"

        # yt-dlp : Option 1 (distribution) => utiliser l'API Python du module yt_dlp.
        # IMPORTANT : dans une app PyInstaller "windowed", appeler `sys.executable -m yt_dlp`
        # relance l'exécutable (et donc une 2e fenêtre) au lieu de lancer un interpréteur Python.
        # Donc : si le module est dispo -> API. Sinon -> binaire dans le PATH.

        if getattr(self, "ytdlp_mode", "binary") == "module":
            try:
                import yt_dlp
                from yt_dlp.utils import DownloadCancelled
            except Exception:
                # On retombe sur le mode binaire ci-dessous
                self.ytdlp_mode = "binary"

        downloaded_path = None
        
        # ⏹️ Arrêt demandé AVANT lancement yt-dlp
        if self.stop_flag.is_set():
            self.log("⏹️ Annulation avant téléchargement")
            return False, "⏹️ Annulé par l’utilisateur"


        # Id vidéo (pour retrouver le fichier même si “déjà téléchargé”)
        video_id = None
        if platform == "youtube":
            m_id = re.search(r"(?:v=|\/)([0-9A-Za-z_-]{11})(?:[?&]|$)", url)
            if m_id:
                video_id = m_id.group(1)


        if getattr(self, "ytdlp_mode", "binary") == "module":
            self.log("▶️ yt-dlp (module) : téléchargement…")

            def hook(d):
                nonlocal downloaded_path
                # 🔥 IMPORTANT : récupérer le chemin dès "downloading"
                fn = d.get("filename") or d.get("tmpfilename") or d.get("_filename")
                if fn:
                    downloaded_path = os.path.normpath(fn)
                # Annulation utilisateur
                if getattr(self, 'stop_flag', None) is not None and self.stop_flag.is_set():
                    raise DownloadCancelled()

                status = d.get("status")
                if status == "downloading":
                    # Log léger (évite de spammer trop)
                    pct = d.get("_percent_str")
                    spd = d.get("_speed_str")
                    eta = d.get("_eta_str")
                    msg = "⬇️"
                    if pct:
                        msg += f" {pct}"
                    if spd:
                        msg += f" {spd}"
                    if eta:
                        msg += f" ETA {eta}"
                    self.log(msg)

                elif status == "finished":
                    downloaded_path = d.get("filename")
                    if downloaded_path:
                        self.log(f"✅ Téléchargé : {downloaded_path}")

            class _YDLLogger:
                def __init__(self, log_fn):
                    self._log = log_fn
                def debug(self, msg):
                    # yt_dlp envoie beaucoup de debug; on filtre
                    if msg and ("[download]" in msg or "Destination" in msg or "Merging" in msg):
                        self._log(msg)
                def warning(self, msg):
                    if msg:
                        self._log("⚠️ " + msg)
                def error(self, msg):
                    if msg:
                        self._log("❌ " + msg)

            ydl_opts = {
                "format": fmt_sel,
                "outtmpl": outtmpl,
                "noplaylist": (dl_mode != DL_MODE_PLAYLIST),
                "quiet": True,
                "no_warnings": True,
                "progress_hooks": [hook],
                "logger": _YDLLogger(self.log),

                # Robustesse réseau (utile en Wi-Fi faible)
                "socket_timeout": 300,
                "retries": 20,
                "fragment_retries": 50,
                "concurrent_fragment_downloads": 1,
                "retry_sleep_functions": {"http": lambda n: 1},
            }

            # Nettoyage des fragments (.part-Frag...) : on ne garde PAS ces temporaires.
            # La checkbox "Conserver le fichier intermédiaire" concerne le fichier final téléchargé (mp4/webm),
            # pas les fragments HLS.
            ydl_opts["keep_fragments"] = False

            # Évite le fichier principal .part (moins de bazar, mais empêche la reprise)
            ydl_opts["nopart"] = True



            # Playlist : limite éventuelle
            if dl_mode == DL_MODE_PLAYLIST and limit_on:
                try:
                    n = int(limit_n)
                except Exception:
                    n = 0
                if 2 <= n <= 1000:
                    ydl_opts["playlistend"] = n
            if dl_mode == DL_MODE_PLAYLIST and self._run_playlist_items:
                ydl_opts["playlist_items"] = self._run_playlist_items
            # YouTube : cookies depuis le navigateur (selon choix utilisateur)
            if platform == "youtube":
                token = (self.yt_browser_token_var.get().strip() if getattr(self, "yt_browser_token_var", None) else "") or "firefox"
                label = YTB_BROWSER_TOKEN_TO_LABEL.get(token, token)
                ydl_opts["cookiesfrombrowser"] = (token,)
                self.log(f"🍪 Cookies YouTube : lecture depuis le navigateur ({label})")

            runtime_name = getattr(self, "js_runtime_name", "deno")
            runtime_path = getattr(self, "js_runtime_path", None)
            # Also cover generic pages that yt-dlp may resolve to YouTube.
            if platform == "youtube" or runtime_name == "quickjs":
                if runtime_path and os.path.isfile(runtime_path):
                    ydl_opts["js_runtimes"] = {runtime_name: {"path": runtime_path}}
                    ydl_opts["remote_components"] = ["ejs:github"]
                else:
                    self.log("⚠️ Runtime JavaScript embarqué introuvable : certaines vidéos YouTube peuvent échouer.")

            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    if audio_info:
                        ydl.process_ie_result(dict(audio_info), download=True)
                        rc = 0
                    else:
                        rc = ydl.download([url])
                if rc != 0:
                    return False, f"yt-dlp (module) a échoué (code {rc})."
            except DownloadCancelled:
                self._cleanup_partials_for(downloaded_path, platform)
                return False, "⏹️ Annulé par l’utilisateur\n🧹 Fichiers temporaires nettoyés"
            except Exception as e:
                return False, f"yt-dlp (module) a échoué : {e}"

        else:
            # Secours : binaire yt-dlp (PATH ou tools/<platform>/)
            # IMPORTANT : en mode packagé (PyInstaller), sys.executable == l'app (.exe).
            # Donc on INTERDIT le fallback `sys.executable -m yt_dlp` (sinon double instance).
            frozen = getattr(sys, "frozen", False)
            if frozen and not getattr(self, "ytdlp_path", None):
                return False, "Mode packagé : yt-dlp.exe introuvable. Placez-le dans tools/<platform>/ (ex: tools/windows-x86_64/yt-dlp.exe)."

            cmd = [self.ytdlp_path, "--ignore-config"] if getattr(self, "ytdlp_path", None) else [sys.executable, "-m", "yt_dlp", "--ignore-config"]

            cmd += [
                *([] if audio_info else [url]),
                '-f', fmt_sel,
                '-o', outtmpl,
                '--newline',
                '--no-warnings',
            ]

            # Robustesse réseau (timeouts/retries)
            cmd += [
                "--socket-timeout", "300",
                "--retries", "20",
                "--fragment-retries", "50",
                "--concurrent-fragments", "1",
                "--retry-sleep", "1",             # petite pause entre retries (évite boucle folle)

                # Nettoyage fragments HLS/DASH (Twitch) :
                "--no-keep-fragments",
            ]

            # Évite le .part principal (moins de bazar, mais empêche la reprise)
            cmd += ["--no-part"]



            # Respect du mode choisi (single vs playlist)
            if dl_mode == DL_MODE_PLAYLIST:
                cmd += ["--yes-playlist"]
                if limit_on:
                    try:
                        n = int(limit_n)
                    except Exception:
                        n = 0
                    if 2 <= n <= 1000:
                        cmd += ["--playlist-end", str(n)]
                if self._run_playlist_items:
                    cmd += ["--playlist-items", self._run_playlist_items]
            else:
                cmd += ["--no-playlist"]
            # Cookies/JS runtime : pour YouTube, en single OU playlist
            if ("youtube.com" in url) or ("youtu.be" in url):
                token = (self.yt_browser_token_var.get().strip() if getattr(self, "yt_browser_token_var", None) else "") or "firefox"
                label = YTB_BROWSER_TOKEN_TO_LABEL.get(token, token)
                cmd += ["--cookies-from-browser", token]
                self.log(f"🍪 Cookies YouTube : lecture depuis le navigateur ({label})")

                # (IMPORTANT) Ne pas forcer player_client=tv_embedded : peut déclencher "unavailable" sur certains réseaux/VPN



            runtime_path = getattr(self, "js_runtime_path", None)
            if runtime_path:
                runtime_name = getattr(self, "js_runtime_name", "deno")
                # CLI enables Deno by default: explicitly disable it for QuickJS.
                if runtime_name == "quickjs":
                    cmd += ["--no-js-runtimes"]
                cmd += ["--js-runtimes", f"{runtime_name}:{runtime_path}", "--remote-components", "ejs:github"]

            self.log("▶️ yt-dlp (binaire) : téléchargement podcast…" if audio_info else "▶️ yt-dlp (binaire) : " + " ".join(cmd))

            dest_re = re.compile(r"Destination:\s(.+)$")

            def on_line(line: str):
                nonlocal downloaded_path
                self.log(line)
                m = dest_re.search(line)
                if m:
                    downloaded_path = m.group(1).strip()

            # The CLI accepts the same info dict as the Python API. This
            # private temporary file is removed even on cancellation/failure;
            # it contains the server-provided URL, never a persisted cache.
            with tempfile.TemporaryDirectory(prefix="klmp3-info-") as info_dir:
                if audio_info:
                    info_path = os.path.join(info_dir, "episode.json")
                    with open(info_path, "w", encoding="utf-8") as info_file:
                        json.dump(audio_info, info_file)
                    cmd += ["--load-info-json", info_path]
                rc = run_subprocess(
                    cmd, on_line, self.stop_flag,
                    set_proc=self._set_active_proc,
                    clear_proc=self._clear_active_proc
                )

            if rc == 130:
                self._cleanup_partials_for(downloaded_path, platform)
                return False, "⏹️ Annulé par l’utilisateur\n🧹 Fichiers temporaires nettoyés"
            if rc != 0:
                return False, f"yt-dlp a échoué (code {rc})."

        # --- Récupération du/des fichier(s) téléchargé(s) ---
        downloaded_paths = []
        if downloaded_path:
            cand = downloaded_path.strip().strip('"')
            cand = os.path.normpath(cand)
            if os.path.isfile(cand):
                downloaded_paths.append(cand)

        folder = os.path.dirname(outtmpl)
        if not os.path.isdir(folder):
            folder = os.path.dirname(folder)

        exts = ('.m4a', '.mp4', '.webm', '.mkv', '.mp3', '.aac', '.ogg', '.opus')
        recent = []
        try:
            for name in os.listdir(folder):
                low = name.lower()
                if low.endswith('.part'):
                    continue
                if not any(low.endswith(ext) for ext in exts):
                    continue
                p = os.path.join(folder, name)
                try:
                    mt = os.path.getmtime(p)
                except Exception:
                    continue
                # marge de 3 secondes pour les FS/horloges
                if mt >= (t0 - 3):
                    recent.append((mt, p))
        except Exception:
            recent = []

        for _mt, p in sorted(recent, key=lambda x: x[0]):
            if os.path.isfile(p) and p not in downloaded_paths:
                downloaded_paths.append(p)

        if not downloaded_paths:
            return False, "Impossible de trouver le fichier téléchargé."

        if len(downloaded_paths) == 1:
            return True, downloaded_paths[0]
        return True, downloaded_paths

    def _convert_audio(self, in_path: str, fmt: str):
        """
        Convertit in_path -> format cible.
        Retourne (ok, out_path_ou_message).
        """
        base_name, _ext = os.path.splitext(in_path)

        # Paramètres par format
        if fmt == "mp3":
            out_path = base_name + ".mp3"
            codec = "libmp3lame"
            args = ["-q:a", self.mp3_quality_var.get().strip()]

        elif fmt == "m4a":
            out_path = base_name + ".m4a"
            codec = "aac_at" if (sys.platform == "darwin" and self.has_aac_at) else "aac"
            bitrate = self.aac_bitrate_var.get().strip()
            args = ["-b:a", bitrate]

        elif fmt == "opus":
            out_path = base_name + ".opus"
            codec = "libopus"
            bitrate = self.opus_bitrate_var.get().strip()
            args = ["-b:a", bitrate]

        elif fmt == "flac":
            out_path = base_name + ".flac"
            codec = "flac"
            level = self.flac_level_var.get().strip()
            args = ["-compression_level", level]

        elif fmt == "ogg":
            out_path = base_name + ".ogg"
            codec = "libvorbis"
            q = self.vorbis_quality_var.get().strip()
            args = ["-q:a", q]

        elif fmt == "wav":
            out_path = base_name + ".wav"
            codec = "pcm_s16le"
            args = []

        else:
            return False, f"Format inconnu : {fmt}"

        # Si l'extension est déjà la bonne, on peut juste renvoyer le fichier tel quel,
        # MAIS attention : ce n'est pas forcément le même codec. On garde la conversion
        # pour être certain du format final (cohérence).
        cmd_ff = [
            self.ffmpeg_path, "-y",
            "-i", in_path,
            "-map", "0:a:0",
            "-vn",
            "-c:a", codec,
            *args,
            out_path
        ]

        self.log("▶️ ffmpeg : " + " ".join(cmd_ff))
        rc = run_subprocess(
            cmd_ff, self.log, self.stop_flag,
            set_proc=self._set_active_proc,
            clear_proc=self._clear_active_proc
        )

        if rc == 0 and os.path.isfile(out_path):
            return True, out_path
        if rc == 130:
            return False, "⏹️ Arrêté par l’utilisateur."

        return False, f"ffmpeg a échoué (code {rc})."
    
    def _run_subprocess_collect(self, cmd: list[str]) -> tuple[int, str]:
        """Exécute une commande et collecte la sortie (stdout+stderr fusionnés)."""
        popen_kwargs = dict(
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )

        if sys.platform.startswith("win"):
            try:
                popen_kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW  # type: ignore[attr-defined]
            except Exception:
                popen_kwargs["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
            try:
                si = subprocess.STARTUPINFO()
                si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
                si.wShowWindow = 0
                popen_kwargs["startupinfo"] = si
            except Exception:
                pass

        proc = subprocess.Popen(cmd, **popen_kwargs)

        out_lines: list[str] = []
        try:
            assert proc.stdout is not None
            for line in proc.stdout:
                if self.stop_flag.is_set():
                    try:
                        proc.terminate()
                    except Exception:
                        pass
                    return 130, "\n".join(out_lines)
                s = line.rstrip("\n")
                out_lines.append(s)
                self.log(s)
            return proc.wait(), "\n".join(out_lines)
        finally:
            try:
                if proc.stdout:
                    proc.stdout.close()
            except Exception:
                pass

    def _get_convert_params(self, in_path: str, fmt: str) -> tuple[str, str, list[str]]:
        """Retourne (out_path, codec, args) selon le format cible."""
        base_name, _ext = os.path.splitext(in_path)

        if fmt == "mp3":
            out_path = base_name + ".mp3"
            codec = "libmp3lame"
            args = ["-q:a", self.mp3_quality_var.get().strip()]

        elif fmt == "m4a":
            out_path = base_name + ".m4a"
            codec = "aac_at" if (sys.platform == "darwin" and self.has_aac_at) else "aac"
            bitrate = self.aac_bitrate_var.get().strip()
            args = ["-b:a", bitrate]

        elif fmt == "opus":
            out_path = base_name + ".opus"
            codec = "libopus"
            bitrate = self.opus_bitrate_var.get().strip()
            args = ["-b:a", bitrate]

        elif fmt == "flac":
            out_path = base_name + ".flac"
            codec = "flac"
            level = self.flac_level_var.get().strip()
            args = ["-compression_level", level]

        elif fmt == "ogg":
            out_path = base_name + ".ogg"
            codec = "libvorbis"
            q = self.vorbis_quality_var.get().strip()
            args = ["-q:a", q]

        elif fmt == "wav":
            out_path = base_name + ".wav"
            codec = "pcm_s16le"
            args = []

        else:
            raise ValueError(f"Format inconnu : {fmt}")

        return out_path, codec, args

    def normalize_one_pass(
        self,
        in_path: str,
        fmt: str,
        target_i: float = -16.0,
        target_tp: float = -1.5,
        target_lra: float = 11.0,
    ):
        """Normalise et convertit en une passe via loudnorm."""
        try:
            out_path, codec, args = self._get_convert_params(in_path, fmt)
        except ValueError as e:
            return False, str(e)

        af = f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}"

        cmd_ff = [
            self.ffmpeg_path, "-y",
            "-i", in_path,
            "-map", "0:a:0",
            "-vn",
            "-af", af,
            "-c:a", codec,
            *args,
            out_path
        ]

        self.log("🎚️ Normalisation (1 passe) : " + af)
        self.log("▶️ ffmpeg : " + " ".join(cmd_ff))
        rc = run_subprocess(
            cmd_ff, self.log, self.stop_flag,
            set_proc=self._set_active_proc,
            clear_proc=self._clear_active_proc
        )

        if rc == 0 and os.path.isfile(out_path):
            return True, out_path
        if rc == 130:
            return False, "⏹️ Arrêté par l’utilisateur."
        return False, f"ffmpeg a échoué (code {rc})."

    def _parse_loudnorm_json(self, collected_output: str) -> dict | None:
        """Extrait le JSON loudnorm depuis la sortie ffmpeg."""
        m = re.search(r"\{.*\}", collected_output, flags=re.DOTALL)
        if not m:
            return None
        try:
            return json.loads(m.group(0))
        except Exception:
            return None

    def normalize_two_pass(
        self,
        in_path: str,
        fmt: str,
        target_i: float = -16.0,
        target_tp: float = -1.5,
        target_lra: float = 11.0,
    ):
        """Normalise et convertit en deux passes via loudnorm (EBU R128)."""
        try:
            out_path, codec, args = self._get_convert_params(in_path, fmt)
        except ValueError as e:
            return False, str(e)

        af_measure = f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json"
        cmd_measure = [
            self.ffmpeg_path, "-y",
            "-i", in_path,
            "-map", "0:a:0",
            "-vn",
            "-af", af_measure,
            "-f", "null",
            "-"
        ]

        self.log("🎚️ Normalisation (2 passes) — Pass 1/2 (mesure)")
        self.log("▶️ ffmpeg : " + " ".join(cmd_measure))
        rc1, out1 = self._run_subprocess_collect(cmd_measure)

        if rc1 == 130:
            return False, "⏹️ Arrêté par l’utilisateur."
        if rc1 != 0:
            return False, f"ffmpeg (pass 1) a échoué (code {rc1})."

        meas = self._parse_loudnorm_json(out1)
        if not meas:
            return False, "Impossible d’extraire les mesures loudnorm (JSON introuvable)."

        try:
            measured_I = float(meas["input_i"])
            measured_TP = float(meas["input_tp"])
            measured_LRA = float(meas["input_lra"])
            measured_thresh = float(meas["input_thresh"])
            offset = float(meas["target_offset"])
        except Exception:
            return False, "Mesures loudnorm incomplètes ou invalides."

        af_apply = (
            f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}"
            f":measured_I={measured_I}:measured_TP={measured_TP}:measured_LRA={measured_LRA}"
            f":measured_thresh={measured_thresh}:offset={offset}:linear=true:print_format=summary"
        )

        cmd_apply = [
            self.ffmpeg_path, "-y",
            "-i", in_path,
            "-map", "0:a:0",
            "-vn",
            "-af", af_apply,
            "-c:a", codec,
            *args,
            out_path
        ]

        self.log("🎚️ Normalisation (2 passes) — Pass 2/2 (application)")
        self.log("▶️ ffmpeg : " + " ".join(cmd_apply))
        rc2 = run_subprocess(
            cmd_apply, self.log, self.stop_flag,
            set_proc=self._set_active_proc,
            clear_proc=self._clear_active_proc
        )


        if rc2 == 0 and os.path.isfile(out_path):
            return True, out_path
        if rc2 == 130:
            return False, "⏹️ Arrêté par l’utilisateur."
        return False, f"ffmpeg (pass 2) a échoué (code {rc2})."

    def _safe_remove(self, path: str):
        if not path or not os.path.exists(path):
            return
        for attempt in range(1, 6):
            try:
                os.remove(path)
                self.log("🧹 Intermédiaire supprimé.")
                return
            except Exception as e:
                if attempt == 5:
                    self.log(f"⚠️ Intermédiaire NON supprimé : {path} ({e})")
                    return
                time.sleep(0.2)

    def _cleanup_partials_for(self, downloaded_path: str | None, platform: str):
        """Supprime fichiers partiels laissés après une annulation utilisateur."""
        if not downloaded_path:
            return
        try:
            folder = os.path.dirname(downloaded_path)
            base = os.path.basename(downloaded_path)

            self._safe_remove(downloaded_path)

            part_path = os.path.join(folder, base + ".part")
            if os.path.exists(part_path):
                self._safe_remove(part_path)

            prefix_a = base + ".part-Frag"
            prefix_b = base + "-Frag"

            for name in os.listdir(folder):
                if name.startswith(prefix_a) or name.startswith(prefix_b):
                    self._safe_remove(os.path.join(folder, name))
        except Exception:
            pass
    
if __name__ == "__main__":
    app = App()
    app.mainloop()
