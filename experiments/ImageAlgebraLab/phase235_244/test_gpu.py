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

    def test_layouts(self):
        self.assertEqual([gpu.layout(k) for k in ('compact','border_all','panel')],[0,1,2])
        record = dict(baseline=dict(p50=3,p95=4),compact=dict(p50=1,p95=2),
                      panel=dict(p50=2,p95=3))
        for control,expected in [('baseline',True),('compact',False)]:
            self.assertEqual(gpu.gate([record]*6,control,['panel']),{'panel':expected})

    def test_support(self):
        self.assertEqual([gpu.support(n) for n in ('panel','border_row','panel_xy')],[0,1,2])
        record = {prefix+suffix:dict(p50=2,p95=3)
                  for prefix in ('border','panel') for suffix in ('','_row','_xy')}
        record['panel']['p50']=3
        result = gpu.support_gate([record]*6)
        self.assertTrue(result['panel_xy'])
        self.assertFalse(result['border_row'])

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
