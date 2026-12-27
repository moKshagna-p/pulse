import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace

from files import burst_frames, color, frames, source_markers, terminal_env


class FilesTest(unittest.TestCase):
    def test_listing_must_finish_before_startup(self):
        _, ready = next(frames(False, 1000, None))
        screen = SimpleNamespace(display=["1/100", "preview-00000", ""])
        self.assertFalse(ready(screen))
        screen.display[0] = "1/1000"
        self.assertTrue(ready(screen))

    def test_image_requires_both_stripes_and_both_pixel_rows(self):
        _, ready = next(frames(True, 41, (8, 19, "▀")))
        rgb = color(0).hex()
        screen = SimpleNamespace(display=["1/41", ""], buffer={
            y: {x: SimpleNamespace(data="▀", fg=rgb, bg=rgb) for x in (82, 112, 116)}
            for y in (8, 19)
        })
        self.assertTrue(ready(screen))
        last = screen.buffer[19][116]
        last.fg = color(1).hex()
        self.assertFalse(ready(screen))
        last.fg = rgb
        last.data = " "
        self.assertFalse(ready(screen))

    def test_burst_requires_position_and_preview_in_right_pane(self):
        events = list(burst_frames(100001, 32, None))
        self.assertEqual([key for key, _ in events],
                         [None] + [b"j" * 32] * 4 + [b"k" * 32] * 4 + [b"G"])
        ready = events[1][1]
        rows = ["33/100001", "preview-000032", " " * 76 + "preview-000000", ""]
        screen = SimpleNamespace(display=rows)
        self.assertFalse(ready(screen))
        rows[2] = " " * 76 + "preview-000032"
        self.assertTrue(ready(screen))
        rows[0] = "133/100001"
        self.assertFalse(ready(screen))
        rows[0] = "100001/100001"
        rows[2] = " " * 76 + "preview-100000"
        self.assertTrue(events[-1][1](screen))

    def test_terminal_is_independent_of_desktop_session(self):
        with patch.dict(os.environ, {"DISPLAY": ":0", "WAYLAND_DISPLAY": "wayland-0",
                                     "XDG_SESSION_TYPE": "wayland", "NO_COLOR": "1"}, clear=True):
            terminal_env()
            self.assertEqual(dict(os.environ), {"COLORTERM": "truecolor"})

    def test_source_fixture_ignores_unrelated_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "example.blood").write_text("namespace example")
            (root / "output").write_bytes(b"\xff")
            (root / "subdir.blood").mkdir()
            (root / ".hidden.blood").write_text("namespace example")
            self.assertEqual(source_markers(root), ["namespace example"])

    def test_source_bursts_match_checkout(self):
        root = Path(__file__).resolve().parents[1] / "viewer"
        markers = source_markers(root)
        burst = (len(markers) - 1) // 4
        self.assertGreater(burst, 1)
        events = list(burst_frames(len(markers), burst, None, markers))
        self.assertEqual(len(events), 9)
        for (_, ready), step in zip(events, [0, 1, 2, 3, 4, 3, 2, 1, 0]):
            i = step * burst
            rows = ["", " " * 75 + markers[i], f"{i + 1}/{len(markers)}"]
            self.assertTrue(ready(SimpleNamespace(display=rows)))
