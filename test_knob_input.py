import argparse
import unittest
import tempfile
from pathlib import Path
from knob_input import EVENT, acts_on_knob, decode, knob_paths, SERIAL

import panel_app


def app_args():
    return argparse.Namespace(range=60.0, probe_input=False, fps=20.0, style="dark",
                              refresh_location=False, preview=None, icon="information",
                              lat=None, lon=None, offline=True, view="path",
                              select=None, monitor=None)


class KnobTests(unittest.TestCase):
    def event(self,code,value,kind=1):return EVENT.pack(0,0,kind,code,value)
    def test_both_directions(self):
        self.assertEqual(decode(self.event(115,1)+self.event(114,1)),['zoom_in','zoom_out'])
    def test_release_repeat_and_other_keys_ignored(self):
        self.assertEqual(decode(self.event(115,0)+self.event(115,2)+self.event(116,1)+self.event(115,1,2)),[])
    def test_knob_press_reserved_for_pomodoro(self):
        self.assertEqual(decode(self.event(113,1)+self.event(113,2)+self.event(113,0)),[])
    def test_fast_detents_preserved(self):
        self.assertEqual(decode((self.event(115,1)+self.event(115,0))*12),['zoom_in']*12)
    def test_specific_device_only(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);dev=root/'event9/device';(dev/'id').mkdir(parents=True)
            for name,value in [('id/vendor','514c'),('id/product','8850'),('uniq',SERIAL),('name','USB Composite Device Keyboard')]:
                (dev/name).write_text(value)
            self.assertEqual(knob_paths(root),[Path('/dev/input/event9')])
            (dev/'uniq').write_text('another-keyboard')
            self.assertEqual(knob_paths(root),[])


class KnobGateTests(unittest.TestCase):
    """The knob is shared with Pomodoro, so only the app on screen may use it.

    Reported from use: with Flight Radar closed, turning the knob in Pomodoro
    opened Flight Radar and zoomed it — and it did the same on an idle device.
    """

    class Stand:
        def __init__(self, visible, enabled):
            self.visible = visible
            self.window_enabled = enabled

    def test_the_visible_app_acts(self):
        self.assertTrue(acts_on_knob(self.Stand(True, True)))

    def test_a_hidden_app_does_not_act(self):
        self.assertFalse(acts_on_knob(self.Stand(False, False)))

    def test_an_app_obscured_by_another_window_does_not_act(self):
        self.assertFalse(acts_on_knob(self.Stand(False, True)))

    def test_missing_flags_do_not_act(self):
        self.assertFalse(acts_on_knob(object()))

    # -- the actual loop rule, applied to a real App -----------------------

    def _turn(self, app, code=115):
        """Exactly what knob_loop does with one detent."""
        for action in decode(EVENT.pack(0, 0, 1, code, 1)):
            if acts_on_knob(app):
                app.input._emit(action, 0.0)
        app.pump()

    def test_turning_while_hidden_does_not_reopen_the_app(self):
        app = panel_app.App(app_args())
        app.window_enabled = False
        app.visible = False
        self._turn(app)
        self.assertFalse(app.window_enabled, "the knob reopened Flight Radar")

    def test_turning_while_visible_still_zooms(self):
        app = panel_app.App(app_args())
        app.visible = True
        app.window_enabled = True
        before = app.zoom_nm
        self._turn(app)
        self.assertNotEqual(app.zoom_nm, before)

    def test_the_buttons_remain_the_launcher(self):
        # Only the knob is restricted; Up/Down still reopen the app, which is the
        # documented way back to a hidden Flight Radar.
        app = panel_app.App(app_args())
        app.window_enabled = False
        app.visible = False
        app.apply("zoom_out")
        self.assertTrue(app.window_enabled)


if __name__ == "__main__":
    unittest.main()
