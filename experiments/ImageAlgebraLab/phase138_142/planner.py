"""Exact unit-cost search for small pure DAGs. Z writes an external result."""
from collections import deque
from itertools import combinations, permutations

def solve(graph, budget, repeat):
    # A state retains live planes and (only for single evaluation) history.
    start = (frozenset(),frozenset())
    queue = deque([(start,())])
    seen = {start}
    while queue:
        (live,done),path = queue.popleft()
        if set(graph['Z']) <= live:
            return path
        for n,inputs in graph.items():
            if n=='Z' or n in live or n in done or not set(inputs)<=live:
                continue
            # Evict any subset before writing. Keep all required inputs.
            optional = sorted(live-set(inputs))
            for k in range(min(len(optional)+1,budget-len(inputs))):
                for keep in combinations(optional,k):
                    held = frozenset(inputs).union(keep)
                    state = (held|{n},done if repeat else done|{n})
                    if state not in seen:
                        seen.add(state)
                        queue.append((state,path+((n,held),)))
    return None

def replay(graph,plan,budget):
    live = {}
    for n,held in plan:
        assert held<=live.keys() and len(held)<budget
        live = {k:live[k] for k in held}
        live[n] = (n,tuple(live[k] for k in graph[n]))
    def expand(n):
        return (n,tuple(expand(k) for k in graph[n]))
    assert all(live[k]==expand(k) for k in graph['Z'])

def exhaustive(graph):
    best = len(graph)
    for order in permutations([k for k in graph if k!='Z']):
        live = set()
        peak = 0
        for i,n in enumerate(order):
            if not set(graph[n])<=live:
                break
            live.add(n)
            peak = max(peak,len(live))
            future = order[i+1:]+('Z',)
            live.intersection_update(set(''.join(graph[k] for k in future)))
        else:
            best = min(peak,best)
    return best

if __name__=='__main__':
    for graph,minimum in [
        (dict(L='',A='L',B='L',C='A',D='B',Z='CD'),3),
        (dict(L='',A='L',B='L',C='L',D='AB',Z='CD'),4),
        (dict(L='',A='L',B='L',C='A',D='A',E='CD',Z='EB'),4),
        (dict(A='',B='',C='A',D='A',E='CD',Z='EB'),3),
    ]:
        assert exhaustive(graph)==minimum
        for budget in range(1,5):
            for repeat in (False,True):
                path=solve(graph,budget,repeat)
                if not repeat:
                    assert (path is not None)==(budget>=minimum)
                if path is not None:
                    replay(graph,path,budget)
                print(''.join(graph),budget,repeat,
                      '-' if path is None else ''.join(n for n,_ in path))
