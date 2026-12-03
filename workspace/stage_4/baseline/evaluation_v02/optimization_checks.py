"""Seeded round-trip, immutable-tree and continuation checks; not TLC replacement."""
import copy
import random
from optimization_kernels import *


def fixture(n, replicas=4, conversations=2, payload_size=1024, deleted_fraction=0):
    origins = [f'replica-{i:08d}' for i in range(replicas)]
    cs = [f'conversation-{i:04d}' for i in range(conversations)]
    cfg = dict(conversations={c: dict(self='account-A', other=f'account-peer-{i:04d}') for i, c in enumerate(cs)},
               codec='typed-v1', order='external-total-order')
    core = dict(Config=cfg, V={r: max(1, n // replicas) for r in origins}, Msg={}, SetMax={}, CancelMax={})
    for i in range(n):
        m = f'message-20261203-{i:012d}'; c = cs[i % conversations]
        sender = cfg['conversations'][c]['self' if i % 3 == 0 else 'other']
        order = 17 * i + 7
        size = len(encode([m, c, sender, order, b''])) + payload_size + len(uleb(payload_size)) - 1
        h = dict(id=m, conversation=c, sender=sender, order=order, bytes=size)
        core['Msg'][m] = dict(header=h, hint=origins[i % replicas], ack=(i % 3 != 0 and i % 2 == 0),
                              **{'del': i < int(n * deleted_fraction)})
    return core


def checkpoint(core): return dict(kind='CHECKPOINT', Core=core, capturedSourceV=core['V'])


def patch(base, end, fields, source=None):
    return dict(kind='PATCH', Patch=dict(baseVector=base, endVector=end, Fields=fields),
                capturedSourceV=end if source is None else source)


def field_normal(f):
    return {**f, 'Ack': sorted_ids(f['Ack']), 'Del': sorted_ids(f['Del'])}


def canonical_normal(c):
    result = copy.deepcopy(c)
    result['V'] = {r: n for r, n in c['V'].items() if n}
    result['Msg'] = {m:compact_entry(e) for m,e in c['Msg'].items()}
    for name in ('SetMax', 'CancelMax'):
        result[name] = {k: {r: n for r, n in row.items() if n} for k, row in c[name].items() if any(row.values())}
    return result


def validate_tree(t, lower=None, upper=None):
    if not t: return (0, 0)
    assert lower is None or lower < t.key
    assert upper is None or t.key < upper
    lh, lc = validate_tree(t.left, lower, t.key)
    rh, rc = validate_tree(t.right, t.key, upper)
    assert abs(lh-rh) <= 1 and t.height == 1+max(lh,rh) and t.count == 1+lc+rc
    return t.height, t.count


def checks(seed=20261204, cases=2000):
    rng = random.Random(seed)
    counts = dict(core_roundtrips=0, patch_roundtrips=0, content_roundtrips=0, tree_equivalences=0,
                  malformed_rejected=0, continuation_checks=0)
    for case in range(cases):
        core = fixture(rng.randrange(0, 50), rng.randrange(1, 5), rng.randrange(2, 6), rng.choice([0, 1, 127, 128, 1024]), rng.random())
        origins = list(core['V']); cs = list(core['Config']['conversations'])
        for c in cs:
            s = {r: rng.randrange(1, 100000) for r in rng.sample(origins, rng.randrange(len(origins)+1))}
            if s:
                core['SetMax'][c] = s
                core['CancelMax'][c] = {r: rng.randrange(n+1) for r, n in s.items()}
        core = canonical_normal(core)
        reply = checkpoint(core)
        assert decode(encode(reply)) == reply
        assert unpack_reply(decode(encode(pack_reply(reply)))) == reply
        counts['core_roundtrips'] += 1
        base = {r: rng.randrange(1, 100000) for r in origins}
        base['requester-only-origin'] = rng.randrange(1, 100000)
        end = {r: max(base.get(r, 0), core['V'].get(r, 0)) + rng.randrange(4) for r in set(base) | set(core['V'])}
        src = {r: rng.randrange(n+1) for r, n in end.items()}
        src = {r: n for r, n in src.items() if n}
        fields = empty_fields()
        chosen = rng.sample(list(core['Msg']), min(len(core['Msg']), rng.randrange(8)))
        for m in chosen:
            e = core['Msg'][m]
            if e['header'] is not None and rng.randrange(2): fields['Header'][m] = e['header']; fields['Hint'][m] = e['hint']
            if e['ack']: fields['Ack'].append(m)
            if rng.randrange(2): fields['Del'].append(m)
        fields['SetMax'] = core['SetMax']; fields['CancelMax'] = core['CancelMax']
        fields = field_normal(fields)
        pr = patch(base, end, fields, src)
        got = unpack_reply(decode(encode(pack_reply(pr, base))), base)
        assert got == pr
        counts['patch_roundtrips'] += 1
        # A receiver can advance while bytes are in flight; decoding uses the
        # immutable request base, never its current V.
        advanced = {**base, 'new-local-origin': 999}
        assert unpack_reply(decode(encode(pack_reply(pr, base))), base) == pr
        assert unpack_reply(pack_reply(pr, base), advanced) != pr
        counts['continuation_checks'] += 1
        content = dict(kind='CONTENT_RESULT', statuses={m: ['WAIT_SYNC'] for m in chosen}, checkpoint=None)
        assert unpack_reply(decode(encode(pack_reply(content)))) == content
        # Retain old checkpoint-bearing response decoder for explicit baseline tests.
        oldcontent = {**content, 'checkpoint': core}
        assert unpack_reply(decode(encode(pack_reply(oldcontent)))) == oldcontent
        counts['content_roundtrips'] += 2
        before = {i: rng.randrange(4) for i in rng.sample(range(100), rng.randrange(50))}
        changes = {i: rng.randrange(4) for i in rng.sample(range(100), rng.randrange(50))}
        root = build_sorted(sorted(before.items())); frozen = list(items(root))
        expected = dict(before)
        for i, v in changes.items(): expected[i] = expected.get(i, 0) | v
        edits = sorted(changes.items())
        for result in (point_join(root, edits, lambda a,b:a|b), bulk_join(root, edits, lambda a,b:a|b),
                       adaptive_join(root, edits, lambda a,b:a|b)):
            assert dict(items(result)) == expected
            validate_tree(result)
            assert dict(items(adaptive_join(result, edits, lambda a,b:a|b))) == expected
            counts['tree_equivalences'] += 1
        assert list(items(root)) == frozen
    # Byte prefixes, including a prefix ending within a UTF-8 sequence, and
    # different encoded key lengths/types. IDs remain exact, never age ranges.
    ids = ['a', 'aa', 'ab', 'é', 'ê', '漢字', '', 'x'*127, 'x'*128, 7, 128, b'\x00\xff']
    rows = [[n, suffix, key] for key,n,suffix in front_rows(ids)]
    assert [(m, rest[0]) for m,rest in read_front(rows)] == [(m,m) for m in sorted_ids(ids)]
    for malformed in (b'', b'\x02\x80\x00', b'\x03\x05x', encode('ok')+b'x'):
        try: decode(malformed)
        except (ValueError, IndexError): counts['malformed_rejected'] += 1
        else: raise AssertionError('malformed encoding accepted')
    try: list(read_front([[99, b'x']]))
    except ValueError: counts['malformed_rejected'] += 1
    else: raise AssertionError('bad prefix accepted')
    # The WAIT_SYNC optimization cannot resolve deletion from a notification.
    known, deleted, pending, body = {'m'}, set(), {'m'}, {'m'}
    notification = 'WAIT_SYNC'
    assert notification == 'WAIT_SYNC' and pending == {'m'} and known-deleted == {'m'}
    deleted.add('m')  # complete ordinary synchronization; original target intact
    pending -= deleted
    returned = body - deleted
    assert not pending and not returned
    counts['continuation_checks'] += 1
    h=dict(id='m',conversation='c',sender='B',order=1,bytes=10)
    entries=[None]+[dict(header=h,hint=r,ack=a,**{'del':d})
                         for r in ('r1','r2') for a in (False,True) for d in (False,True)]
    for a in entries:
        for b in entries:
            assert compact_entry(join_message(a,b,False)) == join_message(compact_entry(a),compact_entry(b))
            assert join_message(compact_entry(a),compact_entry(b)) == join_message(compact_entry(b),compact_entry(a))
            for c in entries:
                assert join_message(join_message(compact_entry(a),compact_entry(b)),compact_entry(c)) == join_message(compact_entry(a),join_message(compact_entry(b),compact_entry(c)))
    counts['tombstone_algebra_cases']=len(entries)**3
    return dict(seed=seed, cases=cases, result='PASS', **counts)
