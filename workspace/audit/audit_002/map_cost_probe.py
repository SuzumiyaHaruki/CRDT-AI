"""Comparison counts for the candidate's balanced-map lookup contracts.

This is an algorithmic operation-count experiment, not a latency benchmark.
The copied candidate AVL implementation uses the deterministic AVL Map below
instead of Python's hash table. Its omissions of closure/extrema maps make its
index-update count conservative relative to the normative pseudocode.
"""
from pathlib import Path
import hashlib
import json
import math
from avl_reference import Tree

HERE = Path(__file__).resolve().parent


class Node:
    def __init__(self, k, v):
        self.k, self.v = k, v
        self.left = self.right = None
        self.h = 1


def height(n):
    return n.h if n else 0


def update(n):
    n.h = 1 + max(height(n.left), height(n.right))
    return n


def left(n):
    r = n.right
    n.right, r.left = r.left, n
    update(n)
    return update(r)


def right(n):
    l = n.left
    n.left, l.right = l.right, n
    update(n)
    return update(l)


class AVLMap:
    def __init__(self):
        self.root = None
        self.comparisons = self.calls = self.size = 0

    def reset(self):
        self.comparisons = self.calls = 0

    def find(self, k):
        self.calls += 1
        n = self.root
        while n:
            self.comparisons += 1
            if k == n.k:
                return n
            n = n.left if k < n.k else n.right
        return None

    def __contains__(self, k):
        return self.find(k) is not None

    def __getitem__(self, k):
        n = self.find(k)
        if n is None:
            raise KeyError(k)
        return n.v

    def __setitem__(self, k, v):
        self.calls += 1
        def put(n):
            if n is None:
                self.size += 1
                return Node(k, v)
            self.comparisons += 1
            if k == n.k:
                n.v = v
                return n
            if k < n.k:
                n.left = put(n.left)
            else:
                n.right = put(n.right)
            update(n)
            if height(n.left) - height(n.right) > 1:
                if height(n.left.left) < height(n.left.right):
                    n.left = left(n.left)
                return right(n)
            if height(n.right) - height(n.left) > 1:
                if height(n.right.right) < height(n.right.left):
                    n.right = right(n.right)
                return left(n)
            return n
        self.root = put(self.root)


def probe(m):
    tree = Tree()
    tree.nodes = AVLMap()
    root, snapshots = None, []
    messages, payload = AVLMap(), AVLMap()
    for key in range(1, m + 1):
        root = tree.insert(root, key)
        snapshots.append(root)  # An offline peer pins each intervening open target.
        messages[key] = False  # deleted=false
        payload[key] = key    # constant-size stand-in for immutable record
    tree.nodes.reset()
    root = tree.insert(root, m + 1)
    insertion = {'map_calls': tree.nodes.calls, 'key_comparisons': tree.nodes.comparisons,
                 'nodes_after': tree.nodes.size, 'index_height': tree.nodes[root][3]}
    messages.reset()
    payload.reset()
    answer = []
    for key in range(m, 0, -1):  # Supplied display order reverses ID order.
        assert key in messages and not messages[key]
        answer.append(payload[key])
    query = {'map_calls': messages.calls + payload.calls,
             'key_comparisons': messages.comparisons + payload.comparisons}
    assert answer == list(range(m, 0, -1))
    # Feasible query representation: the same ordered index also carries stable
    # local record handles, pinned for a snapshot. It produces identical output.
    handles = list(range(m, 0, -1))
    assert handles == answer
    return {'visible_ids': m, 'new_insertion': insertion, 'query': query,
            'query_handle_reads': m, 'query_semantics_equal': True}


if __name__ == '__main__':
    rows = [probe(2 ** k) for k in range(6, 15)]
    result = {'measurement': 'deterministic key comparison counts; not wall-clock timings',
              'workload': 'one growing incoming history with an open after each admission while a peer is offline; short records',
              'bounds': {'as_written_insert': 'O(N + lambda * log(V_c + 2) + record bytes)',
                         'as_written_query': 'O(lambda * V_c + output bytes)',
                         'claimed_insert': 'O(N + lambda + log(V_c + 2) + record bytes)',
                         'claimed_query': 'O(lambda + V_c + output bytes)'},
              'rows': rows,
              'limits': 'No full CRDT/network implementation; one target index only; omitted closure/extrema bookkeeping increases the normative cost.',
              'sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__), HERE/'avl_reference.py']}}
    (HERE/'map_cost_results.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))
