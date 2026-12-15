"""Create a local, offline gallery from complete JSONL records. Safe during capture."""
from collections import defaultdict
from pathlib import Path
import argparse
import json
import statistics

names = "中立|露出とコントラスト|彩度|色相回転|ハイライト圧縮|複合補正|暖色ホワイトバランス|マゼンタ寄りのティント|黒レベル補正|シャドウ持ち上げ|中間調の明度|ハイライト減光|S字カーブ|符号付きガンマ|対数圧縮|フィルム風トーンカーブ|自然な彩度|高輝度の彩度低減|赤系の選択補正|緑のかぶり軽減|青系の選択補正|チャンネルミキサー|モノクロ|セピア|二色調|シャドウとハイライトの色分け|ブリーチバイパス風|ネガ反転|色域内への彩度圧縮|マット仕上げ".split('|')
subjects = ['人物','森林','ネオン','街灯']


def summarize(rows):
    med = statistics.median
    regions = [r['regions']['full'] for r in rows]
    return dict(n=len(rows),passed=sum(r['passed'] for r in rows),
                repeat_fail=sum(not r['repeat'] for r in rows),
                temporal=max((r['temporal'][0] for r in rows if r['temporal']),default=None),
                temporal_over=sum(r['temporal'][1] for r in rows if r['temporal']),
                worst=max(s['maximum'] for s in regions),
                worst_rms=max(s['rms'] for s in regions),
                alpha_fail=sum(not r['alpha'] for r in rows),
                unequal=sum(not r['exact'] for r in rows),
                stable=sum(min(r['rounds'])>0 for r in rows),
                saved=med(r['saved'] for r in rows),
                fused=med(r['median'][1] for r in rows),
                stage=med(r['median'][2] for r in rows),
                p95=med(r['p95'][1] for r in rows))


def load(folder):
    with (folder/'records.jsonl').open() as f:
        return [json.loads(line) for line in f if line.endswith('\n')]


def build(folder):
    rows = load(folder)
    if not rows:
        raise ValueError('No measurements')
    groups = defaultdict(list)
    bylook = defaultdict(list)
    cycles = defaultdict(set)
    signatures = defaultdict(set)
    for r in rows:
        pair = (r['photo'],r['k'])
        groups[pair].append(r)
        bylook[r['k']].append(r)
        cycles[r['cycle']].add(pair)
        signatures[r['photo'],r['t']].add((r['input_hash'],r['base_digest']))
    if sum(map(len,cycles.values()))!=len(rows):
        raise ValueError('Duplicate case')
    report = dict(seconds=rows[-1]['elapsed'],total=summarize(rows),
                  cycles={i:len(v) for i,v in cycles.items()},
                  baseline_disagreements=sum(len(s)>1 for s in signatures.values()),
                  bylook={k:summarize(v) for k,v in bylook.items()},
                  byphoto={name:summarize([r for r in rows if r['photo']==i])
                           for i,name in enumerate(subjects) if (i,0) in groups})
    full = sum(n==120 for n in report['cycles'].values())
    cards = {}
    for (p,k),seq in groups.items():
        s = summarize(seq)
        first = seq[0]['regions']['full']
        cards[f'{p}-{k}'] = dict(**s,negative=100*first['negative']/first['n'],
                                high=100*first['high']/first['n'],steps=sorted(set(r['t'] for r in seq)))
    report['cases'] = cards
    (folder/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf8')
    lines = ['# 実写 GPU 計測','',f"全 {len(rows)} 件、完了 {full} 巡。数値合格 {report['total']['passed']} 件。",
             '', '各処理の時間は各回の中央値をさらに素材・時刻間で中央値集計した値。短縮は各標本の対差を同じ順に集計。単位は ms。両巡短縮は各実行の前後半両方で中央値が短い件数。',
             '', '|補正|合格/件数|融合|独立|短縮|両巡短縮|最大絶対誤差|',
             '|---|---:|---:|---:|---:|---:|---:|']
    for k,s in sorted(report['bylook'].items()):
        lines.append(f"|{names[k]}|{s['passed']}/{s['n']}|{s['fused']:.4f}|{s['stage']:.4f}|{s['saved']:.4f}|{s['stable']}|{s['worst']:.3g}|")
    (folder/'report.md').write_text('\n'.join(lines)+'\n',encoding='utf8',newline='\n')
    template = Path(__file__).with_name('photo_gallery.html').read_text(encoding='utf8')
    payload = dict(cards=cards,names=names,subjects=subjects,count=len(rows),cycles=full)
    (folder/'index.html').write_text(template.replace('/*REPORT*/null',json.dumps(payload,ensure_ascii=False)),encoding='utf8')
    print(len(rows),full,report['total'],report['baseline_disagreements'])


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    build(parser.parse_args().folder)
