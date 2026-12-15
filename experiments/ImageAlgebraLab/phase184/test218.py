import unittest
from calibrate218 import evaluate, fit, parse, threshold


class Calibration(unittest.TestCase):
    def test_published_rounding(self):
        for a, b, m, expected in ((.318,.008,.335,.927), (1.301,.008,1.713,.755),
                                   (5.395,.275,5.559,.921)):
            self.assertAlmostEqual(threshold(a,b,m), expected, delta=.002)
        self.assertEqual(threshold(1,2,1), 0)
        self.assertEqual(threshold(3,1,1), 1)

    def test_invalid(self):
        for c, p in [(0,1), (.5,.01), (.5,float('nan')), (.5,float('inf'))]:
            with self.assertRaises(ValueError):
                fit([[0,1,.1],[c,1,p],[.75,1,p]])

    def test_logs(self):
        line = ' 1 0 0 2 1 0 1 1 1 1 1 1'
        log = 'route 9 10 0\nframe 0 0'+line+'\nframe 1 0'+line
        self.assertEqual(parse(log,1,10,.9)['selected'], 0)
        for s in (log.splitlines()[0], log.replace('10 0','10 3'),
                  log.replace('frame 1','frame 0'), log.replace(' 2 ',' nan ')):
            with self.assertRaises(ValueError):
                parse(s,1,10,.9)

    def test_synthetic_sweep(self):
        def fake(args):
            w,h,n,k = map(int,args[:4])
            tiles = ((w+15)//16)*((h+15)//16)
            backend = 3 if tiles <= 65535 else 5
            self.assertEqual(args[4], f'0,4,{backend}')
            count = round(tiles * {0:0, 2:.25, 3:.5625, 1:.0625, 4:1}.get(k,.85))
            c = count/tiles
            choice = backend if c < float(args[5]) else 0
            ms = [1,0,0,0,0,0]
            ms[backend] = .2+c
            ms[4] = ms[choice]
            row = ' '.join(map(str,ms+[1]*6))
            return f'route {count} {tiles} {choice}\n' + '\n'.join(
                f'frame {r} {i} {row}' for r in range(2) for i in range(n))
        for w in (1920,3840,7680):
            result = evaluate(w,w*9//16,20,fake)
            self.assertAlmostEqual(result['model']['threshold'], .8)
            self.assertTrue(result['candidate'])
            self.assertEqual(len(result['validation']),17)


if __name__ == '__main__':
    unittest.main()
