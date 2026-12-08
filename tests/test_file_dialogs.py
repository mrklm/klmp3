import subprocess
import unittest
from unittest import mock

import file_dialogs

FILETYPES = [("Audio", "*.mp3 *.flac"), ("Tous les fichiers", "*")]


class FakeTk:
    @staticmethod
    def splitlist(value):
        return tuple(value)


class FakeParent:
    tk = FakeTk()


def _done(code, out=""):
    return subprocess.CompletedProcess([], code, stdout=out, stderr="")


class AskOpenFilesTests(unittest.TestCase):
    def setUp(self):
        file_dialogs._last_dir = ""

    def _which(self, available):
        return lambda name: f"/usr/bin/{name}" if name in available else None

    def test_zenity_multiple_selection(self):
        with mock.patch.object(file_dialogs.sys, "platform", "linux"), \
             mock.patch.object(file_dialogs.shutil, "which", self._which({"zenity"})), \
             mock.patch.object(file_dialogs.subprocess, "run",
                               return_value=_done(0, "/a/x.mp3\n/a/y y.flac\n")) as run:
            paths = file_dialogs.ask_open_files(FakeParent(), "Titre", FILETYPES)
        self.assertEqual(paths, ["/a/x.mp3", "/a/y y.flac"])
        cmd = run.call_args.args[0]
        self.assertIn("--multiple", cmd)
        self.assertIn("--file-filter=Audio | *.mp3 *.flac", cmd)
        self.assertEqual(file_dialogs._last_dir, "/a")

    def test_zenity_cancel_does_not_fall_back(self):
        with mock.patch.object(file_dialogs.sys, "platform", "linux"), \
             mock.patch.object(file_dialogs.shutil, "which", self._which({"zenity"})), \
             mock.patch.object(file_dialogs.subprocess, "run", return_value=_done(1)), \
             mock.patch.object(file_dialogs.filedialog, "askopenfilenames") as tk_dialog:
            self.assertEqual(file_dialogs.ask_open_files(FakeParent(), "T", FILETYPES), [])
        tk_dialog.assert_not_called()

    def test_kdialog_when_no_zenity(self):
        with mock.patch.object(file_dialogs.sys, "platform", "linux"), \
             mock.patch.object(file_dialogs.shutil, "which", self._which({"kdialog"})), \
             mock.patch.object(file_dialogs.subprocess, "run",
                               return_value=_done(0, "/b/1.mp3\n/b/2.mp3\n")) as run:
            paths = file_dialogs.ask_open_files(FakeParent(), "T", FILETYPES)
        self.assertEqual(paths, ["/b/1.mp3", "/b/2.mp3"])
        cmd = run.call_args.args[0]
        self.assertIn("--separate-output", cmd)
        self.assertIn("*.mp3 *.flac|Audio\n*|Tous les fichiers", cmd)

    def test_native_failure_falls_back_to_tk(self):
        with mock.patch.object(file_dialogs.sys, "platform", "linux"), \
             mock.patch.object(file_dialogs.shutil, "which", self._which({"zenity"})), \
             mock.patch.object(file_dialogs.subprocess, "run", return_value=_done(255)), \
             mock.patch.object(file_dialogs.filedialog, "askopenfilenames",
                               return_value=("/c/a.mp3", "/c/b.mp3")):
            paths = file_dialogs.ask_open_files(FakeParent(), "T", FILETYPES)
        self.assertEqual(paths, ["/c/a.mp3", "/c/b.mp3"])

    def test_other_platforms_use_tk(self):
        with mock.patch.object(file_dialogs.sys, "platform", "win32"), \
             mock.patch.object(file_dialogs.subprocess, "run") as run, \
             mock.patch.object(file_dialogs.filedialog, "askopenfilenames", return_value=""):
            self.assertEqual(file_dialogs.ask_open_files(FakeParent(), "T", FILETYPES), [])
        run.assert_not_called()

    def test_clean_env_restores_original_library_path(self):
        with mock.patch.dict(file_dialogs.os.environ,
                             {"LD_LIBRARY_PATH": "/bundle", "LD_LIBRARY_PATH_ORIG": "/usr/lib"}):
            env = file_dialogs._clean_env()
        self.assertEqual(env["LD_LIBRARY_PATH"], "/usr/lib")
        self.assertNotIn("LD_LIBRARY_PATH_ORIG", env)


if __name__ == "__main__":
    unittest.main()
