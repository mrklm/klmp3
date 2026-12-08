import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import klmp3 as app
import web_podcast as web
from klmp3 import DL_MODE_PLAYLIST, DL_MODE_SINGLE
from test_audiomeans import harness
from test_web_podcast import BASE, record

COVER = b"\xff\xd8custom-cover"


class WriteFolderCoverTests(unittest.TestCase):
    def test_written_once_per_run_and_replaces_existing(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "cover.jpg").write_bytes(b"old")
            fake = SimpleNamespace(log=lambda m: None)
            write = app.App._write_folder_cover.__get__(fake)
            write(folder, b"first")
            write(folder, b"second")
            self.assertEqual((Path(folder) / "cover.jpg").read_bytes(), b"first")


class SeriesCoverTests(unittest.TestCase):
    def run_series(self, mode):
        directory = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, directory, True)
        obj = harness()
        obj._run_meta = {"cover": COVER, "fields": {}, "title_from_filename": False,
                         "track_from_filename": False}
        for name in ("_write_folder_cover", "_apply_download_meta"):
            setattr(obj, name, getattr(app.App, name).__get__(obj))
        obj._embed_cover_into_audio = lambda path, data: True
        entries = [web.audio_info(record(str(n)), BASE) for n in range(3)]

        def download(url, template, *args, **kwargs):
            target = Path(template).parent / (kwargs["audio_info"]["title"] + ".mp3")
            target.write_bytes(b"fixture")
            return True, str(target)

        def convert(source, fmt):
            target = Path(source).with_suffix(".mp3")
            target.write_bytes(b"converted")
            return True, str(target)

        with patch("klmp3.resolve_audiomeans", return_value=None), \
             patch("klmp3.resolve_web_podcast", return_value={"title": "Série", "entries": entries}), \
             patch.object(obj, "_download_audio", side_effect=download), \
             patch.object(obj, "_convert_audio", side_effect=convert):
            ok, msg = obj._pipeline_download_and_convert(BASE, directory, "mp3", "generic", mode, False, 0)
        self.assertTrue(ok, msg)
        return Path(directory)

    def test_series_folder_gets_custom_cover(self):
        directory = self.run_series(DL_MODE_PLAYLIST)
        self.assertEqual((directory / "Série" / "cover.jpg").read_bytes(), COVER)

    def test_single_file_gets_no_cover_file(self):
        directory = self.run_series(DL_MODE_SINGLE)
        self.assertEqual(list(directory.rglob("cover.jpg")), [])


if __name__ == "__main__":
    unittest.main()
