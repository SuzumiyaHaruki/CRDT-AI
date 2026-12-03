"""Executable reference for D-04 CACHE_PATCH and fixed-journal planning.

Vectors and fields are frozen values. Python encoding/sizing is explicit, unlike
the specified persistent trees' cached encoded sizes. No CPU timing is claimed.
"""
from collections import deque
from dataclasses import dataclass
from optimization_kernels import encode, decode, empty_fields, sorted_ids
from optimization_checks import patch

EMPTY = encode(empty_fields())

def vector(v):
    if isinstance(v, tuple):
        return v
    return tuple(sorted(((k,n) for k,n in v.items() if n), key=lambda kv:encode(kv[0])))

def covers(a,b):
    a=dict(a)
    return all(a.get(k,0)>=n for k,n in b)

def vmax(a,b):
    d=dict(a)
    for k,n in b:
        d[k]=max(n,d.get(k,0))
    return vector(d)

@dataclass(frozen=True)
class Certificate:
    base: tuple
    end: tuple
    fields: bytes
    charge: int

    @classmethod
    def make(cls, base, end, fields=None):
        base,end=vector(base),vector(end)
        assert covers(end,base)
        data=fields if isinstance(fields,bytes) else encode(fields if fields is not None else empty_fields())
        size=6+len(encode(dict(base)))+len(encode(dict(end)))+len(data)
        assert size == len(encode(['J1',dict(base),dict(end),decode(data)]))
        return cls(base,end,data,size)

    def value(self):
        return dict(baseVector=dict(self.base),endVector=dict(self.end),Fields=decode(self.fields))

class Journal:
    def __init__(self, limit, coalesce=True):
        assert limit>=0
        self.limit,self.coalesce=limit,coalesce
        self.entries=deque()
        self.charged=0
        self.stats=dict(combined=0,evicted=0,oversized=0,nonempty_barrier=0,
                        nonadjacent_barrier=0,oversized_p_saved=0)

    def cache(self,p):
        if p is None:
            return
        if self.coalesce and self.entries:
            q=self.entries[-1]
            if q.fields==EMPTY and p.fields==EMPTY:
                if q.end is p.base or q.end==p.base:
                    candidate=Certificate.make(q.base,p.end,EMPTY)
                    if candidate.charge<=self.limit:
                        self.entries.pop(); self.charged-=q.charge
                        self.stats['combined']+=1
                        self.stats['oversized_p_saved']+=p.charge>self.limit
                        self._append(candidate)
                        self.check()
                        return
                else:
                    self.stats['nonadjacent_barrier']+=1
            else:
                self.stats['nonempty_barrier']+=1
        if p.charge>self.limit:
            self.stats['oversized']+=1
            self.check()
            return
        self._append(p)
        self.check()

    def _append(self,p):
        while self.charged+p.charge>self.limit:
            self.charged-=self.entries.popleft().charge
            self.stats['evicted']+=1
        self.entries.append(p); self.charged+=p.charge

    def capture(self):
        return tuple(self.entries)

    def clear(self):
        self.entries.clear(); self.charged=0

    def check(self):
        assert self.charged==sum(p.charge for p in self.entries)<=self.limit

def join_fields(left,right):
    out=decode(encode(left))
    for m,h in right['Header'].items():
        assert m not in out['Header'] or out['Header'][m]==h
        out['Header'][m]=h
    for m,h in right['Hint'].items():
        out['Hint'][m]=min(h,out['Hint'].get(m,h),key=encode)
    for flag in ('Ack','Del'):
        out[flag]=sorted_ids(set(out[flag])|set(right[flag]))
    for kind in ('SetMax','CancelMax'):
        for c,origins in right[kind].items():
            target=out[kind].setdefault(c,{})
            for r,n in origins.items():
                target[r]=max(n,target.get(r,0))
    return out

def plan(captured,base,goal,budget=1_000_000):
    """Return certified PATCH or None for frozen checkpoint fallback.

    The prototype charges a conservative full union-coordinate scan per vector
    comparison (no short-circuit discount), including rejected candidate guards.
    Request/source vectors and captured certificates remain immutable.
    """
    base,goal=vector(base),vector(goal)
    work=base; fields=empty_fields(); unused=list(captured)
    stats=dict(entries_selected=0,guard_comparisons=0,vector_coordinates=0,
               fallback_reason=None)
    def guarded(a,b):
        nonlocal budget
        cost=len(set(dict(a))|set(dict(b)))
        stats['guard_comparisons']+=1;stats['vector_coordinates']+=cost
        if cost>budget:
            stats['fallback_reason']='planner_budget'
            return None
        budget-=cost
        return covers(a,b)
    while not covers(work,goal):
        chosen=None
        for i,p in enumerate(unused):
            first=guarded(work,p.base)
            if first is None:
                return None,stats
            if first:
                second=guarded(work,p.end)
                if second is None:
                    return None,stats
                if not second:
                    chosen=i;break
        if chosen is None:
            stats['fallback_reason']='coverage_gap'
            return None,stats
        p=unused.pop(chosen)
        fields=join_fields(fields,decode(p.fields));work=vmax(work,p.end)
        stats['entries_selected']+=1
    return patch(dict(base),dict(work),fields,dict(goal)),stats
