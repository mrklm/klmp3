"""Métadonnées de l'onglet Métadonnées intégrées aux fichiers téléchargés."""
import os

from tab_tags import _extract_track_and_title_from_filename

# Formats gérés par mutagen en mode « easy » (clés title/artist/album/…)
SUPPORTED_EXTS = (".mp3", ".m4a", ".mp4", ".flac", ".ogg", ".opus")


def tags_for_file(path: str, fields: dict, title_from_filename: bool, track_from_filename: bool) -> dict:
    """Valeurs à écrire pour ce fichier ; les champs vides sont omis."""
    track_fn, title_wo_track, title_full = _extract_track_and_title_from_filename(path)
    if track_from_filename:
        track = track_fn
    else:
        track = fields.get("track", "")
    if title_from_filename:
        title = title_wo_track if (track_from_filename and track_fn) else title_full
    else:
        title = fields.get("title", "")
    values = {
        "tracknumber": track,
        "title": title,
        "artist": fields.get("artist", ""),
        "album": fields.get("album", ""),
        "date": fields.get("year", ""),
        "genre": fields.get("genre", ""),
    }
    return {k: v.strip() for k, v in values.items() if v and v.strip()}


def write_tags(path: str, values: dict) -> tuple[bool, str]:
    """Écrit les valeurs sur place (sans réencodage). Renvoie (ok, message)."""
    ext = os.path.splitext(path)[1].lower()
    if ext not in SUPPORTED_EXTS:
        return False, f"format {ext or '?'} non pris en charge"
    if not values:
        return True, "aucun champ à écrire"
    try:
        if ext == ".mp3":
            from mutagen.easyid3 import EasyID3
            from mutagen.id3 import ID3NoHeaderError
            try:
                audio = EasyID3(path)
            except ID3NoHeaderError:
                audio = EasyID3()
            for key, value in values.items():
                audio[key] = [value]
            audio.save(path, v2_version=3)  # ID3v2.3, comme l'onglet Métadonnées
        else:
            from mutagen import File as AudioFile
            audio = AudioFile(path, easy=True)
            if audio is None:
                return False, "fichier non reconnu"
            if audio.tags is None:
                audio.add_tags()
            for key, value in values.items():
                audio[key] = [value]
            audio.save()
    except Exception as e:
        return False, str(e)
    return True, ", ".join(f"{k} = {v}" for k, v in values.items())
