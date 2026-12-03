"""Measured in-memory initialization pipeline, including all history indices.

Input is a fully received finite checkpoint. This excludes network and durability;
selected complete records are materialized locally as an accessible-holder fixture.
"""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import sys
from optimization_kernels import *
from optimization_checks import fixture,canonical_normal,checkpoint
from evaluate import measure,message_record

ROOT=Path(__file__).resolve().parent


def selected_ids(core):
    groups={c:[] for c in core['Config']['conversations']}
    for m,e in core['Msg'].items():
        if not e['del']: groups[e['header']['conversation']].append((e['header']['order'],m))
    queues=[[m for _,m in sorted(groups[c],reverse=True)[:20]] for c in sorted_ids(groups)]
    chosen=[];remaining=65536
    for i in range(20):
        for q in queues:
            if i<len(q) and core['Msg'][q[i]]['header']['bytes']<=remaining:
                chosen.append(q[i]);remaining-=core['Msg'][q[i]]['header']['bytes']
    return chosen


def initialize(blob,optimized,source):
    reply=unpack_reply(decode(blob)) if optimized else decode(blob)
    core=reply['Core']; ordered=sorted((encode(m),e) for m,e in core['Msg'].items())
    metadata=build_sorted(ordered) if optimized else point_join(None,ordered,lambda a,b:b)
    live={c:[] for c in core['Config']['conversations']}; unread={c:[] for c in live}
    for _,e in ordered:
        if e['del']: continue
        h=e['header']; key=(h['order'],h['id'])
        live[h['conversation']].append((key,h['id']))
        if h['sender']!='account-A' and not e['ack']: unread[h['conversation']].append((key,h['id']))
    roots=[]
    for table in (live,unread):
        roots.append({c:build_sorted(sorted(rows)) if optimized else point_join(None,rows,lambda a,b:b) for c,rows in table.items()})
    selection=selected_ids(core)
    records=[decode(encode(message_record(source,m))) for m in selection]
    assert len(records)==len(selection)
    return dict(core=core,metadata=metadata,live=roots[0],unread=roots[1],records=records,active=None,ready=True)


def main():
    p=argparse.ArgumentParser();p.add_argument('--label',required=True);p.add_argument('--sizes',type=int,nargs='+',default=[10000,100000,200000]);p.add_argument('--repetitions',type=int,default=2)
    a=p.parse_args();path=ROOT/'results'/(a.label+'.json')
    if path.exists():raise SystemExit('Use a new label')
    result=dict(command=[sys.executable,'-B',str(Path(__file__).resolve()),*sys.argv[1:]],status='running',
                inputs_sha256={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in ROOT.glob('*.py')},
                started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),profiles=[])
    path.write_text(json.dumps(result,indent=2),encoding='utf-8')
    for n in a.sizes:
        core=fixture(n);raw=encode(checkpoint(core));compact=encode(pack_reply(checkpoint(canonical_normal(core))))
        old,oldtime=measure(lambda:initialize(raw,False,core),a.repetitions)
        new,newtime=measure(lambda:initialize(compact,True,core),a.repetitions)
        assert old['core']==new['core'] and old['records']==new['records']
        for c in core['Config']['conversations']:
            assert list(items(old['live'][c]))==list(items(new['live'][c]))
            assert list(items(old['unread'][c]))==list(items(new['unread'][c]))
        row=dict(n=n,before=oldtime,after=newtime,initial_records=len(new['records']),
                 selected_payload_bytes=sum(len(encode(r)) for r in new['records']),
                 metadata_before=len(raw),metadata_after=len(compact))
        result['profiles'].append(row);print(json.dumps(row),flush=True)
        del old,new,core,raw,compact
        path.write_text(json.dumps(result,indent=2),encoding='utf-8')
    result['status']='finished';result['result']='PASS';result['finished_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
    path.write_text(json.dumps(result,indent=2),encoding='utf-8')


if __name__=='__main__':main()
