"""Recheck exact field-template byte counts after adaptive layout selection."""
import hashlib,json,random,sys
from pathlib import Path
from optimization_kernels import *
from optimization_checks import fixture,patch
ROOT=Path(__file__).resolve().parent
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
    ack=empty_fields();ack['Ack']=sorted_ids(list(core['Msg'])[:100])
    result=dict(n=n,random_ids=random_ids)
    for name,f in [('clear',clear),('ack100',ack),('noop',empty_fields())]:
        reply=patch(base,end,f);wire=pack_reply(reply,base)
        assert unpack_reply(decode(encode(wire)),base)==reply
        result[name]=dict(before=len(encode(reply)),after=len(encode(wire)),fields_mode=wire[3][0])
    rows.append(result)
out=ROOT/'results'/'final_field_metrics.json'
if out.exists():raise SystemExit('Evidence already exists')
out.write_text(json.dumps(dict(result='PASS',profiles=rows,command=[sys.executable,'-B',str(Path(__file__).resolve())],
    inputs_sha256={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in [Path(__file__),ROOT/'optimization_kernels.py',ROOT/'optimization_checks.py']}),indent=2),encoding='utf-8')
print(json.dumps(rows))
