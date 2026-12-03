"""Recheck exact field-template byte counts after adaptive layout selection."""
import argparse,hashlib,json,random,sys
from pathlib import Path
from optimization_kernels import *
from optimization_checks import fixture,patch
ROOT=Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument('--label',default='final_field_metrics_02')
args=p.parse_args()
out=ROOT/'results'/(args.label+'.json')
if out.exists():raise SystemExit('Evidence already exists; use a fresh --label')
rows=[]
for n,random_ids in [(10000,False),(100000,False),(200000,False),(100000,True)]:
    core=fixture(n)
    if random_ids:
        rng=random.Random(8173);changed={}
        for i,(m,e) in enumerate(core['Msg'].items()):
            k=f'{rng.getrandbits(96):024x}{i:08x}';e['header']['id']=k;changed[k]=e
        core['Msg']=changed
    base=core['V'];end={**base};end[next(iter(end))]+=1
    clear=empty_fields();clear['Del']=sorted_ids(m for m,e in core['Msg'].items() if e['header']['conversation']=='conversation-0000')
    ack=empty_fields();ack['Ack']=sorted_ids([m for m,e in core['Msg'].items()
        if not e['del'] and not e['ack'] and e['header']['sender']!='account-A'][:100])
    result=dict(n=n,random_ids=random_ids)
    for name,f in [('clear',clear),('ack100',ack),('noop',empty_fields())]:
        reply=patch(base,end,f);wire=pack_reply(reply,base)
        assert unpack_reply(decode(encode(wire)),base)==reply
        result[name]=dict(before=len(encode(reply)),after=len(encode(wire)),fields_mode=wire[3][0])
    rows.append(result)
out.write_text(json.dumps(dict(result='PASS',profiles=rows,command=[sys.executable,'-B',str(Path(__file__).resolve()),*sys.argv[1:]],
    inputs_sha256={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in [Path(__file__),ROOT/'optimization_kernels.py',ROOT/'optimization_checks.py']}),indent=2),encoding='utf-8')
print(json.dumps(rows))
