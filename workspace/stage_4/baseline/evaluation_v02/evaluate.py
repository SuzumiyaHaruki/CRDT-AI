"""Reproducible optimization checks and measured reference-kernel workloads.

No end-to-end device, disk or network performance is asserted. Network time
columns are explicitly an ideal serialization scenario, not measured latency.
"""
import argparse
import copy
import datetime
import gc
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import statistics
import sys
import time
from optimization_kernels import *
from optimization_checks import fixture, checkpoint, patch, checks, canonical_normal

ROOT = Path(__file__).resolve().parent


def measure(fn, repetitions):
    wall, cpu = [], []
    result = fn()  # warm-up, excluded
    for _ in range(repetitions):
        del result
        gc.collect()
        w, c = time.perf_counter(), time.process_time()
        result = fn()
        cpu.append(time.process_time()-c); wall.append(time.perf_counter()-w)
    return result, dict(wall_seconds=wall, cpu_seconds=cpu, wall_median=statistics.median(wall), cpu_median=statistics.median(cpu))


def transport(meta_bytes, payload_bytes=0, chunk_size=16384, retries=1):
    """Actual codec envelope sizes, deterministic fixed-packet repeat scenario."""
    size = meta_bytes + payload_bytes
    reqid = ['client', 'source', 'sync', 1]
    n = max(1, math.ceil(size/chunk_size))
    manifest = len(encode(['MANIFEST', reqid, size, chunk_size, n, size-(n-1)*chunk_size]))
    protocol = manifest + len(encode(['DONE', reqid]))
    for i in range(n):
        part = min(chunk_size, size-i*chunk_size)
        protocol += len(encode(['CHUNK', reqid, i, b'x'*part])) - part
    return dict(metadata=meta_bytes, payload=payload_bytes, protocol=protocol, chunks=n,
                first_attempt_total=size+protocol, repeated_total=retries*(size+protocol),
                retransmitted=(retries-1)*(size+protocol))


def selected_ids(core, count_limit=20, byte_limit=65536):
    queues = []
    for c in sorted_ids(core['Config']['conversations']):
        q = sorted((e['header']['order'], m) for m,e in core['Msg'].items()
                   if e['header']['conversation']==c and not e['del'])
        queues.append([m for _,m in reversed(q[-count_limit:])])
    chosen, left = [], byte_limit
    for index in range(count_limit):
        for q in queues:
            if index < len(q):
                m=q[index]; size=core['Msg'][m]['header']['bytes']
                if size <= left: chosen.append(m); left -= size
    return chosen


def message_record(core, m, payload_size=1024):
    h=core['Msg'][m]['header']
    return [m,h['conversation'],h['sender'],h['order'],b'x'*payload_size]


def profile(n, reps, conversations=2, deleted_fraction=0, random_ids=False):
    core = fixture(n, conversations=conversations,deleted_fraction=deleted_fraction)
    if random_ids:
        import random
        rng=random.Random(8173); remapped={}
        for i,(m,e) in enumerate(core['Msg'].items()):
            key=f'{rng.getrandbits(96):024x}{i:08x}'
            e['header']['bytes']+=len(encode(key))-len(encode(m))
            e['header']['id']=key;remapped[key]=e
        core['Msg']=remapped
    reply = checkpoint(core)
    compact_core=canonical_normal(core); compact_reply=checkpoint(compact_core)
    raw, raw_enc = measure(lambda: encode(reply), reps)
    packed, packed_enc = measure(lambda: encode(pack_reply(compact_reply)), reps)
    obj, raw_dec = measure(lambda: decode(raw), reps); assert obj==reply; del obj
    obj, packed_dec = measure(lambda: unpack_reply(decode(packed)), reps); assert obj==compact_reply; del obj
    ordered=[(encode(m),m,e) for m,e in core['Msg'].items()];ordered.sort()
    rows = [(key, int(e['ack'])+2*int(e['del'])) for key,m,e in ordered]
    tree, point_init = measure(lambda: point_join(None, rows, lambda a,b:a|b), reps)
    bulk, bulk_init = measure(lambda: build_sorted(rows), reps)
    assert list(items(tree)) == list(items(bulk)) == rows
    # Metadata mutation kernel: live conversation zero has n/K IDs; no bodies.
    target_conversation=next(iter(core['Config']['conversations']))
    edits = [(key,2) for key,m,e in ordered if not e['del'] and e['header']['conversation']==target_conversation]
    root, point_clear = measure(lambda: point_join(tree,edits,lambda a,b:a|b),reps)
    root2, bulk_clear = measure(lambda: adaptive_join(tree,edits,lambda a,b:a|b),reps)
    assert list(items(root)) == list(items(root2))
    assert list(items(tree)) == rows
    # Sparse update and duplicate/no-op opening control: adaptive must not scan N.
    sparse = [(rows[n//2][0],2)]
    _, sparse_point = measure(lambda: point_join(tree,sparse,lambda a,b:a|b),reps)
    _, sparse_auto = measure(lambda: adaptive_join(tree,sparse,lambda a,b:a|b),reps)
    base=dict(core['V']); end=dict(base); end[next(iter(end))]+=1
    targets=[m for m,e in core['Msg'].items() if not e['del'] and e['header']['conversation']==target_conversation]
    fields=empty_fields(); fields['Del']=sorted_ids(targets)
    clear_reply=patch(base,end,fields)
    clear_old=len(encode(clear_reply)); clear_new=len(encode(pack_reply(clear_reply,base)))
    empty=patch(base,end,empty_fields())
    one=empty_fields(); first=next(iter(core['Msg'])); one['Header'][first]=core['Msg'][first]['header']; one['Hint'][first]=core['Msg'][first]['hint']
    one_reply=patch(base,end,one)
    unread=[m for m,e in core['Msg'].items() if not e['del'] and not e['ack'] and e['header']['sender']!='account-A'][:100]
    opened=empty_fields(); opened['Ack']=sorted_ids(unread)
    opened_reply=patch(base,end,opened)
    initial, select_cost=measure(lambda:selected_ids(core),reps)
    initial_payload=sum(core['Msg'][m]['header']['bytes'] for m in initial)
    page_ids=targets[:50]
    page_records,page_cost=measure(lambda:encode([message_record(core,m) for m in page_ids]),reps)
    page_payload=sum(core['Msg'][m]['header']['bytes'] for m in page_ids)
    # Before: every DELETED response carries a complete checkpoint. After:
    # WAIT_SYNC is not incorporated; the ordinary sync channel supplies evidence.
    old_deleted=dict(kind='CONTENT_RESULT',statuses={m:['DELETED'] for m in page_ids},checkpoint=core)
    new_deleted=dict(kind='CONTENT_RESULT',statuses={m:['WAIT_SYNC'] for m in page_ids},checkpoint=None)
    request_meta=len(encode(['SYNC',base,False]))
    ideal_mbps=20; rtt=0.050
    before_local=raw_enc['wall_median']+raw_dec['wall_median']+point_init['wall_median']+select_cost['wall_median']
    after_local=packed_enc['wall_median']+packed_dec['wall_median']+bulk_init['wall_median']+select_cost['wall_median']
    result=dict(n=n,k=conversations,r=4,payload_size=1024,repetitions=reps,deleted_fraction=deleted_fraction,random_ids=random_ids,
        checkpoint_raw_bytes=len(raw),checkpoint_compact_bytes=len(packed),request_metadata_bytes=request_meta,
        checkpoint_before=transport(len(raw)),checkpoint_after=transport(len(packed)),
        three_transmissions_after=transport(len(packed),retries=3),
        raw_encode=raw_enc,compact_encode=packed_enc,raw_decode=raw_dec,compact_decode=packed_dec,
        point_initial_build=point_init,bulk_initial_build=bulk_init,point_clear=point_clear,adaptive_clear=bulk_clear,
        sparse_point=sparse_point,sparse_adaptive=sparse_auto,clear_targets=len(targets),bulk_branch=use_bulk(n,len(edits)),
        clear_patch_before=clear_old,clear_patch_after=clear_new,
        duplicate_or_read_open_before=len(encode(empty)),duplicate_or_read_open_after=len(encode(pack_reply(empty,base))),
        one_message_before=len(encode(one_reply)),one_message_after=len(encode(pack_reply(one_reply,base))),
        open_100_before=len(encode(opened_reply)),open_100_after=len(encode(pack_reply(opened_reply,base))),
        initial_count=len(initial),initial_payload_bytes=initial_payload,initial_selection=select_cost,
        local_first_use_kernels_before=before_local,local_first_use_kernels_after=after_local,
        ideal_link_mbps=ideal_mbps,ideal_rtt_seconds=rtt,
        ideal_first_use_before=before_local+(len(raw)+initial_payload)*8/(ideal_mbps*1e6)+2*rtt,
        ideal_first_use_after=after_local+(len(packed)+initial_payload)*8/(ideal_mbps*1e6)+2*rtt,
        page_count=len(page_ids),page_payload_bytes=page_payload,page_reply_encoded_bytes=len(page_records),page_encode=page_cost,
        deleted_page_before=len(encode(old_deleted)),deleted_page_after=len(encode(pack_reply(new_deleted))),
        total_unique_pin_record_bytes=sum(e['header']['bytes'] for e in core['Msg'].values() if not e['del']),
        serialized_canonical_core_bytes=len(encode(core)),serialized_compact_canonical_bytes=len(encode(compact_core)))
    return result


def vector_profiles():
    results=[]
    for rcount in (1,4,128,4096):
        base={f'replica-{i:08d}':1000 for i in range(rcount)}
        end=dict(base); end[next(iter(end))]+=1
        reply=patch(base,end,empty_fields())
        request=len(encode(['SYNC',base,False]))
        before=len(encode(reply)); after=len(encode(pack_reply(reply,base)))
        results.append(dict(historical_replicas=rcount,available_replicas=1,request_metadata=request,
                            response_before=before,response_after=after,total_before=request+before,total_after=request+after))
    return results


def main():
    p=argparse.ArgumentParser(); p.add_argument('--label',required=True)
    p.add_argument('--checks',action='store_true'); p.add_argument('--measure',action='store_true')
    p.add_argument('--repetitions',type=int,default=3); p.add_argument('--cases',type=int,default=2000)
    p.add_argument('--sizes',type=int,nargs='+',default=[10000,100000,200000])
    args=p.parse_args(); assert args.checks or args.measure
    out=ROOT/'results';out.mkdir(exist_ok=True); path=out/(args.label+'.json')
    if path.exists(): raise SystemExit('Use a new label')
    result=dict(command=[sys.executable,'-B',str(Path(__file__).resolve()),*sys.argv[1:]],
        started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        environment=dict(python=sys.version,platform=platform.platform(),processor=platform.processor(),
                         logical_cpus=os.cpu_count(),gc_enabled=gc.isenabled()),
        inputs_sha256={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in ROOT.glob('*.py')},status='running')
    path.write_text(json.dumps(result,indent=2),encoding='utf-8')
    try:
        if args.checks:
            result['checks']=checks(cases=args.cases)
            print(json.dumps(result['checks']),flush=True)
        if args.measure:
            result['profiles']=[]
            for n in args.sizes:
                row=profile(n,args.repetitions);result['profiles'].append(row)
                print(json.dumps({k:row[k] for k in ('n','checkpoint_raw_bytes','checkpoint_compact_bytes','local_first_use_kernels_before','local_first_use_kernels_after','clear_patch_before','clear_patch_after')}),flush=True)
                path.write_text(json.dumps(result,indent=2),encoding='utf-8')
            result['many_conversations']=profile(10000,args.repetitions,conversations=64)
            print('Many-conversation profile complete',flush=True)
            result['random_identifiers']=profile(100000,args.repetitions,random_ids=True)
            print('Random-identifier profile complete',flush=True)
            result['mostly_deleted']=profile(100000,args.repetitions,deleted_fraction=0.8)
            print('Deletion-heavy profile complete',flush=True)
            result['vectors']=vector_profiles()
        result['status']='finished';result['result']='PASS'
    except Exception as e:
        result['status']='failed';result['error']=repr(e)
        raise
    finally:
        result['finished_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
        path.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(str(path),flush=True)


if __name__=='__main__': main()
