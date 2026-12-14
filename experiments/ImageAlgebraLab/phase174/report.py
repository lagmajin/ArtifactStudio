"""Print the phase174 measurement table from summary.json."""
import json
from pathlib import Path

out = Path(__file__).resolve().parents[3] / 'output/ImageAlgebraLab/phase174'
data = json.loads((out / 'summary.json').read_text(encoding='utf-8'))

labels = ['full', 'detect', 'flags', 'rect']
print('|case|changed|rects|coverage|' + '|'.join(f'{l} p50/p95 ms' for l in labels) + '|')
print('|---|---|---|---|' + '---|' * len(labels))
for key in sorted(data, key=lambda k: (int(k.split('-')[0]), int(k.split('-')[1]))):
    row = data[key]
    cells = []
    if 'p50_p95' in row:
        p50, p95 = row['p50_p95']
        for i in range(4):
            cells.append(f'{p50[i]:.3f} / {p95[i]:.3f}')
    else:
        cells = ['-'] * 4
    print(f'|{key}|{row["changed"]}|{row["rects"]}|{row["coverage"]*100:.2f}%|' + '|'.join(cells) + '|')
