"""Compare arbitrary nonempty composition against the retained narrow policy."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import sys
from journal_coalescing import Certificate,Journal,vector,join_fields,plan
from optimization_kernels import encode,empty_fields,pack_reply,join_message
from verify_journal import reachable_core

ROOT=Path(__file__).resolve().parent
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--label',default='aud001_tradeoffs_01')
    args=parser.parse_args();out=ROOT/'results'/(args.label+'.json')
    if out.exists():raise SystemExit('Use a fresh label')
    core=reachable_core(100,4);start=vector(core['V']);origin=next(iter(core['V']))
    c=next(iter(core['Config']['conversations']));other=core['Config']['conversations'][c]['other']
    journal=Journal(65536);all_fields=empty_fields();request=None
    for i in range(100):
        m=f'future-{i:06d}';ordering=10000+17*i
        record=[m,c,other,ordering,'x'*1024]
        h=dict(id=m,conversation=c,sender=other,order=ordering,bytes=len(encode(record)))
        assert h['sender']==core['Config']['conversations'][c]['other']
        before=vector(core['V']);core['V'][origin]+=1
        core['Msg'][m]=dict(header=h,hint=origin,ack=False,**{'del':False})
        f=empty_fields();f['Header'][m]=h;f['Hint'][m]=origin
        p=Certificate.make(before,core['V'],f);journal.cache(p)
        all_fields=join_fields(all_fields,f)
        if i==98:
            request=vector(core['V']);request_core=copy.deepcopy(core)
    goal=vector(core['V'])
    general=Certificate.make(start,goal,all_fields)
    assert general.charge<=journal.limit and len(journal.entries)==100
    selected,selected_stats=plan(journal.capture(),request,goal)
    broad,broad_stats=plan((general,),request,goal)
    assert selected is not None and broad is not None
    assert len(selected['Patch']['Fields']['Header'])==1
    assert len(broad['Patch']['Fields']['Header'])==100
    for reply in (selected,broad):
        receiver=copy.deepcopy(request_core);f=reply['Patch']['Fields']
        for m,h in f['Header'].items():
            entry=dict(header=h,hint=f['Hint'][m],ack=False,**{'del':False})
            receiver['Msg'][m]=join_message(receiver['Msg'].get(m),entry)
        receiver['V']=reply['Patch']['endVector']
        assert receiver==core
    size=lambda reply:len(encode(pack_reply(reply,dict(request))))
    result=dict(result='PASS',history='100 new independent externally accepted messages after a shared cut; requester already covers first 99',
                journal_limit=journal.limit,selected_entries=len(journal.entries),
                selected_journal_bytes=journal.charged,general_journal_bytes=general.charge,
                selected_patch_bytes=size(selected),general_patch_bytes=size(broad),
                selected_fields=1,general_fields=100,selected_planner=selected_stats,general_planner=broad_stats,
                method='Exact byte comparison using actual planner; no latency measurement. Broad composition is a compared alternative, not the selected cache rule.',
                command=[sys.executable,'-B',str(Path(__file__).resolve()),*sys.argv[1:]],
                inputs_sha256={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in
                  ['journal_tradeoffs.py','journal_coalescing.py','verify_journal.py','optimization_kernels.py','optimization_checks.py']})
    assert result['selected_patch_bytes']<result['general_patch_bytes']
    out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');print(json.dumps(result))
if __name__=='__main__':main()
