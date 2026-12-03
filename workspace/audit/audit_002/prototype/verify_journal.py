"""AUD-001: exact cache/planner tests and reachable-history byte comparisons.

Generated tests use PatchTransfer's monotone-fact abstraction. Cost histories use
valid chat OPEN/CLOSE, duplicate admission and reminder operations from a
reachable shared cut. No runtime or network latency measurement is claimed.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import random
import sys
from journal_coalescing import Certificate, Journal, covers, plan, vector, vmax, EMPTY
from optimization_kernels import encode, decode, empty_fields, pack_reply, unpack_reply
from optimization_checks import fixture, checkpoint

ROOT=Path(__file__).resolve().parent

def expected(events,v):
    v=dict(v)
    return set().union(*(e['full'] for e in events if e['n']<=v.get(e['origin'],0))) if events else set()

def certificate_sound(p,events):
    f=decode(p.fields)
    assert expected(events,p.base)|set(f['Ack']) == expected(events,p.end)

def generated_checks(seed,cases):
    rng=random.Random(seed)
    totals=dict(steps=0,local=0,remote_entries=0,checkpoints=0,captures=0,
                frozen_completions=0,combined=0,evicted=0,oversized=0,
                nonempty_barrier=0,nonadjacent_barrier=0)
    for _ in range(cases):
        replicas=['a','b','c']; vv={r:vector({}) for r in replicas}
        facts={r:set() for r in replicas};events=[]
        journals={r:Journal(rng.choice([0,115,160,240,512,2048])) for r in replicas}
        captures=[]
        for step in range(60):
            r,s=rng.sample(replicas,2);kind=rng.randrange(7)
            if kind<3:
                target={f for f in ['f1','f2','f3'] if rng.randrange(3)==0}
                b=vv[r];d=dict(b);d[r]=d.get(r,0)+1;e=vector(d)
                fields=empty_fields();fields['Ack']=sorted(target-facts[r])
                events.append(dict(origin=r,n=d[r],base=b,full=target))
                p=Certificate.make(b,e,fields);vv[r]=e;facts[r]|=target
                journals[r].cache(p);totals['local']+=1
            elif kind==3 and journals[s].entries:
                p=rng.choice(list(journals[s].entries))
                if covers(vv[r],p.base):
                    vv[r]=vmax(vv[r],p.end);facts[r]|=set(decode(p.fields)['Ack'])
                    journals[r].cache(p);totals['remote_entries']+=1
            elif kind==4:
                vv[r]=vmax(vv[r],vv[s]);facts[r]|=facts[s]
                totals['checkpoints']+=1
                if rng.randrange(3)==0: journals[r].clear()
            elif kind==5:
                frozen=journals[s].capture()
                encoded=encode([p.value() for p in frozen])
                captures.append((frozen,encoded,vv[r],vv[s],frozenset(facts[s]),r))
                totals['captures']+=1
            elif captures:
                frozen,encoded,b,goal,sourcefacts,dst=captures.pop(0)
                assert encode([p.value() for p in frozen])==encoded
                reply,_=plan(frozen,b,goal,rng.choice([0,10,100000]))
                if reply is None:
                    vv[dst]=vmax(vv[dst],goal);facts[dst]|=sourcefacts
                else:
                    p=reply['Patch']
                    assert covers(vv[dst],vector(p['baseVector']))
                    vv[dst]=vmax(vv[dst],vector(p['endVector']))
                    facts[dst]|=set(p['Fields']['Ack'])
                totals['frozen_completions']+=1
            for device in replicas:
                assert facts[device]==expected(events,vv[device])
                for ev in events:
                    if ev['n']<=dict(vv[device]).get(ev['origin'],0):
                        assert covers(vv[device],ev['base'])
                journals[device].check()
                for p in journals[device].entries: certificate_sound(p,events)
            for frozen,encoded,*_ in captures:
                assert encode([p.value() for p in frozen])==encoded
            totals['steps']+=1
        for journal in journals.values():
            for key in ('combined','evicted','oversized','nonempty_barrier','nonadjacent_barrier'):
                totals[key]+=journal.stats[key]
    assert all(totals[k]>0 for k in totals), totals
    return dict(result='PASS',seed=seed,cases=cases,**totals)

def boundaries():
    # Empty operands can be combined before standalone oversize rejection.
    q=Certificate.make({}, {'a':1})
    p=Certificate.make(q.end, {'a':1,'b':1})
    combined=Certificate.make(q.base,p.end)
    assert q.charge<=combined.charge<p.charge
    j=Journal(combined.charge);j.cache(q);old=j.capture();j.cache(p)
    assert j.capture()==(combined,) and old==(q,) and j.stats['oversized_p_saved']==1
    checks=1
    # If the combined entry grows beyond the budget, leave the retained tail.
    q=Certificate.make({}, {'a':127});p=Certificate.make(q.end,{'a':128})
    j=Journal(q.charge);j.cache(q);j.cache(p)
    assert j.capture()==(q,);checks+=1
    # Each of the six field families blocks coalescing, independently.
    values={'Header':{'m':{'id':'m'}},'Hint':{'m':'a'},'Ack':['m'],'Del':['m'],
            'SetMax':{'c':{'a':1}},'CancelMax':{'c':{'a':1}}}
    for name,value in values.items():
        f=empty_fields();f[name]=value
        q=Certificate.make({}, {'a':1},f);p=Certificate.make(q.end,{'a':2})
        j=Journal(10000);j.cache(q);j.cache(p)
        assert len(j.entries)==2 and j.stats['combined']==0;checks+=1
    # Comparable but unequal contexts must not be treated as adjacent.
    q=Certificate.make({}, {'a':1});p=Certificate.make({}, {'b':1})
    j=Journal(10000);j.cache(q);j.cache(p)
    assert len(j.entries)==2 and j.stats['nonadjacent_barrier']==1;checks+=1
    # Budget zero, exact fit, FIFO eviction and duplicate empty certificates.
    for budget in [0,q.charge-1,q.charge,q.charge+p.charge]:
        j=Journal(budget);j.cache(q);j.cache(p);j.check();checks+=1
    j=Journal(q.charge);j.cache(q);j.cache(Certificate.make(q.end,q.end))
    assert j.capture()==(q,);checks+=1
    return dict(result='PASS',checks=checks,envelope_bytes=6)

def reachable_core(n,r):
    core=fixture(n,replicas=r)
    counts={origin:0 for origin in core['V']}
    for entry in core['Msg'].values():
        counts[entry['hint']]+=1
        entry['ack']=entry['header']['sender']!='account-A'
    # All origin admission cuts are joined, then origin zero opens/closes both
    # conversations. The requester and other peers incorporate this shared cut.
    counts[next(iter(counts))]+=4
    core['V']=counts
    return core

def workload(n,r,limit,mode,cycles=256):
    core=reachable_core(n,r);base=vector(core['V']);origins=list(core['V'])
    origin,remote=origins[:2];remote_v=base
    old,new=Journal(limit,False),Journal(limit,True)
    active=None;remote_active=None;logical=0;empty=0;nonempty=0;remote_count=0
    c1,c2=list(core['Config']['conversations'])
    def accept(fields):
        nonlocal logical,empty,nonempty
        b=vector(core['V']);core['V'][origin]+=1
        cert=Certificate.make(b,core['V'],fields)
        for journal in (old,new):journal.cache(cert)
        logical+=1
        if cert.fields==EMPTY:empty+=1
        else:nonempty+=1
    def reminder_pair():
        assert all(core['SetMax'].get(c2,{}).get(o,0)<=core['CancelMax'].get(c2,{}).get(o,0) for o in origins)
        nset=core['V'][origin]+1
        f=empty_fields();f['SetMax']={c2:{origin:nset}}
        accept(f);core['SetMax'].setdefault(c2,{})[origin]=nset
        f=empty_fields();f['CancelMax']={c2:{origin:nset}}
        accept(f);core['CancelMax'].setdefault(c2,{})[origin]=nset
    for step in range(cycles):
        if mode=='all_nonempty':
            reminder_pair()
        elif mode=='duplicate_admissions':
            # Same complete, consistent, already-pinned records and minimum hint.
            selected=[e for e in core['Msg'].values() if e['hint']==origin][:2] if step==0 else selected
            assert len(selected)==2 and all(e['ack'] or e['header']['sender']=='account-A' for e in selected)
            accept(empty_fields());accept(empty_fields())
        else:
            assert active is None
            active=c1;accept(empty_fields()) # all known incoming already acked
            assert active==c1
            active=None;accept(empty_fields())
            if 'mixed_reminders' in mode and (step+1)%32==0:reminder_pair()
            if 'remote' in mode and (step+1)%32==0:
                b=remote_v;d=dict(b);d[remote]+=1;remote_v=vector(d)
                remote_active=c1 if remote_active is None else None
                cert=Certificate.make(b,remote_v)
                core['V']=dict(vmax(vector(core['V']),remote_v))
                for journal in (old,new):journal.cache(cert)
                logical+=1;empty+=1;remote_count+=1
    results=[]
    cp_bytes=None
    for journal in (old,new):
        reply,stats=plan(journal.capture(),base,vector(core['V']))
        if reply is None:
            if cp_bytes is None:cp_bytes=len(encode(pack_reply(checkpoint(core),dict(base))))
            size=cp_bytes;kind='CHECKPOINT'
        else:
            assert covers(vector(reply['Patch']['endVector']),vector(core['V']))
            wire=pack_reply(reply,dict(base));raw=encode(wire)
            assert unpack_reply(decode(raw),dict(base))==reply
            size=len(raw);kind='PATCH'
            # New nonempty fields must include the current causal reminder maxima.
            for name in ('SetMax','CancelMax'):
                for c,origins_map in core[name].items():
                    for o,v in origins_map.items():
                        assert reply['Patch']['Fields'][name].get(c,{}).get(o,0)==v
        results.append(dict(reply=kind,response_metadata_bytes=size,
                            retained_entries=len(journal.entries),journal_bytes=journal.charged,
                            policy_counts=journal.stats,planner=stats))
    return dict(n=n,historical_origins=r,available_source_devices=1,requester='returning initialized peer',
                workload=mode,cycles=cycles,accepted_effects=logical,empty_effects=empty,
                nonempty_effects=nonempty,remote_effects=remote_count,journal_limit=limit,
                journal_envelope_bytes=6,request_metadata_bytes=len(encode(['SYNC',dict(base),False])),
                payload_bytes=0,protocol_bytes='excluded; unchanged framing/retry/service rules',
                before=results[0],after=results[1])

def main():
    p=argparse.ArgumentParser();p.add_argument('--label',default='aud001_journal_01')
    p.add_argument('--cases',type=int,default=2000);p.add_argument('--seed',type=int,default=20261205)
    args=p.parse_args();out=ROOT/'results'/(args.label+'.json')
    if out.exists():raise SystemExit('Use a fresh label')
    data=dict(command=[sys.executable,'-B',str(Path(__file__).resolve()),*sys.argv[1:]],
              inputs_sha256={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in
                ['verify_journal.py','journal_coalescing.py','optimization_kernels.py','optimization_checks.py']},
              status='running',cost_kind='exact encoded bytes and journal/planner executions; no latency measurement')
    out.write_text(json.dumps(data,indent=2),encoding='utf-8')
    data['boundaries']=boundaries()
    data['generated']=generated_checks(args.seed,args.cases)
    print(json.dumps(data['generated']),flush=True)
    profiles=[(10000,4,65536,'read_cycles'),(100000,4,65536,'read_cycles'),
              (100000,128,1048576,'read_cycles'),(100000,4,65536,'duplicate_admissions'),
              (100000,4,65536,'mixed_reminders'),(10000,4,65536,'remote_empty'),
              (10000,4,65536,'mixed_reminders_remote'),(10000,4,65536,'all_nonempty')]
    data['workloads']=[]
    for values in profiles:
        row=workload(*values);data['workloads'].append(row)
        print(json.dumps(row),flush=True)
    data.update(status='finished',result='PASS')
    out.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')

if __name__=='__main__':main()
