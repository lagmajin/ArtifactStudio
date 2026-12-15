"""Independent float32 oracle, with a fresh temporary directory per run."""
import subprocess
import sys
import tempfile
from pathlib import Path
import numpy as np


def blur(image):
    for axis in (1, 0):
        indices = np.arange(image.shape[axis])
        result = np.zeros_like(image)
        for i, weight in enumerate((1,8,28,56,70,56,28,8,1)):
            result += np.take(image, indices+i-4, axis=axis, mode="clip") * np.float32(weight)
        image = result / np.float32(256)
    return image


def reference(a):
    b = blur(a)
    g = b[..., :3] + np.float32(.5)*blur(np.maximum(b[..., :3]-np.float32(1), 0))
    b[..., :3] = g + np.float32(.75)*(g-blur(g))
    return b


def run(exe):
    rng = np.random.default_rng(230)
    count = 0
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp)
        for h,w in ((1,1),(2,17),(31,1),(13,19),(37,53),(67,113),(129,257)):
            for mode in range(5):
                a = rng.random((h,w,4), dtype=np.float32)
                a[..., :3] *= a[..., 3:] * np.float32(8 if mode == 0 else .75)
                if mode == 1:
                    a[0,-1] = [128,-.5,0,0]
                elif mode == 2:
                    a[h//2,:,0] = 128
                elif mode == 3:
                    a[:] = [1,np.nextafter(np.float32(1),np.float32(2)),0,1]
                elif mode == 4:
                    a[:] = 0
                expected = reference(a)
                a.tofile(folder/'input.bin')
                subprocess.run([exe,'oracle',str(w),str(h),'input.bin'],cwd=folder,check=True)
                for name in ('ring','skip'):
                    got = np.fromfile(folder/(name+'.bin'),np.float32).reshape(a.shape)
                    np.testing.assert_array_equal(got.view(np.uint32), expected.view(np.uint32))
                count += 1
    print('independent float32 oracle:', count, 'images x 2')


if __name__ == '__main__':
    run(Path(sys.argv[1]).resolve())
