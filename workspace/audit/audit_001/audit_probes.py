"""Independent audit probes. Reads candidate evidence; writes only beside this file.

Run with the supplied absolute Python executable and -B. All text is UTF-8.
"""
from pathlib import Path
import hashlib
import importlib.util
import json
import sys
from collections import deque

ROOT = Path(__file__).resolve().parent
WORKSPACE = ROOT.parent.parent
sys.path.insert(0, str(ROOT / 'prototype'))
from optimization_kernels import encode, empty_fields, pack_reply, unpack_reply, decode
from optimization_checks import fixture, patch, checkpoint


def evidence_integrity():
    path = WORKSPACE / 'stage_4' / 'validate_evidence.py'
    spec = importlib.util.spec_from_file_location('candidate_validator', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    # Call only the read-only validator helper; main writes candidate files.
    rows = []
    for stage, suite, prefix in [('stage_3', 'verification_suite.json', 'final4_'),
                                 ('stage_4', 'optimization_suite.json', '')]:
        source = WORKSPACE / stage
        for case in json.loads((source / suite).read_text(encoding='utf-8')):
            case = dict(case, label=prefix + case['label'])
            rows.append(module.validate_run(source, case))
    return {'checked_runs': len(rows), 'runs': rows}


def covers(a, b):
    return all(a.get(k, 0) >= v for k, v in b.items())


def charge(p):
    # D-04 CACHE_PATCH does not give the constant envelope byte count.
    # Zero is a favorable LOWER BOUND on candidate retention cost.
    return sum(len(encode(p[k])) for k in ('baseVector', 'endVector', 'Fields'))


def cache(journal, p, limit, coalesce):
    if (coalesce and journal and p['Fields'] == empty_fields()
            and journal[-1]['Fields'] == empty_fields()
            and journal[-1]['endVector'] == p['baseVector']):
        previous = journal.pop()
        p = dict(p, baseVector=previous['baseVector'])
    if charge(p) > limit:
        return
    while sum(charge(x) for x in journal) + charge(p) > limit:
        journal.popleft()
    journal.append(p)


def plan(journal, base, goal):
    f = dict(base)
    unused = list(journal)
    while not covers(f, goal):
        chosen = next((p for p in unused if covers(f, p['baseVector'])
                       and not covers(f, p['endVector'])), None)
        if chosen is None:
            return None
        assert chosen['Fields'] == empty_fields()
        for k, v in chosen['endVector'].items():
            f[k] = max(v, f.get(k, 0))
        unused.remove(chosen)
    return patch(base, f, empty_fields(), goal)


def legal_core(n, r):
    """Reachable source cut, unlike a free-form timing template.

    Each historical origin externally admits its assigned IDs with no active
    conversation. All cuts are joined. Origin 0 opens and closes both
    conversations, acknowledging all incoming IDs. Others join that cut.
    Every origin pin is retained. The requester has this exact metadata cut.
    """
    core = fixture(n, replicas=r)
    origins = list(core['V'])
    counts = {o: 0 for o in origins}
    for e in core['Msg'].values():
        counts[e['hint']] += 1
        e['ack'] = e['header']['sender'] != 'account-A'
    counts[origins[0]] += 4
    core['V'] = counts
    return core


def journal_workloads():
    rows = []
    # Both limits are experimental choices, not claimed product defaults.
    for n, r, effects, limit in [(10000, 4, 512, 65536),
                                 (100000, 4, 512, 65536),
                                 (100000, 128, 512, 1048576)]:
        core = legal_core(n, r)
        base = dict(core['V'])
        origin = next(iter(base))
        baseline, coalesced = deque(), deque()
        first_charge = None
        # Alternate OPEN(c1) and CLOSE(c1). Since all incoming IDs are
        # acknowledged and no messages arrive, every new patch has no fields.
        for step in range(effects):
            before = dict(core['V'])
            core['V'][origin] += 1
            p = patch(before, dict(core['V']), empty_fields())['Patch']
            if first_charge is None:
                first_charge = charge(p)
            cache(baseline, p, limit, False)
            cache(coalesced, p, limit, True)
        old_reply = plan(baseline, base, core['V'])
        new_reply = plan(coalesced, base, core['V'])
        assert old_reply is None and new_reply is not None
        old_reply = checkpoint(core)
        old_wire, new_wire = pack_reply(old_reply, base), pack_reply(new_reply, base)
        assert unpack_reply(decode(encode(new_wire)), base) == new_reply
        rows.append(dict(n=n, historical_origins=r, new_empty_effects=effects,
                         management_history='256 valid OPEN/CLOSE cycles on acknowledged c1',
                         journal_limit=limit, envelope_bytes_assumed=0,
                         first_entry_lower_bound_bytes=first_charge,
                         baseline_retained_entries=len(baseline),
                         baseline_journal_bytes_lower_bound=sum(map(charge, baseline)),
                         coalesced_retained_entries=len(coalesced),
                         coalesced_journal_bytes_lower_bound=sum(map(charge, coalesced)),
                         baseline_reply='CHECKPOINT', coalesced_reply='PATCH',
                         baseline_response_metadata_bytes=len(encode(old_wire)),
                         coalesced_response_metadata_bytes=len(encode(new_wire)),
                         unchanged_request_metadata_bytes=len(encode(['SYNC', base, False]))))
    # All receiver prefixes after the base can consume the composed certificate.
    # Additional compatible concurrent effects are preserved by vector max.
    checks = 0
    for length in range(1, 33):
        b = {'a': 2, 'b': 3}
        e = dict(b, a=2+length)
        for received in range(length+1):
            for concurrent in range(4):
                receiver = dict(b, a=2+received, c=concurrent)
                assert covers(receiver, b)
                joined = {k: max(receiver.get(k, 0), e.get(k, 0))
                          for k in set(receiver) | set(e)}
                explicit = dict(receiver)
                for counter in range(3, 3+length):
                    explicit['a'] = max(explicit['a'], counter)
                assert joined == explicit
                checks += 1
    return {'workloads': rows, 'prefix_continuation_checks': checks,
            'cost_kind': 'exact codec bytes and journal-policy simulation; no timing claim',
            'scope': 'consecutive empty certified patches with matching end/base only'}


if __name__ == '__main__':
    result = {'evidence_integrity': evidence_integrity(),
              'journal_workloads': journal_workloads(),
              'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (ROOT / 'audit_probe_results.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps({'checked_saved_runs': result['evidence_integrity']['checked_runs'],
                      'journal_workloads': result['journal_workloads']}, indent=2))
