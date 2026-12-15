import tempfile
from pathlib import Path
import unittest
import gpu


class Probe(unittest.TestCase):
    def test_parser(self):
        data = 'frame 0 0 1 0\nframe 1 0 2 0\n'
        self.assertEqual(gpu.parse(data,1),[1,2])
        for s in (data+data, '', data.replace('2 ','nan '),data.replace('2 ','0 ')):
            with self.assertRaises(ValueError):
                gpu.parse(s,1)

    def test_stats(self):
        self.assertEqual(gpu.stats(range(1,21)),dict(mean=10.5,p50=10.5,p95=19))

    def test_gate(self):
        record = {k:dict(p50=1,p95=2) for k in gpu.variants}
        record['baseline']['p50']=1.5
        record['compact']['p95']=2.21
        self.assertFalse(gpu.gate([record]*6)['compact'])
        self.assertTrue(gpu.gate([record]*6)['split'])
        with self.assertRaises(ValueError):
            gpu.gate([record]*5)

    def test_hash(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/'test'
            p.write_bytes(bytes(16))
            a = gpu.digest(p,16)
            p.write_bytes(bytes(15)+b'x')
            self.assertNotEqual(a,gpu.digest(p,16))
            with self.assertRaises(ValueError):
                gpu.digest(p,32)


if __name__=='__main__':
    unittest.main()
