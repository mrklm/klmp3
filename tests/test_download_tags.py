import os
import shutil
import subprocess
import tempfile
import unittest

from mutagen import File as AudioFile

from download_tags import tags_for_file, write_tags

FIELDS = {"track": "7", "title": "Titre saisi", "artist": "Artiste", "album": "Album",
          "year": "2026", "genre": ""}


class TagsForFileTests(unittest.TestCase):
    def test_from_filename(self):
        values = tags_for_file("/x/03 - Ma chanson.mp3", FIELDS, True, True)
        self.assertEqual(values, {"tracknumber": "3", "title": "Ma chanson", "artist": "Artiste",
                                  "album": "Album", "date": "2026"})

    def test_from_fields_and_empty_omitted(self):
        values = tags_for_file("/x/03 - Ma chanson.mp3", FIELDS, False, False)
        self.assertEqual(values["tracknumber"], "7")
        self.assertEqual(values["title"], "Titre saisi")
        self.assertNotIn("genre", values)

    def test_single_file_without_number(self):
        values = tags_for_file("/x/Ma vidéo.m4a", {}, True, True)
        self.assertEqual(values, {"title": "Ma vidéo"})


FFMPEG = shutil.which("ffmpeg")
CODECS = {".mp3": "libmp3lame", ".m4a": "aac", ".flac": "flac", ".ogg": "libvorbis", ".opus": "libopus"}


@unittest.skipUnless(FFMPEG, "ffmpeg requis")
class WriteTagsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _make(self, ext):
        path = os.path.join(self.tmp, "01 - Essai" + ext)
        res = subprocess.run([FFMPEG, "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono",
                              "-t", "0.2", "-c:a", CODECS[ext], path], capture_output=True)
        if res.returncode != 0:
            self.skipTest(f"encodeur indisponible pour {ext}")
        return path

    def test_all_supported_formats(self):
        values = tags_for_file("01 - Essai", FIELDS, True, True)
        for ext in CODECS:
            with self.subTest(ext=ext):
                path = self._make(ext)
                ok, _ = write_tags(path, values)
                self.assertTrue(ok)
                tags = AudioFile(path, easy=True)
                self.assertEqual(tags["artist"], ["Artiste"])
                self.assertEqual(tags["title"], ["Essai"])
                self.assertEqual(tags["tracknumber"][0].split("/")[0], "1")

    def test_mp3_is_id3v23(self):
        path = self._make(".mp3")
        write_tags(path, {"artist": "A"})
        from mutagen.id3 import ID3
        self.assertEqual(ID3(path).version[:2], (2, 3))

    def test_app_snapshot_then_apply_with_custom_cover(self):
        from types import SimpleNamespace
        from PIL import Image
        import klmp3 as app
        from tab_tags import TagsTab

        var = lambda v: SimpleNamespace(get=lambda: v)
        cover = os.path.join(self.tmp, "cover.png")
        Image.new("RGB", (40, 20), "red").save(cover)
        tab = SimpleNamespace(
            track_var=var(""), title_var=var(""), artist_var=var("Artiste"), album_var=var(""),
            year_var=var(""), genre_var=var("Rock"), enable_cover_var=var(True),
            cover_path_var=var(cover), square_cover_var=var(True))
        tab._prepare_cover_tmp = TagsTab._prepare_cover_tmp.__get__(tab)
        logs = []
        fake = SimpleNamespace(embed_tags_download_var=var(True), tags_tab=tab,
                               title_from_filename_var=var(True), track_from_filename_var=var(True),
                               log=logs.append)
        for name in ("_snapshot_download_meta", "_apply_download_meta", "_embed_cover_into_audio"):
            setattr(fake, name, getattr(app.App, name).__get__(fake))

        fake._run_meta = fake._snapshot_download_meta()
        self.assertTrue(fake._run_meta["cover"])
        path = self._make(".mp3")
        fake._apply_download_meta(path)

        from mutagen.id3 import ID3
        id3 = ID3(path)
        self.assertEqual(str(id3["TPE1"]), "Artiste")
        self.assertEqual(str(id3["TCON"]), "Rock")
        self.assertEqual(str(id3["TIT2"]), "Essai")
        self.assertEqual(str(id3["TRCK"]), "1")
        self.assertEqual(len(id3.getall("APIC")), 1)
        self.assertTrue(any(m.startswith("🏷️ Métadonnées intégrées") for m in logs))


    def test_cover_embedded_then_tags_keep_it(self):
        import io
        from types import SimpleNamespace
        from PIL import Image
        import klmp3 as app

        buf = io.BytesIO()
        Image.new("RGB", (30, 20), "blue").save(buf, "JPEG")
        fake = SimpleNamespace(log=lambda m: None)
        embed = app.App._embed_cover_into_audio.__get__(fake)
        for ext in CODECS:
            with self.subTest(ext=ext):
                path = self._make(ext)
                self.assertTrue(embed(path, buf.getvalue()))
                ok, _ = write_tags(path, {"artist": "A"})
                self.assertTrue(ok)
                audio = AudioFile(path)
                if ext == ".mp3":
                    pics = [f.data for f in audio.tags.getall("APIC")]
                elif ext == ".m4a":
                    pics = [bytes(c) for c in audio.tags["covr"]]
                elif ext == ".flac":
                    pics = [p.data for p in audio.pictures]
                else:
                    import base64
                    from mutagen.flac import Picture
                    pics = [Picture(base64.b64decode(v)).data for v in audio["metadata_block_picture"]]
                self.assertEqual(pics, [buf.getvalue()])
                self.assertEqual(AudioFile(path, easy=True)["artist"], ["A"])


    def test_tags_tab_cover_all_formats(self):
        import threading
        from types import SimpleNamespace
        from PIL import Image
        from tab_tags import TagsTab, _TagPlan

        cover = os.path.join(self.tmp, "img.png")
        Image.new("RGB", (40, 20), "red").save(cover)
        files = [self._make(ext) for ext in CODECS]
        outdir = os.path.join(self.tmp, "out")
        os.makedirs(outdir)
        logs = []
        tab = SimpleNamespace(files=files, stop_flag=threading.Event(),
                              app=SimpleNamespace(log=logs.append),
                              parent=SimpleNamespace(after=lambda *a: None))
        tab._prepare_cover_tmp = TagsTab._prepare_cover_tmp.__get__(tab)
        TagsTab._worker_apply(tab, FFMPEG, outdir, _TagPlan("", "", "Artiste", "", "", ""),
                              True, True, cover, True, True, True)
        for path in files:
            out = os.path.join(outdir, os.path.basename(path))
            with self.subTest(ext=os.path.splitext(out)[1]):
                audio = AudioFile(out)
                has_pic = bool(getattr(audio, "pictures", None)) \
                    or "metadata_block_picture" in (audio.tags or {}) \
                    or "covr" in (audio.tags or {}) \
                    or bool(audio.tags and audio.tags.getall("APIC") if hasattr(audio.tags, "getall") else False)
                self.assertTrue(has_pic, logs)
                self.assertEqual(AudioFile(out, easy=True)["artist"], ["Artiste"])


class NoFfmpegTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_disabled_option_gives_no_snapshot(self):
        from types import SimpleNamespace
        import klmp3 as app
        fake = SimpleNamespace(embed_tags_download_var=SimpleNamespace(get=lambda: False))
        self.assertIsNone(app.App._snapshot_download_meta(fake))

    def test_wav_is_skipped(self):
        ok, msg = write_tags(os.path.join(self.tmp, "a.wav"), {"artist": "A"})
        self.assertFalse(ok)
        self.assertIn("non pris en charge", msg)


if __name__ == "__main__":
    unittest.main()
