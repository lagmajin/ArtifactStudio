"""Offline preview selection for one measured fixture and one effect."""
from pathlib import Path
import argparse
import json
import math

def choose(case, limit_ms, loss_percent, moving):
    if not math.isfinite(limit_ms) or limit_ms<=0 or not 0<=loss_percent<=100:
        raise ValueError("Expected a positive time budget and a loss limit in [0,100].")
    variants=case['variants']
    exact=case['exact']
    def p95(k):
        return max(run[1] for run in variants[k]['runsMeanP95ms'])
    route=exact
    if moving:
        eligible=[k for k,v in variants.items() if v['loss'] is not None
                  and v['loss']<=loss_percent/100 and p95(k)<=limit_ms]
        route=min(eligible,key=lambda k:(variants[k]['loss'],variants[k]['meanMs']),default=None)
    return dict(route=route,met=route is not None and p95(route)<=limit_ms,
                loss=None if route is None else variants[route]['loss'],
                p95ms=None if route is None else p95(route))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('case')
    parser.add_argument('ms',type=float)
    parser.add_argument('percent',type=float)
    args=parser.parse_args()
    case=json.loads(Path(__file__).with_name('linear.json').read_text())['results'][args.case]
    if 'exact' not in case:
        parser.error('No timing for this resolution.')
    for state in ['moving','stopped']:
        print(state,choose(case,args.ms,args.percent,state=='moving'))
