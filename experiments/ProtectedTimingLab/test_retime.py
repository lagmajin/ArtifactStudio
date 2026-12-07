import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from retime import allocate_durations, retime_fixture
from preflight import demo_preflight, overlap_intervals


class ProtectedTimingTest(unittest.TestCase):
    def setUp(self):
        lab = Path(__file__).resolve().parent
        self.project = json.loads((lab / "spot-15s.json").read_text(encoding="utf-8"))
        self.timing = json.loads((lab / "timing.json").read_text(encoding="utf-8"))

    def test_six_second_variant_keeps_landing_and_cta(self):
        report = retime_fixture(self.project, self.timing, 180)
        self.assertEqual(
            [entry["output"] for entry in report],
            [[0, 12], [12, 24], [24, 114], [114, 120], [120, 180]],
        )
        composition = self.project["compositions"][0]
        self.assertEqual(composition["frameRange"], {"start": 0, "end": 179})
        logo, title, cta = composition["layers"]
        self.assertEqual(
            [(layer["inPoint"], layer["outPoint"]) for layer in (logo, title, cta)],
            [(12, 24), (24, 114), (120, 180)],
        )
        keys = logo["transform"]["channels"]["transform.position.y"]["keyframes"]
        self.assertEqual(
            [(key["timeValue"], key["timeScale"], key["value"]) for key in keys],
            [(12, 30, 175), (20, 30, 378), (23, 30, 360)],
        )

    def test_shortfall_leaves_source_intact(self):
        before = json.dumps(self.project)
        with self.assertRaisesRegex(ValueError, "15f"):
            retime_fixture(self.project, self.timing, 120)
        self.assertEqual(json.dumps(self.project), before)

    def test_same_frame_collision_leaves_source_intact(self):
        logo = self.project["compositions"][0]["layers"][0]
        logo["transform"]["channels"]["transform.position.y"]["keyframes"] = [
            {"timeValue": frame, "timeScale": 30, "value": frame}
            for frame in (0, 1)
        ]
        before = json.dumps(self.project)
        with self.assertRaisesRegex(ValueError, "transform.position.y.*0f"):
            retime_fixture(self.project, self.timing, 180)
        self.assertEqual(json.dumps(self.project), before)

    def test_equal_priority_rounding_is_deterministic(self):
        segments = [
            {"label": label, "frames": 3, "minimum": 1, "priority": 0}
            for label in ("A", "B")
        ]
        self.assertEqual(allocate_durations(segments, 5), [2, 3])

    def test_retimed_preflight_finds_single_frame_in_portrait(self):
        retime_fixture(self.project, self.timing, 180)
        landscape, portrait = demo_preflight(self.project, self.timing)
        self.assertEqual(landscape["overlaps"], [])
        self.assertEqual(portrait["overlaps"], [[31, 32]])
        self.assertEqual(demo_preflight(self.project, self.timing, portrait_title_x=150)[1]["overlaps"], [])

    def test_preflight_follows_title_at_another_duration(self):
        retime_fixture(self.project, self.timing, 300)
        layers = self.project["compositions"][0]["layers"]
        layers.reverse()
        title = next(layer for layer in layers if layer["id"] == self.timing["preflightTitleLayerId"])
        start = title["inPoint"]
        self.assertNotEqual(start, 24)
        self.assertEqual(demo_preflight(self.project, self.timing)[1]["overlaps"], [[start + 7, start + 8]])

    def test_detector_keeps_disjoint_runs_and_excludes_edge_contact(self):
        def bounds_at(frame):
            second = (0, 0, 2, 2) if frame in (5, 6, 9) else (2, 0, 4, 2)
            return (0, 0, 2, 2), second

        self.assertEqual(overlap_intervals(5, 10, bounds_at), [[5, 7], [9, 10]])

    def test_cli_combines_preflight_and_export(self):
        script = Path(__file__).with_name("retime.py").resolve()
        command = [sys.executable, "-B", "-X", "utf8", str(script), "180", "--preflight-demo"]
        with TemporaryDirectory() as directory:
            output = Path(directory) / "spot-6s.json"
            export_command = [*command, "--output", str(output)]
            run = subprocess.run(export_command, capture_output=True, check=True)
            report = json.loads(run.stdout)
            exported = output.read_bytes()
            composition = json.loads(exported)["compositions"][0]
            self.assertEqual(composition["frameRange"], {"start": 0, "end": 179})
            title = composition["layers"][1]
            start, end = report["layouts"][1]["overlaps"][0]
            self.assertEqual((start, end), (title["inPoint"] + 7, title["inPoint"] + 8))
            self.assertLessEqual(end, title["outPoint"])
            self.assertNotEqual(subprocess.run(export_command, capture_output=True).returncode, 0)
            self.assertEqual(output.read_bytes(), exported)


if __name__ == "__main__":
    unittest.main()
