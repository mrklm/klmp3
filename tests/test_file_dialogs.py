import os
import unittest
from unittest import mock

import file_dialogs

FILETYPES = [("Audio", "*.mp3 *.flac"), ("Tous les fichiers", "*")]


class FakeTk:
    @staticmethod
    def splitlist(value):
        if isinstance(value, str):
            return tuple(value.split("|"))
        return tuple(value)


class FakeParent:
    tk = FakeTk()


class AskOpenFilesTests(unittest.TestCase):
    def setUp(self):
        file_dialogs._last_dir = ""

    def test_multiple_files_and_last_dir(self):
        with mock.patch.object(file_dialogs.filedialog, "askopenfilenames",
                               return_value=("/a/x.mp3", "/a/y y.flac")) as dialog:
            paths = file_dialogs.ask_open_files(FakeParent(), "Titre", FILETYPES)
        self.assertEqual(paths, ["/a/x.mp3", "/a/y y.flac"])
        self.assertNotIn("initialdir", dialog.call_args.kwargs)
        self.assertEqual(file_dialogs._last_dir, os.path.dirname(os.path.abspath("/a/x.mp3")))

    def test_tcl_string_result_is_split(self):
        with mock.patch.object(file_dialogs.filedialog, "askopenfilenames",
                               return_value="/b/1.mp3|/b/2.mp3"):
            paths = file_dialogs.ask_open_files(FakeParent(), "T", FILETYPES)
        self.assertEqual(paths, ["/b/1.mp3", "/b/2.mp3"])

    def test_cancel_returns_empty_list(self):
        with mock.patch.object(file_dialogs.filedialog, "askopenfilenames", return_value=""):
            self.assertEqual(file_dialogs.ask_open_files(FakeParent(), "T", FILETYPES), [])

    def test_reopens_in_last_directory(self):
        file_dialogs._last_dir = "/"
        with mock.patch.object(file_dialogs.filedialog, "askopenfilenames", return_value=()) as dialog:
            file_dialogs.ask_open_files(FakeParent(), "T", FILETYPES)
        self.assertEqual(dialog.call_args.kwargs["initialdir"], "/")


if __name__ == "__main__":
    unittest.main()
