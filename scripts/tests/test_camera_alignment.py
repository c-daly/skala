"""Exercise the alignment panel without opening I2C or using actual video."""
import os
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "software/talos"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
try:
    import camera_alignment as ui
except ModuleNotFoundError as exc:
    if exc.name != "PyQt5":
        raise
    ui = None


@unittest.skipIf(ui is None, "requires PyQt5")
class TestPanel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = ui.W.QApplication.instance() or ui.W.QApplication([])

    def setUp(self):
        self.enterContext(patch.object(ui.head, "load_trims", return_value={"pan": -4, "tilt": 0}))
        self.send = self.enterContext(patch.object(ui.C.QProcess, "start"))
        self.save = self.enterContext(patch.object(ui.head, "save_trims"))
        self.panel = ui.Alignment()
        self.addCleanup(self.panel.close)
        self.panel.frames = 10
        self.panel.received = time.monotonic()
        self.panel.stamp = time.time()
        self.panel.refresh()

    def test_no_automatic_motion_and_locked_without_feed(self):
        p = self.panel
        p.command("pan", 0)
        p.received = 0
        p.enable()
        p.command("pan", 0)
        self.assertFalse(p.armed)
        self.send.assert_not_called()

    def test_resume_shows_draft_without_enabling_saving_or_moving(self):
        draft = dict(pan=28, tilt=-30)
        p = ui.Alignment(resume=draft)
        self.addCleanup(p.close)
        self.assertEqual(p.offset, draft)
        self.assertFalse(p.armed)
        self.assertFalse(p.applied)
        self.assertFalse(p.save.isEnabled())
        self.assertIn("Unsaved", p.state.text())
        self.save.assert_not_called()
        self.send.assert_not_called()

    def test_saved_zero_shifts_only_display_and_keeps_absolute_limit(self):
        with patch.object(ui.head, "load_trims", return_value={"pan": 28, "tilt": -96}):
            p = ui.Alignment()
        self.addCleanup(p.close)
        p.frames, p.received, p.stamp = 5, time.monotonic(), time.time()
        p.refresh()
        self.assertIn(" 0 ticks", p.labels["tilt"].text())
        self.assertIn(" 0 ticks", p.labels["pan"].text())
        self.assertFalse(p.armed)
        self.send.assert_not_called()
        p.enable()
        buttons = dict(p.buttons["tilt"])
        buttons[0].click()
        self.assertEqual(self.send.call_args.args[1][-3:], ["tilt", "-96", "-96"])
        p.finished(0, ui.C.QProcess.NormalExit)
        self.assertFalse(buttons[-1].isEnabled())
        buttons[1].click()
        self.assertEqual(self.send.call_args.args[1][-3:], ["tilt", "-96", "-95"])
        p.finished(0, ui.C.QProcess.NormalExit)
        self.assertIn("+1 tick", p.labels["tilt"].text())
        self.assertEqual(p.zero["tilt"], -96)

    def test_click_measures_pixels_with_letterboxing_and_never_moves(self):
        from PyQt5.QtTest import QTest
        p = self.panel
        p.view.resize(1000, 450)
        p.view.image = ui.G.QImage(800, 600, ui.G.QImage.Format_RGB32)
        p.view.image.fill(0)
        center = p.view.frame_rect().center()
        QTest.mouseClick(p.view, ui.C.Qt.LeftButton, pos=center + ui.C.QPoint(30, 90))
        self.assertIn("40 px right, 120 px below", p.ruler.text())
        p.enable()
        QTest.mouseClick(p.view, ui.C.Qt.LeftButton, pos=ui.C.QPoint(5, 200))
        self.assertIn("40 px right, 120 px below", p.ruler.text())
        QTest.mouseClick(p.view, ui.C.Qt.LeftButton, pos=center - ui.C.QPoint(15, 30))
        self.assertIn("20 px left, 40 px above", p.ruler.text())
        self.send.assert_not_called()

    def test_only_one_at_once_and_two_successes_before_save(self):
        p = self.panel
        p.unlock.click()
        p.command("pan", 4)
        self.send.assert_not_called()
        p.buttons["pan"][2][1].click()
        self.assertEqual(self.send.call_args.args[1][-3:], ["pan", "-4", "-4"])
        p.command("tilt", 0)
        self.assertEqual(self.send.call_count, 1)
        p.finished(0, ui.C.QProcess.NormalExit)
        p.save_trims()
        self.save.assert_not_called()
        p.command("pan", 4)
        p.finished(0, ui.C.QProcess.NormalExit)
        p.command("tilt", 0)
        p.finished(0, ui.C.QProcess.NormalExit)
        p.save.click()
        self.save.assert_called_once_with({"pan": 0, "tilt": 0})
        self.assertFalse(p.armed)

    def test_tilt_at_minus_thirty_only_allows_small_downward_adjustment(self):
        p = self.panel
        p.offset = dict(pan=28, tilt=-30)
        p.enable()
        buttons = dict(p.buttons["tilt"])
        buttons[0].click()
        p.finished(0, ui.C.QProcess.NormalExit)
        self.assertFalse(buttons[-4].isEnabled())
        self.assertTrue(buttons[-1].isEnabled())
        p.command("tilt", -4)
        self.assertEqual(self.send.call_count, 1)
        buttons[-1].click()
        self.assertEqual(self.send.call_args.args[1][-3:], ["tilt", "-30", "-31"])
        p.finished(0, ui.C.QProcess.NormalExit)
        p.offset["tilt"] = ui.head.TRIM_MIN["tilt"]
        p.refresh()
        self.assertFalse(buttons[-1].isEnabled())
        self.assertTrue(buttons[1].isEnabled())
        self.assertFalse(buttons[4].isEnabled())

    def test_frame_loss_during_motion_stops_and_locks(self):
        p = self.panel
        p.enable()
        p.command("pan", 0)
        with patch.object(p.proc, "terminate") as stop:
            p.received = 0
            p.refresh()
            stop.assert_called_once_with()
        p.finished(130, ui.C.QProcess.NormalExit)
        self.assertFalse(p.armed)
        self.assertTrue(p.fault)
        self.assertFalse(p.save.isEnabled())

    def test_reenable_preserves_offsets_and_apply_unlocks_only_one_row(self):
        p = self.panel
        p.offset = {"pan": 27, "tilt": -30}
        p.enable()
        p.applied.update(p.offset)
        p.lock()
        p.enable()
        self.send.assert_not_called()
        self.assertIn("Apply first", p.labels["pan"].text())
        minus_one = dict(p.buttons["pan"])[-1]
        self.assertFalse(minus_one.isEnabled())
        dict(p.buttons["pan"])[0].click()
        self.assertEqual(self.send.call_args.args[1][-3:], ["pan", "27", "27"])
        p.finished(0, ui.C.QProcess.NormalExit)
        self.assertTrue(minus_one.isEnabled())
        self.assertNotIn("Apply first", p.labels["pan"].text())
        self.assertFalse(dict(p.buttons["tilt"])[1].isEnabled())
        self.assertFalse(p.save.isEnabled())
        minus_one.click()
        self.assertEqual(self.send.call_args.args[1][-3:], ["pan", "27", "26"])
