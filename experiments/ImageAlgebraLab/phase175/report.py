"""Print the phase175 measurement table from summary.json."""
import json
from pathlib import Path

out = Path(__file__).resolve().parents[3] / 'output/ImageAlgebraLab/phase175'
data = json.loads((out / 'summary.json').read_text(encoding='utf-8'))

labels = ['full', 'detect', 'flags', 'rect', 'smart', 'pred']
print('|case|coverage|analytic us|enumer us|' + '|'.join(f'{l} p50/p95 ms' for l in labels) + '|')
print('|---|---|---|---|' + '---|' * len(labels))
for key in sorted(data, key=lambda k: (int(k.split('-')[0]), int(k.split('-')[1]))):
    row = data[key]
    cells = []
    if 'p50_p95' in row:
        p50, p95 = row['p50_p95']
        for i in range(6):
            cells.append(f'{p50[i]:.3f} / {p95[i]:.3f}')
    else:
        cells = ['-'] * 6
    print(f'|{key}|{row["coverage"]*100:.2f}%|{row["analytic_us"]:.1f}|{row["enumer_us"]:.1f}|' + '|'.join(cells) + '|')
