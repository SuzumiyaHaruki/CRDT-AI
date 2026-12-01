"""Compare per-ID AVL erasure with atomic whole-conversation index reset.

The alternative preserves the original immutable target and all per-ID flags;
only the source's now-empty derived indexes are reset. Remote deletes retain
the original per-ID path. Counts are algorithmic, not wall-clock benchmarks.
"""
from pathlib import Path
import copy
import hashlib
import itertools
import json
from avl_reference import Tree

HERE = Path(__file__).resolve().parent


def state(records):
    t = Tree()
    result = {'tree': t, 'messages': {}, 'visible': [None, None], 'incoming': [None, None],
              'history': [set(), set()], 'unread': [0, 0], 'active': None,
              'reminder': [True, False], 'payload': set(), 'targets': [], 'covered': set()}
    for m, (conv, incoming, ack, deleted, safe) in enumerate(records, 1):
        result['messages'][m] = {'c': conv, 'incoming': incoming, 'ack': ack, 'deleted': deleted, 'safe': safe}
        if not deleted:
            result['visible'][conv] = t.insert(result['visible'][conv], m)
            if incoming:
                result['incoming'][conv] = t.insert(result['incoming'][conv], m)
            result['history'][conv].add(m)
            result['unread'][conv] += int(incoming and not ack)
        if not (deleted and safe):
            result['payload'].add(m)
    return result


def projection(s):
    return {'messages': s['messages'], 'payload': s['payload'], 'active': s['active'],
            'reminder': s['reminder'], 'history': s['history'], 'unread': s['unread'],
            'visible': [s['tree'].inspect(x)[0] for x in s['visible']],
            'incoming': [s['tree'].inspect(x)[0] for x in s['incoming']],
            'targets': [s['tree'].inspect(x)[0] for x in s['targets']]}


def clear(s, c, reset):
    tree = s['tree']
    root = s['visible'][c]
    s['targets'].append(root)  # Immutable Outbox/KeepRoot pin preserved.
    def apply(t):
        if t is None:
            return
        m, l, r, _ = tree.nodes[t]
        apply(l)
        fact = s['messages'][m]
        assert fact['c'] == c and not fact['deleted']
        fact['deleted'] = True
        if fact['safe']:
            s['payload'].discard(m)
        if not reset:
            s['visible'][c] = tree.erase(s['visible'][c], m)
            if fact['incoming']:
                s['incoming'][c] = tree.erase(s['incoming'][c], m)
            s['history'][c].remove(m)
            s['unread'][c] -= int(fact['incoming'] and not fact['ack'])
        apply(r)
        s['covered'].add(t)
    apply(root)
    if reset:
        s['visible'][c] = s['incoming'][c] = None
        s['history'][c] = set()
        s['unread'][c] = 0


def append(s, m, c, incoming):
    if m in s['messages']:
        # Fresh ADMIT preserves permanent flags. Supplied payload may be omitted
        # only under the same storage rule as the existing design.
        if not (s['messages'][m]['deleted'] and s['messages'][m]['safe']):
            s['payload'].add(m)
        return
    ack = incoming and s['active'] == c
    s['messages'][m] = {'c': c, 'incoming': incoming, 'ack': ack, 'deleted': False, 'safe': False}
    s['payload'].add(m)
    s['visible'][c] = s['tree'].insert(s['visible'][c], m)
    if incoming:
        s['incoming'][c] = s['tree'].insert(s['incoming'][c], m)
    s['history'][c].add(m)
    s['unread'][c] += int(incoming and not ack)


def equivalence():
    # Local semantic states covering both directions, both conversations,
    # acknowledgement, deletion and storage-evidence combinations.
    options = [(c, inc, ack, deleted, safe)
               for c in range(2) for inc in [False, True]
               for ack in ([False, True] if inc else [False])
               for deleted in [False, True] for safe in [False, True]]
    checked = 0
    for records in itertools.product(options, repeat=3):
        original = state(records)
        for active in [None, 0, 1]:
            if active is not None and original['unread'][active]:
                continue  # Preserve active-zero precondition.
            for c in [0, 1]:
                a, b = copy.deepcopy(original), copy.deepcopy(original)
                a['active'] = b['active'] = active
                clear(a, c, False)
                clear(b, c, True)
                assert projection(a) == projection(b)
                assert a['covered'] == b['covered']
                # A stale external duplicate and an untargeted late incoming ID.
                append(a, 1, records[0][0], records[0][1])
                append(b, 1, records[0][0], records[0][1])
                append(a, 4, c, True)
                append(b, 4, c, True)
                assert projection(a) == projection(b)
                checked += 1
    return checked


def costs(n):
    original = state([(0, m % 3 != 0, m % 2 == 0 and m % 3 != 0, False, m % 2 == 0)
                      for m in range(n)])
    rows = {}
    outputs = []
    for reset in [False, True]:
        s = copy.deepcopy(original)
        before = len(s['tree'].nodes)
        clear(s, 0, reset)
        outputs.append(projection(s))
        rows['reset' if reset else 'per_id'] = {'new_target_nodes': len(s['tree'].nodes) - before}
    assert outputs[0] == outputs[1]
    return {'messages_cleared': n, **rows, 'same_semantic_projection': True}


if __name__ == '__main__':
    count = equivalence()
    result = {'measurement': 'new immutable AVL node objects; not RSS or elapsed-time speedup',
              'equivalence_cases_with_continuations': count,
              'rows': [costs(2 ** k) for k in range(6, 15)],
              'scope': 'Local ClearHistory only, one atomic commit, keep exact target and per-ID flags; unchanged remote protocol.',
              'sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__), HERE/'avl_reference.py']}}
    (HERE/'clear_cost_results.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))
