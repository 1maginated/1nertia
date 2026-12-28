"""Apply on splines with three or more keyframes, and what a preset file survives."""
import json
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from core import preset_manager as pm                                 # noqa: E402

try:
    from ui import backend as ub
except ImportError:                                                   # no PySide6
    ub = None


class Spline:
    Name = "Spline1"

    def __init__(self, keys): self.kf = {t: {1: v} for t, v in keys.items()}
    def GetAttrs(self): return {"TOOLS_RegID": "BezierSpline"}
    def GetKeyFrames(self): return {t: dict(v) for t, v in self.kf.items()}
    def SetKeyFrames(self, table, replace=False):
        table = {t: dict(v) if isinstance(v, dict) else {1: v} for t, v in table.items()}
        self.kf = table if replace else {**self.kf, **table}
    def DeleteKeyFrames(self, t): self.kf.pop(t, None)
    def GetInput(self, t): return self.kf[t][1]


class Input:
    def __init__(self, spline): self.spline = spline
    def GetConnectedOutput(self): return self
    def GetTool(self): return self.spline


class Comp:
    def __init__(self): self.now = 10.0; self.ActiveTool = types.SimpleNamespace(Name="Transform1")
    def GetAttrs(self): return {"COMPN_CurrentTime": self.now, "COMPN_FPS": 24}
    def __getattr__(self, name): return lambda *a: None


@unittest.skipUnless(ub, "PySide6 is not installed")
class ApplyOnThreeKeyframes(unittest.TestCase):
    def setUp(self):
        self.spline, self.comp, self.done = Spline({0: 0.0, 30: 1.0, 60: 0.0}), Comp(), []
        self.state = types.SimpleNamespace(
            _comp=self.comp, _fps=24.0, _resolve=None, _fu=None, _watcher=object(), _sel_inp=None,
            _sel_tools={}, _squash_stretch_enabled=False, _stagger_enabled=False, _stagger_amount=0,
            _use_playhead=True, _precise_playhead=False, _kf_from=1, _kf_to=0, _h1=[.42, 0], _h2=[.58, 1],
            _okf_registry={}, _baked={}, _span=None, _bake_density=1, _phys_zeta=.3, _phys_omega_n=8.0,
            _of_points=[], _mode="spring",
            apply_done=types.SimpleNamespace(emit=lambda ok, msg: self.done.append((ok, msg))))
        patch = mock.patch.object(ub, "run_op", lambda *a: {"Size": {"input_obj": Input(self.spline)}})
        patch.start(); self.addCleanup(patch.stop)

    def apply(self, mode, playhead, scope="single"):
        self.state._mode, self.comp.now = mode, float(playhead)
        ub._ApplySnapshot(self.state)._do_apply(scope)
        self.assertTrue(self.done[-1][0], self.done[-1][1])

    def between(self, a, b): return {t: v[1] for t, v in self.spline.kf.items() if a < t < b}

    def test_second_apply_stays_in_the_same_segment(self):
        self.apply("spring", 10)
        first = self.between(0, 30)
        self.assertEqual(len(first), 29)
        self.state._phys_zeta = .7
        self.apply("spring", 10)
        self.assertNotEqual(self.between(0, 30), first)
        self.assertEqual(self.between(30, 60), {}, "the next segment was written instead")

    def test_neighbouring_filled_segments_stay_apart(self):
        self.apply("spring", 10); self.apply("spring", 45)
        first = self.between(0, 30)
        self.state._phys_zeta = .7
        self.apply("spring", 45)
        self.assertEqual(self.between(0, 30), first)
        self.assertEqual(self.spline.kf[30][1], 1.0)

    def test_easing_after_spring_takes_the_filled_frames_out(self):
        self.apply("spring", 10); self.apply("easing", 10)
        self.assertEqual(sorted(self.spline.kf), [0, 30, 60])
        self.assertAlmostEqual(self.spline.kf[0]["RH"][1], .42 * 30)

    def test_own_keyframes_survive_after_an_undo(self):
        self.apply("spring", 10)
        self.spline.kf = {t: {1: 0.5} for t in (0, 5, 10, 15, 30, 60)}      # undone, then keyed by hand
        self.apply("easing", 7)
        self.assertEqual(sorted(self.spline.kf), [0, 5, 10, 15, 30, 60])

    def test_filled_before_this_session(self):
        self.apply("spring", 10)
        self.state._baked = {}
        self.apply("bounce", 10) if hasattr(self.state, "_bounce_gamma") else self.apply("spring", 10)
        self.assertEqual(self.between(30, 60), {})

    def test_squash_and_stretch_uses_the_segment_that_was_applied(self):
        snap = ub._ApplySnapshot(self.state)
        snap._mode, snap._span = "easing", (30.0, 60.0)
        frames = snap._bake_current_mode_frames(self.spline, 24)
        self.assertEqual((frames[0][0], frames[-1][0]), (30.0, 60.0))


class PresetFiles(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        for name in ("profiles_dir", "profiles_index_file"):
            path = self.dir if name == "profiles_dir" else os.path.join(self.dir, "profiles.json")
            patch = mock.patch.object(pm, name, lambda path=path: path)
            patch.start(); self.addCleanup(patch.stop)
        self.state = {"active": "Default", "profiles": ["Default"]}
        for n in "abc": pm.add_preset(self.state, {"name": n, "library": "easing", "h1": [0, 0], "h2": [1, 1]})

    def names(self): return [p["name"] for p in pm.active_presets(self.state, "easing")]

    def test_rename_never_loses_a_preset(self):
        self.assertEqual(pm.rename_preset(self.state, 1, "easing", "b"), "ok")
        self.assertEqual(pm.rename_preset(self.state, 1, "easing", "c"), "taken")
        self.assertEqual(pm.rename_preset(self.state, 1, "easing", "new"), "ok")
        self.assertEqual(self.names(), ["a", "new", "c"])

    def test_a_deleted_preset_goes_back_where_it_was(self):
        preset = pm.active_presets(self.state, "easing")[1]
        pm.delete_preset(self.state, 1, "easing")
        self.assertTrue(pm.insert_preset(self.state, preset, 1))
        self.assertEqual(self.names(), ["a", "b", "c"])

    def test_a_damaged_file_is_kept_before_it_is_replaced(self):
        path = pm._mode_file("Default", "easing")
        with open(path, "w") as f: f.write('[{"name": "a", "h1"')
        pm.add_preset(self.state, {"name": "z", "library": "easing"})
        with open(path + ".damaged") as f: self.assertIn('"a"', f.read())
        self.assertEqual(self.names(), ["z"])


if __name__ == "__main__":
    unittest.main()
