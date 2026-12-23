"""Print the phase373 report as a table."""
import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[3] / 'output/ImageAlgebraLab/phase373_376'
r = json.loads((OUT / 'report.json').read_text(encoding='utf-8'))
print('plate/mode'.ljust(34), 'gain'.ljust(24), 'neg'.ljust(8), 'over1'.ljust(8),
      'luma before->after'.ljust(24), 'centre after'.ljust(14), 'channel mean after')
for k, v in r.items():
    s = v['stats']
    g = ' '.join(f'{x:.3f}' for x in v['gain_gpu'])
    cm = ' '.join(f'{x:.4f}' for x in s['channel_mean_after'])
    print(k.ljust(34), g.ljust(24), f"{s['negative_share']:.4f}".ljust(8),
          f"{s['over_one_share']:.4f}".ljust(8),
          f"{s['luma_mean_before']:.5f}->{s['luma_mean_after']:.5f}".ljust(24),
          f"{s['luma_centre_mean_after']:.5f}".ljust(14), cm)
