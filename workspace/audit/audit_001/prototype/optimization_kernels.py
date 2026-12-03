"""Executable reference kernels for the Stage 4 specification.

Not a network client or durable storage implementation. Only the Python standard
library is used. Values follow D-04's exact typed codec; map keys here are hashable
canonical scalar IDs. Wire transforms never change the decoded canonical Core.
"""
from dataclasses import dataclass
import math


def uleb(n):
    assert isinstance(n, int) and n >= 0
    out = bytearray()
    while n >= 128:
        out.append((n & 127) | 128)
        n >>= 7
    out.append(n)
    return bytes(out)


def encode(value):
    out = bytearray()

    def emit(v):
        if v is False:
            out.append(0)
        elif v is True:
            out.append(1)
        elif isinstance(v, int):
            out.append(2); out.extend(uleb(v))
        elif isinstance(v, bytes):
            out.append(3); out.extend(uleb(len(v))); out.extend(v)
        elif isinstance(v, str):
            b = v.encode('utf-8')
            out.append(4); out.extend(uleb(len(b))); out.extend(b)
        elif isinstance(v, dict):
            out.append(5); out.extend(uleb(len(v)))
            for key_bytes, key in sorted((encode(k), k) for k in v):
                out.extend(key_bytes); emit(v[key])
        elif isinstance(v, (list, tuple)):
            out.append(6); out.extend(uleb(len(v)))
            for item in v: emit(item)
        elif v is None:
            out.append(7)
        else:
            raise TypeError(type(v))
    emit(value)
    return bytes(out)


def decode(blob):
    pos = 0

    def uint():
        nonlocal pos
        start, result, shift = pos, 0, 0
        while True:
            if pos >= len(blob): raise ValueError('truncated integer')
            b = blob[pos]; pos += 1
            result |= (b & 127) << shift
            if b < 128: break
            shift += 7
        if blob[start:pos] != uleb(result): raise ValueError('nonminimal integer')
        return result

    def take(n):
        nonlocal pos
        if pos + n > len(blob): raise ValueError('truncated value')
        result = blob[pos:pos+n]; pos += n
        return result

    def value():
        nonlocal pos
        tag = take(1)[0]
        if tag in (0, 1): return bool(tag)
        if tag == 2: return uint()
        if tag in (3, 4):
            b = take(uint())
            return b if tag == 3 else b.decode('utf-8')
        if tag == 5:
            result, previous = {}, None
            for _ in range(uint()):
                start = pos; key = value(); kb = blob[start:pos]
                if previous is not None and kb <= previous: raise ValueError('map order')
                previous = kb
                if key in result: raise ValueError('duplicate key')
                result[key] = value()
            return result
        if tag == 6: return [value() for _ in range(uint())]
        if tag == 7: return None
        raise ValueError('unknown tag')
    result = value()
    if pos != len(blob): raise ValueError('trailing bytes')
    return result


def prefix_length(a, b):
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]: i += 1
    return i


def sorted_ids(ids):
    return sorted(ids, key=encode)


def front_rows(items):
    previous = b''
    for key in sorted_ids(items):
        kb = encode(key); n = prefix_length(previous, kb)
        yield key, n, kb[n:]
        previous = kb


def read_front(rows):
    previous = b''
    for row in rows:
        n, suffix = row[:2]
        if not isinstance(n, int) or not 0 <= n <= len(previous): raise ValueError('prefix length')
        kb = previous[:n] + suffix
        if previous and kb <= previous: raise ValueError('ID order')
        key = decode(kb)
        if encode(key) != kb: raise ValueError('ID encoding')
        yield key, row[2:]
        previous = kb


def pack_core(core):
    cfg = core['Config']; convs = sorted_ids(cfg['conversations'])
    origins = set(core['V']) | {e['hint'] for e in core['Msg'].values() if not e['del']}
    for name in ('SetMax', 'CancelMax'):
        for row in core[name].values(): origins.update(row)
    origins = sorted_ids(origins)
    ci = {c: i for i, c in enumerate(convs)}
    oi = {r: i for i, r in enumerate(origins)}
    rows = []
    for m, n, suffix in front_rows(core['Msg']):
        e = core['Msg'][m]
        if e['del']:
            assert e['header'] is None and e['hint'] is None
            rows.append([n, suffix, int(e['ack'])+2])
            continue
        h = e['header']; c = h['conversation']
        parties = cfg['conversations'][c]
        assert h['id'] == m and h['sender'] in (parties['self'], parties['other'])
        bit = int(h['sender'] != parties['self'])
        rows.append([n, suffix, ci[c], bit, h['order'], h['bytes'], oi[e['hint']],
                     int(e['ack']) + 2 * int(e['del'])])
    vec = [[oi[r], n] for r, n in sorted(core['V'].items(), key=lambda x: encode(x[0])) if n]
    maxima = []
    for name in ('SetMax', 'CancelMax'):
        maxima.append([[ci[c], oi[r], n] for c in sorted_ids(core[name])
                       for r in sorted_ids(core[name][c]) if (n := core[name][c][r])])
    return [cfg, origins, rows, vec, *maxima]


def unpack_core(packed):
    cfg, origins, rows, vec, sets, cancels = packed
    convs = sorted_ids(cfg['conversations'])
    core = dict(Config=cfg, Msg={}, V={}, SetMax={}, CancelMax={})
    for m, row in read_front(rows):
        if len(row) == 1:
            mask = row[0]; assert mask in (2,3)
            core['Msg'][m] = dict(header=None,hint=None,ack=bool(mask & 1),**{'del':True})
            continue
        cix, bit, order, size, rix, mask = row
        assert bit in (0, 1) and 0 <= mask < 4 and 0 <= cix < len(convs) and 0 <= rix < len(origins)
        c = convs[cix]; parties = cfg['conversations'][c]
        h = dict(id=m, conversation=c, sender=parties['other'] if bit else parties['self'], order=order, bytes=size)
        core['Msg'][m] = dict(header=h, hint=origins[rix], ack=bool(mask & 1), **{'del': bool(mask & 2)})
    for rix, n in vec:
        assert 0 <= rix < len(origins) and n > 0 and origins[rix] not in core['V']
        core['V'][origins[rix]] = n
    for name, triples in (('SetMax', sets), ('CancelMax', cancels)):
        for cix, rix, n in triples:
            assert 0 <= cix < len(convs) and 0 <= rix < len(origins) and n > 0
            row = core[name].setdefault(convs[cix], {})
            assert origins[rix] not in row
            row[origins[rix]] = n
    return core


def empty_fields():
    return dict(Header={}, Hint={}, Ack=[], Del=[], SetMax={}, CancelMax={})


def compact_entry(entry):
    if entry is None: return None
    if entry['del']: return dict(header=None,hint=None,ack=entry['ack'],**{'del':True})
    return dict(entry)


def join_message(a,b,compact=True):
    if a is None: return compact_entry(b) if compact else b
    if b is None: return compact_entry(a) if compact else a
    ack, deleted = a['ack'] or b['ack'], a['del'] or b['del']
    if compact and deleted: return dict(header=None,hint=None,ack=ack,**{'del':True})
    assert a['header']==b['header']
    hint=min((a['hint'],b['hint']),key=encode)
    return dict(header=a['header'],hint=hint,ack=ack,**{'del':deleted})


def pack_fields(fields):
    ids = set(fields['Header']) | set(fields['Hint']) | set(fields['Ack']) | set(fields['Del'])
    ack, deleted = set(fields['Ack']), set(fields['Del'])
    rows = []
    for m, n, suffix in front_rows(ids):
        h = fields['Header'].get(m)
        header = [] if h is None else [[h['conversation'], h['sender'], h['order'], h['bytes']]]
        hint = [fields['Hint'][m]] if m in fields['Hint'] else []
        rows.append([n, suffix, header, hint, int(m in ack) + 2 * int(m in deleted)])
    coded = [1, rows, fields['SetMax'], fields['CancelMax']]
    plain = [0, fields]
    # The specification permits cached exact encoded-size aggregates. This
    # executable reference calculates both sizes directly, with extra CPU cost.
    return coded if len(encode(coded)) <= len(encode(plain)) else plain


def unpack_fields(packed):
    if packed[0] == 0:
        assert len(packed) == 2
        return packed[1]
    assert packed[0] == 1 and len(packed) == 4
    _, rows, sets, cancels = packed
    result = empty_fields(); result['SetMax'] = sets; result['CancelMax'] = cancels
    for m, row in read_front(rows):
        header, hint, mask = row
        assert len(header) <= 1 and len(hint) <= 1 and 0 <= mask < 4
        if header:
            c, sender, order, size = header[0]
            result['Header'][m] = dict(id=m, conversation=c, sender=sender, order=order, bytes=size)
        if hint: result['Hint'][m] = hint[0]
        if mask & 1: result['Ack'].append(m)
        if mask & 2: result['Del'].append(m)
    return result


def sparse_diff(high, low):
    assert all(high.get(r, 0) >= n for r, n in low.items())
    return {r: n - low.get(r, 0) for r, n in high.items() if n > low.get(r, 0)}


def pack_reply(reply, request_base=None):
    if reply['kind'] == 'CHECKPOINT':
        assert reply['capturedSourceV'] == reply['Core']['V']
        return ['W1', 0, pack_core(reply['Core'])]
    if reply['kind'] == 'PATCH':
        p = reply['Patch']; assert p['baseVector'] == request_base
        return ['W1', 1, sparse_diff(p['endVector'], request_base), pack_fields(p['Fields']),
                sparse_diff(p['endVector'], reply['capturedSourceV'])]
    assert reply['kind'] == 'CONTENT_RESULT'
    optional = [] if reply['checkpoint'] is None else [pack_core(reply['checkpoint'])]
    return ['W1', 2, reply['statuses'], optional]


def unpack_reply(wire, request_base=None):
    assert wire[0] == 'W1'
    if wire[1] == 0:
        core = unpack_core(wire[2])
        return dict(kind='CHECKPOINT', Core=core, capturedSourceV=core['V'])
    if wire[1] == 1:
        assert request_base is not None
        inc, fields, deficit = wire[2:]
        end = dict(request_base)
        for r, n in inc.items():
            assert n > 0; end[r] = end.get(r, 0) + n
        source = dict(end)
        for r, n in deficit.items():
            assert 0 < n <= source.get(r, 0)
            source[r] -= n
            if source[r] == 0: del source[r]
        return dict(kind='PATCH', Patch=dict(baseVector=dict(request_base), endVector=end,
                    Fields=unpack_fields(fields)), capturedSourceV=source)
    assert wire[1] == 2 and len(wire[3]) <= 1
    return dict(kind='CONTENT_RESULT', statuses=wire[2], checkpoint=unpack_core(wire[3][0]) if wire[3] else None)


@dataclass(frozen=True, slots=True)
class Node:
    key: object
    value: object
    left: object = None
    right: object = None
    height: int = 1
    count: int = 1


def height(t): return t.height if t else 0
def count(t): return t.count if t else 0
def node(k, v, left=None, right=None): return Node(k, v, left, right, 1 + max(height(left), height(right)), 1 + count(left) + count(right))


def rebalance(t):
    bal = height(t.left) - height(t.right)
    if bal > 1:
        l = t.left
        if height(l.left) < height(l.right):
            x = l.right; l = node(x.key, x.value, node(l.key, l.value, l.left, x.left), x.right)
        return node(l.key, l.value, l.left, node(t.key, t.value, l.right, t.right))
    if bal < -1:
        r = t.right
        if height(r.right) < height(r.left):
            x = r.left; r = node(x.key, x.value, x.left, node(r.key, r.value, x.right, r.right))
        return node(r.key, r.value, node(t.key, t.value, t.left, r.left), r.right)
    return t


def put(t, k, v):
    if t is None: return node(k, v)
    if k == t.key: return t if v == t.value else node(k, v, t.left, t.right)
    if k < t.key: return rebalance(node(t.key, t.value, put(t.left, k, v), t.right))
    return rebalance(node(t.key, t.value, t.left, put(t.right, k, v)))


def items(t):
    if t:
        yield from items(t.left); yield (t.key, t.value); yield from items(t.right)


def build_sorted(rows):
    def build(lo, hi):
        if lo >= hi: return None
        mid = (lo + hi) // 2; k, v = rows[mid]
        return node(k, v, build(lo, mid), build(mid + 1, hi))
    assert all(rows[i-1][0] < rows[i][0] for i in range(1, len(rows)))
    return build(0, len(rows))


def bulk_join(t, changes, join):
    old = iter(items(t)); edits = iter(changes)
    a, b = next(old, None), next(edits, None); result = []
    while a is not None or b is not None:
        if b is None or (a is not None and a[0] < b[0]):
            result.append(a); a = next(old, None)
        elif a is None or b[0] < a[0]:
            result.append(b); b = next(edits, None)
        else:
            result.append((a[0], join(a[1], b[1]))); a, b = next(old, None), next(edits, None)
    return build_sorted(result)


def point_join(t, changes, join):
    for k, v in changes:
        current = t
        while current and current.key != k: current = current.left if k < current.key else current.right
        t = put(t, k, join(current.value, v) if current else v)
    return t


def use_bulk(n, t):
    return t > 0 and t * max(1, math.ceil(math.log2(n + 1))) >= n + t


def adaptive_join(t, changes, join):
    return bulk_join(t, changes, join) if use_bulk(count(t), len(changes)) else point_join(t, changes, join)
