"""Summarize and validate a complete cyclic benchmark CSV."""
import csv
import statistics
import math
import sys


def report(path):
    data = {}
    with open(path, newline='') as stream:
        for w,m,j,i,ms in csv.reader(stream):
            key = tuple(map(int,(w,m,j,i)))
            if key in data or not 0 < float(ms) < math.inf:
                raise ValueError(key)
            data[key] = float(ms)
    if len(data) != 216:
        raise ValueError('expected 216 measurements')
    print('|width|input|path|mean ms|p50 ms|p95 ms|median reduction %|')
    print('|---:|---|---|---:|---:|---:|---:|')
    for w in (1920,3840):
        gates = [True,True]
        for m,scene in enumerate(('dark','local','dense')):
            for i,name in enumerate(('reference','ring','skip')):
                series = sorted(data[w,m,j,i] for j in range(12))
                med = statistics.median(series)
                tail = series[math.ceil(.95*len(series))-1]
                if not i:
                    base,limit = med,tail*1.1
                else:
                    gates[i-1] &= med < base and tail <= limit
                print(f'|{w}|{scene}|{name}|{statistics.mean(series):.3f}|{med:.3f}|'
                      f'{tail:.3f}|{100*(1-med/base):.2f}|')
        print(f'{w} ring={gates[0]} skip={gates[1]}', file=sys.stderr)


if __name__ == '__main__':
    report(sys.argv[1])
