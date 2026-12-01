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
            'queries':cost.query_benchmarks(),'mutations':rows,'seconds':time.monotonic()-start,
            'sha256':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in inputs}}
    output.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps({'saved':str(output),'query_cases':len(result['queries']),'mutation_cases':len(rows),'seconds':result['seconds']}))

if __name__=='__main__':main()
