import tkinter as tk
import unittest
from tkinter import ttk

from scroll_tab import ScrollableTab, install_wheel, setup_thin_scrollbar_style


class ScrollableTabTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("affichage indisponible")
        self.root.geometry("300x200")
        setup_thin_scrollbar_style(ttk.Style(self.root))
        self.tab = ScrollableTab(self.root)
        self.tab.outer.pack(fill="both", expand=True)
        install_wheel(self.root, [self.tab])

    def tearDown(self):
        self.root.destroy()

    def settle(self):
        for _ in range(5):
            self.root.update()
        self.tab._update()
        self.root.update()

    def test_bar_hidden_when_content_fits(self):
        ttk.Label(self.tab.inner, text="court").pack()
        self.settle()
        self.assertFalse(self.tab._visible)
        self.assertFalse(self.tab.scrollbar.winfo_ismapped())

    def test_bar_shown_and_wheel_scrolls_when_content_overflows(self):
        labels = [ttk.Label(self.tab.inner, text=f"ligne {i}") for i in range(40)]
        for label in labels:
            label.pack()
        self.settle()
        self.assertTrue(self.tab._visible)
        labels[0].event_generate("<Button-5>", when="now")
        self.root.update()
        self.assertGreater(self.tab.canvas.yview()[0], 0)

    def test_text_widget_keeps_its_own_wheel(self):
        for i in range(40):
            ttk.Label(self.tab.inner, text=f"ligne {i}").pack()
        text = tk.Text(self.tab.inner, height=3)
        text.pack()
        self.settle()
        text.event_generate("<Button-5>", when="now")
        self.root.update()
        self.assertEqual(self.tab.canvas.yview()[0], 0)


if __name__ == "__main__":
    unittest.main()
