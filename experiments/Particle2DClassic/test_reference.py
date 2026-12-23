"""Independent math and source-contract checks. Does not execute Artifact."""
from collections import deque
from math import cos, isfinite
from pathlib import Path
from struct import pack, unpack
import unittest


SRC = Path(__file__).resolve().parents[2] / "Artifact" / "src"


def f32(x):
    return unpack("f", pack("f", float(x)))[0]


def key_number(x):
    compact = f"{x:.6g}"
    return compact if f32(compact) == x else f"{x:.9g}"


def parse_keys(text):
    if len(text) > 1024:
        raise ValueError
    if not text.strip():
        return []
    keys = []
    for pair in text.split(","):
        time, value = map(f32, pair.split(":"))
        if not all(isfinite(x) and 0 <= x <= 1 for x in (time, value)):
            raise ValueError
        if len(keys) >= 16 or (keys and time <= keys[-1][0]):
            raise ValueError
        keys.append((time, value))
    return keys


def sample(keys, time):
    if time <= keys[0][0]:
        return keys[0][1]
    for (a, left), (b, right) in zip(keys, keys[1:]):
        if time <= b:
            return left + (right-left)*(time-a)/(b-a)
    return keys[-1][1]


def field(x, y, t, seed):
    phase = ((seed * 2654435761) & 0xffffffff) * 1.4629180792671596e-9
    u = cos(x + y + t + phase)
    v = cos(2*x - y - 0.71*t + 2*phase)
    w = cos(x - 3*y + 0.43*t - phase)
    return 0.4*(u - 0.5*v - 0.75*w), 0.4*(-u - v - 0.25*w)


class ClassicParticleReference(unittest.TestCase):
    def test_custom_keys(self):
        keys = parse_keys("0:0, 0.2:1, 0.8:0.5, 1:0")
        for t, expected in zip((0, .1, .2, .5, .8, .9, 1), (0, .5, 1, .75, .5, .25, 0)):
            self.assertAlmostEqual(sample(keys, t), expected, delta=1e-6)
        self.assertEqual(parse_keys("  "), [])
        for t in (0, .4, 1):
            self.assertEqual(sample(parse_keys(".5:.25"), t), .25)
        self.assertEqual(sample(parse_keys(".2:1,.8:0"), 0), 1)
        self.assertEqual(sample(parse_keys(".2:1,.8:0"), 1), 0)

    def test_key_roundtrip_and_invalid_edits(self):
        keys = parse_keys(",".join(f"{i/15}:{1-i/15}" for i in range(16)))
        self.assertEqual(key_number(f32(.2)), "0.2")
        saved = ", ".join(f"{key_number(t)}:{key_number(v)}" for t, v in keys)
        self.assertEqual(parse_keys(saved), keys)
        for text in ("0", "0:0,", "0:0:0", "0:0,0:1", ".8:0,.4:1",
                     ".5:1,.500000001:0", "-.1:0", "1.1:0", "0:1.1", "0:-.1",
                     "nan:0", "0:inf", " " * 1025, "0:0,.01:1," + saved.split(", ", 1)[1]):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_keys(text)

    def test_custom_channel_routes(self):
        layer = (SRC / "Layer/ArtifactParticleLayer.cpp").read_text(encoding="utf8")
        gen = (SRC / "Generator/ArtifactParticleGenerator.cpp").read_text(encoding="utf8")
        for key in ("sizeKeys", "colorKeys", "opacityKeys"):
            self.assertIn(f'emitterJson["{key}"] = formatLifeKeys(params.{key})', layer)
            self.assertIn(f'parseLifeKeys(emitterJson["{key}"].toString())', layer)
            self.assertIn(f'params.{key} = {{}};', layer)
            self.assertIn(f'params.{key} = *keys;', layer)
            self.assertIn(f'params_.{key}.sample(normalizedLife)', gen)
            self.assertIn(f'params.{key}.sample(0.0f)', gen)
        self.assertEqual(gen.count("applyBirthKeys(p, params_);"), 2)

    def test_curl(self):
        h = 1e-5
        for step in range(120):
            x, y, t = step/17, -step/13, step/60
            dx = field(x+h, y, t, 42)[0] - field(x-h, y, t, 42)[0]
            dy = field(x, y+h, t, 42)[1] - field(x, y-h, t, 42)[1]
            self.assertLess(abs((dx + dy)/(2*h)), 1e-8)
        self.assertNotEqual(field(0, 0, 0, 42), field(0, 0, 0, 43))

    def test_life(self):
        for curve in (lambda x: x**3*(x*(6*x-15)+10),
                      lambda x: 1-(1-x)**3, lambda x: x**3):
            values = [curve(i/1024) for i in range(1025)]
            self.assertEqual((values[0], values[-1]), (0, 1))
            self.assertEqual(values, sorted(values))

    def test_history_wrap_and_rebirth(self):
        for length in (2, 3, 16, 63, 64):
            points = [None]*length
            for birth in (0, 1):
                head = count = 0
                expected = deque(maxlen=length)
                for step in range(150):
                    points[head] = (birth, step)
                    expected.appendleft((birth, step))
                    head = (head + 1) % length
                    count = min(count + 1, length)
                    self.assertEqual(list(expected), [
                        points[(head + length - 1 - age) % length]
                        for age in range(count)])

    def test_budget_and_float_handle(self):
        for n in (1, 2, 17, 1024):
            for length in range(2, 65):
                capacity = min(10000, 160000 // length) // n
                self.assertLessEqual(n*capacity*(12*length+12), 2**21)
                handle = (n-1)*10000 + capacity
                restored = int(unpack("f", pack("f", handle))[0])
                self.assertEqual(divmod(restored-1, 10000), (n-1, capacity-1))

    def test_layer_contract(self):
        layer = (SRC / "Layer/ArtifactParticleLayer.cpp").read_text(encoding="utf8")
        gen = (SRC / "Generator/ArtifactParticleGenerator.cpp").read_text(encoding="utf8")
        for key in ("curlStrength", "curlScale", "curlSpeed", "trailLength"):
            self.assertGreaterEqual(layer.count(f'Json["{key}"]'), 2)
            self.assertGreaterEqual(layer.count(f'.{key}"'), 2)
        self.assertIn('renderJson["trailLength"].toInt(1)', layer)
        self.assertIn('emitterJson["curlStrength"].toDouble(0.0)', layer)
        self.assertEqual(layer.count("emitParticleTrails(renderer, renderData"), 2)
        self.assertIn("impl_->resetTrails();", gen.split("void ParticleEmitter::clear()")[1].split("}")[0])
        self.assertIn("overrideMode <= 8", gen)
        self.assertIn("trail.head + impl_->length - 1 - age", gen)


if __name__ == "__main__":
    unittest.main()
