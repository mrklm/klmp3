import unittest
from types import SimpleNamespace

from yt_dlp import YoutubeDL
from yt_dlp.utils import PlaylistEntries

import klmp3 as app
from playlist_ignore import build_playlist_items, entries_from_info

URL = "https://www.youtube.com/playlist?list=PL123"


def requested(items: str, size: int) -> list[int]:
    """Positions que yt-dlp téléchargera réellement pour cette chaîne."""
    ydl = YoutubeDL({"playlist_items": items, "quiet": True})
    entries = PlaylistEntries(ydl, {"entries": [{"id": i} for i in range(1, size + 1)]})
    return [i for i, _ in entries.get_requested_items()]


class BuildPlaylistItemsTests(unittest.TestCase):
    def test_exclude_third_of_twenty(self):
        items = build_playlist_items({3}, 20, open_end=False)
        self.assertEqual(items, "1:2,4:20")
        self.assertEqual(requested(items, 20), [i for i in range(1, 21) if i != 3])

    def test_first_last_and_isolated(self):
        items = build_playlist_items({1, 3, 5}, 5, open_end=False)
        self.assertEqual(items, "2,4")
        self.assertEqual(requested(items, 5), [2, 4])

    def test_open_end_keeps_rest_of_playlist(self):
        items = build_playlist_items({2}, 3, open_end=True)
        self.assertEqual(items, "1,3,4:")
        self.assertEqual(requested(items, 6), [1, 3, 4, 5, 6])


class EntriesFromInfoTests(unittest.TestCase):
    def test_titles_and_fallback(self):
        info = {"entries": [{"id": "a", "title": "Un"}, {"id": "b", "title": ""}, None]}
        self.assertEqual(entries_from_info(info), [(1, "Un"), (2, "Vidéo b"), (3, "Vidéo 3")])


class ItemsForRunTests(unittest.TestCase):
    def _app(self, excluded, count=20):
        return SimpleNamespace(_yt_ignore={"url": URL, "excluded": set(excluded), "count": count})

    def run_for(self, fake, url=URL, mode=app.DL_MODE_PLAYLIST, limit_on=False, limit_n=0):
        return app.App._playlist_items_for_run(fake, url, mode, limit_on, limit_n)

    def test_without_limit_includes_rest(self):
        self.assertEqual(self.run_for(self._app({3})), "1:2,4:20,21:")

    def test_limit_applies_before_exclusion(self):
        items = self.run_for(self._app({3}, count=10), limit_on=True, limit_n=10)
        self.assertEqual(requested(items, 20), [1, 2, 4, 5, 6, 7, 8, 9, 10])

    def test_inactive_cases(self):
        self.assertIsNone(self.run_for(self._app({3}), mode=app.DL_MODE_SINGLE))
        self.assertIsNone(self.run_for(self._app({3}), url=URL + "x"))
        self.assertIsNone(self.run_for(SimpleNamespace(_yt_ignore=None)))


if __name__ == "__main__":
    unittest.main()
