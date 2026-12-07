#!/usr/bin/env python3
"""test_viewport_channel_display の期待値判定ロジックの単体テスト。

GUI / exe を起動せず、合成 inspectPixels ペイロードで evaluate_mode /
compare_baseline とモード表（31件）の整合を検証する。

    python -m unittest tools.test_viewport_channel_display_expectations
    # または
    python tools/test_viewport_channel_display_expectations.py
"""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "test_viewport_channel_display",
    Path(__file__).resolve().with_name("test_viewport_channel_display.py"),
)
assert _spec is not None and _spec.loader is not None
driver = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = driver  # dataclass が sys.modules を引くため exec 前に登録
_spec.loader.exec_module(driver)


def summary(available: bool = True, varies: bool = True, value: int = 128) -> dict:
    if not available:
        return {"available": False}
    low = 0 if varies else value
    high = 255 if varies else value
    alpha = 255 if varies else value
    return {
        "available": True,
        "width": 960,
        "height": 540,
        "minRGBA": [low, low, low, alpha],
        "maxRGBA": [high, high, high, alpha],
        "samplesXYRGBA": [[0, 0, low, low, low, 255]],
    }


def payload(
    presented: dict | None = None,
    channel_display: dict | None = None,
    source_aov: dict | None = None,
) -> dict:
    return {
        "channel": "test",
        "presented": presented if presented is not None else summary(),
        "channelDisplay": channel_display if channel_display is not None else summary(),
        "sourceAov": source_aov or {},
        "rendererChannels": {},
    }


def spec_for(label: str) -> driver.ModeExpectation:
    for spec in driver.MODE_EXPECTATIONS:
        if spec.label == label:
            return spec
    raise KeyError(label)


def verdict_of(label: str, data: dict, baseline_presented: dict | None = None) -> dict:
    return driver.evaluate_mode(spec_for(label), data, baseline_presented)


class ModeTableTest(unittest.TestCase):
    def test_thirty_one_unique_modes_match_harness_labels(self) -> None:
        labels = [s.label for s in driver.MODE_EXPECTATIONS]
        self.assertEqual(31, len(labels))
        self.assertEqual(len(labels), len(set(labels)))
        # CompositionViewportChannelTestMain.cpp kChannelOptions と同順
        self.assertEqual(
            [
                "RGB", "Alpha", "RGBA", "R", "G", "B", "Depth", "Emission",
                "Object ID", "Material ID", "Albedo", "Albedo R", "Albedo G",
                "Albedo B", "Normal", "Normal X", "Normal Y", "Normal Z",
                "Velocity", "Velocity X", "Velocity Y", "Position",
                "Position X", "Position Y", "Position Z", "UV", "U", "V",
                "Unpremultiplied", "Luminance", "Matte",
            ],
            labels,
        )

    def test_cpu_route_modes_are_depth_ids_and_rgba(self) -> None:
        cpu = {s.label for s in driver.MODE_EXPECTATIONS if s.route == "cpu"}
        self.assertEqual({"RGBA", "Depth", "Object ID", "Material ID"}, cpu)


class EvaluateModeTest(unittest.TestCase):
    def test_color_passes_with_varying_presented_and_no_channel_display(self) -> None:
        result = verdict_of(
            "RGB", payload(channel_display=summary(available=False)))
        self.assertEqual("PASS", result["verdict"], result["checks"])

    def test_color_fails_when_presented_uniform(self) -> None:
        result = verdict_of(
            "RGB",
            payload(presented=summary(varies=False),
                    channel_display=summary(available=False)))
        self.assertEqual("FAIL", result["verdict"])

    def test_gpu_mode_requires_display_signal(self) -> None:
        result = verdict_of("R", payload(channel_display=summary(available=False)))
        self.assertEqual("FAIL", result["verdict"])
        failed = [c["check"] for c in result["checks"] if c["required"] and not c["ok"]]
        self.assertIn("display_signal_available", failed)

    def test_gpu_mode_requires_variation_on_chart(self) -> None:
        result = verdict_of(
            "R", payload(channel_display=summary(varies=False, value=200)))
        self.assertEqual("FAIL", result["verdict"])

    def test_depth_cpu_route_uses_source_aov(self) -> None:
        result = verdict_of(
            "Depth",
            payload(channel_display=summary(available=False),
                    source_aov={"depth": summary(varies=True)}))
        self.assertEqual("PASS", result["verdict"], result["checks"])

    def test_depth_fails_when_source_uniform(self) -> None:
        result = verdict_of(
            "Depth",
            payload(channel_display=summary(available=False),
                    source_aov={"depth": summary(varies=False, value=128)}))
        self.assertEqual("FAIL", result["verdict"])

    def test_depth_fails_when_gpu_surface_unexpectedly_present(self) -> None:
        result = verdict_of(
            "Depth",
            payload(channel_display=summary(varies=True),
                    source_aov={"depth": summary(varies=True)}))
        self.assertEqual("FAIL", result["verdict"])

    def test_velocity_uniform_is_allowed(self) -> None:
        result = verdict_of(
            "Velocity", payload(channel_display=summary(varies=False, value=0)))
        self.assertEqual("PASS", result["verdict"], result["checks"])

    def test_emission_accepts_source_fallback(self) -> None:
        result = verdict_of(
            "Emission",
            payload(channel_display=summary(available=False),
                    source_aov={"emission": summary(varies=False, value=0)}))
        self.assertEqual("PASS", result["verdict"], result["checks"])

    def test_beauty_group_invariance(self) -> None:
        baseline_presented = summary(varies=True)
        result = verdict_of(
            "G",
            payload(presented=summary(varies=False, value=10)),
            baseline_presented=baseline_presented)
        self.assertEqual("FAIL", result["verdict"])
        failed = [c["check"] for c in result["checks"] if c["required"] and not c["ok"]]
        self.assertIn("beauty_invariant_in_group", failed)

    def test_known_issue_tagged_on_failure(self) -> None:
        result = verdict_of(
            "Alpha", payload(channel_display=summary(varies=False, value=255)))
        self.assertEqual("FAIL", result["verdict"])
        self.assertIsNotNone(result["knownIssue"])


class BaselineCompareTest(unittest.TestCase):
    def test_identical_signatures_produce_no_diffs(self) -> None:
        data = payload(source_aov={"depth": summary()})
        recorded = {
            "presented": driver.signal_signature(data["presented"]),
            "channelDisplay": driver.signal_signature(data["channelDisplay"]),
            "sourceAov": {"depth": driver.signal_signature(data["sourceAov"]["depth"])},
        }
        self.assertEqual([], driver.compare_baseline("Depth", data, recorded))

    def test_uniformity_change_is_detected(self) -> None:
        recorded = {
            "presented": driver.signal_signature(summary(varies=True)),
            "channelDisplay": driver.signal_signature(summary(varies=True)),
            "sourceAov": {},
        }
        data = payload(
            presented=summary(varies=True),
            channel_display=summary(varies=False, value=255))
        diffs = driver.compare_baseline("Alpha", data, recorded)
        self.assertTrue(any("channelDisplay" in d for d in diffs), diffs)


if __name__ == "__main__":
    unittest.main()
