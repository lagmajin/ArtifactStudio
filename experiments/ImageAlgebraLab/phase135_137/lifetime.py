"""Exhaust all schedules and execute them in a bounded pool of tiny planes."""
from collections import Counter
from itertools import permutations
import numpy as np

def evaluate(node, args):
    return sum(args, ord(node)*np.ones((4,4),dtype=np.int32))

def verify(deps, expected):
    reference = {}
    for n, inputs in deps.items():
        reference[n] = evaluate(n,[reference[k] for k in inputs])

    counts = Counter()
    for order in permutations(deps):
        pos = {n:i for i,n in enumerate(order)}
        if any(pos[k]>=pos[n] for n in deps for k in deps[n]):
            continue
        end = {k:max(pos[n] for n in deps if k in deps[n]) for k in deps if k!='Z'}
        peak = max(sum(pos[k]<=t<=end[k] for k in end) for t in range(len(order)))
        pool = []
        active = {}
        for t,n in enumerate(order):
            active = {k:i for k,i in active.items() if end[k]>=t}
            if n!='Z':
                slot = next((i for i in range(len(pool)) if i not in active.values()),len(pool))
                if slot==len(pool):
                    pool.append(np.empty((4,4),dtype=np.int32))
                active[n] = slot
                dest = pool[slot]
            else:
                dest = np.empty((4,4),dtype=np.int32)
            dest[:] = evaluate(n,[pool[active[k]] for k in deps[n]])
            assert np.array_equal(dest,reference[n])
        assert len(pool)==peak
        counts[peak]+=1
        print(''.join(order),peak,sum(a.nbytes for a in pool))
    print(counts)
    assert counts == expected

verify(dict(L='', A='L', B='L', C='A', D='B', Z='CD'), {3:6})
verify(dict(L='', A='L', B='L', C='L', D='AB', Z='CD'), {4:8})
verify(dict(L='', A='L', B='L', C='A', D='A', E='CD', Z='EB'), {4:10})
verify(dict(A='', B='', C='A', D='A', E='CD', Z='EB'), {3:2,4:8})
