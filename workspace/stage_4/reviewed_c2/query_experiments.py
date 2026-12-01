"""Measure reminder query/mutation kernels after the TLC suites finish."""
from pathlib import Path
import hashlib,json,platform,sys,time
import cost_experiments as cost
HERE=Path(__file__).resolve().parent

def mutations(n,cached,pairs=1000):
    sm=[0]*n;cm=[0]*n;live=0;v=[0]*n
    for _ in range(pairs):
        seq=v[0]+1
        if cached:
            before=int(sm[0]>cm[0]);after=int(seq>cm[0]);live+=after-before
        sm[0]=seq;v[0]=seq
        context=v.copy()
        for i in range(n):
            new=max(cm[i],context[i])
            if cached:live+=int(sm[i]>new)-int(sm[i]>cm[i])
            cm[i]=new
        v[0]+=1
    assert live==0
    return tuple(sm),tuple(cm),tuple(v)

def query_cases():
    rows=[]
    for n,k in [(2,100),(8,1000),(32,1000),(128,1000),(128,10000)]:
        for mode in ('inactive','early','last'):
            sm=[[0]*n for _ in range(k)];cm=[[0]*n for _ in range(k)]
            for c in range(k):
                # A reachable single-origin prefix: one distinct setting dot
                # per conversation, then all effects incorporated while closed.
                if mode!='inactive':sm[c][0 if mode=='early' else n-1]=c+1
            live=[sum(a>b for a,b in zip(s,t)) for s,t in zip(sm,cm)]
            def baseline():return [(c,0,any(sm[c][i]>cm[c][i] for i in range(n))) for c in range(k)]
            def optimized():return [(c,0,live[c]>0) for c in range(k)]
            assert baseline()==optimized()
            b=cost.timed(baseline);o=cost.timed(optimized)
            rows.append({'N':n,'K':k,'state':mode,'baseline':b,'optimized':o,
                         'median_ratio':b['median_ns']/max(1,o['median_ns'])})
    return rows

def main():
    running=list((HERE.parent/'stage_3'/'raw').glob('*.running.json'))
    assert not running, 'Run timing experiments after TLC completes.'
    name=sys.argv[1] if len(sys.argv)>1 else 'queries_v1'
    output=HERE/'raw'/(name+'.json');assert not output.exists()
    start=time.monotonic()
    rows=[]
    for n in (2,8,32,128):
        assert mutations(n,False)==mutations(n,True)
        b=cost.timed(lambda:mutations(n,False));o=cost.timed(lambda:mutations(n,True))
        rows.append({'N':n,'valid_set_clear_pairs':1000,'baseline':b,'optimized':o,
                     'optimized_to_baseline_ratio':o['median_ns']/b['median_ns']})
    inputs=[Path(__file__),HERE/'cost_experiments.py',HERE.parent/'stage_2'/'pseudocode.md']
    result={'method':'Five measured samples after one warm-up; no running recorded TLC process.',
            'environment':{'python':sys.version,'executable':sys.executable,'platform':platform.platform()},
            'command':[sys.executable,str(Path(__file__).resolve()),*sys.argv[1:]],
            'state_construction':'Empty state or a single-origin prefix with distinct setting sequence c+1 per conversation.',
            'queries':query_cases(),'mutations':rows,'seconds':time.monotonic()-start,
            'sha256':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}}
    output.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps({'saved':str(output),'query_cases':len(result['queries']),'mutation_cases':len(rows),'seconds':result['seconds']}))

if __name__=='__main__':main()
