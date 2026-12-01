"""Exact target-cache component oracle tests and isolated microbenchmarks; not a network implementation."""
import argparse, hashlib, json, pathlib, platform, random, statistics, sys, time
ROOT=pathlib.Path(__file__).resolve().parent

class Replica:
    def __init__(self, optimized, registry):
        self.optimized=optimized; self.reg=registry
        self.b=set(); self.d=set(); self.h=set(); self.active=None
        self.v={0:set(),1:set()}; self.inc={0:set(),1:set()}
        self.versions={(c,k):0 for c in (0,1) for k in ('open','clear')}
        self.last={x:('empty',) for x in self.versions}; self.gens=dict(self.versions)
        self.targets={}; self.covered={('empty',)}; self.clock=0
        self.capture_visits=0; self.ack_visits=0; self.hits=0
    def resolve(self,ref):
        if ref[0]=='empty': return ()
        if ref[0]=='one': return (ref[1],)
        return self.targets[ref]
    def capture(self,c,k):
        self.clock+=1; slot=(c,k)
        if self.optimized and self.gens[slot]==self.versions[slot]:
            self.hits+=1; return self.last[slot]
        ids=self.inc[c] if k=='open' else self.v[c]
        T=tuple(sorted(ids)); self.capture_visits+=len(T)
        old=self.last[slot]
        if T==self.resolve(old): ref=old
        elif not T: ref=('empty',)
        elif len(T)==1: ref=('one',T[0])
        else:
            ref=('blob','local',self.clock); self.targets[ref]=T
        self.last[slot]=ref; self.gens[slot]=self.versions[slot]
        return ref
    def ack(self,ref):
        if self.optimized and ref in self.covered: return
        for mid in self.resolve(ref):
            self.ack_visits+=1; self.h.add(mid)
        if self.optimized: self.covered.add(ref)
    def admit(self,m):
        if m not in self.b:
            self.b.add(m); c,inc=self.reg[m]
            if m not in self.d:
                self.v[c].add(m); self.versions[c,'clear']+=1
                if inc:
                    self.inc[c].add(m); self.versions[c,'open']+=1
                    if self.active==c and m not in self.h: self.ack(('one',m))
    def delete(self,m):
        c,inc=self.reg[m]
        if m in self.v[c]:
            self.v[c].remove(m); self.versions[c,'clear']+=1
            if inc:
                self.inc[c].remove(m); self.versions[c,'open']+=1
        self.d.add(m)
    def open(self,c):
        T=tuple(sorted(self.inc[c])); ref=self.capture(c,'open')
        assert self.resolve(ref)==T
        self.active=c; self.ack(ref)
        return T
    def clear(self,c):
        T=tuple(sorted(self.v[c])); ref=self.capture(c,'clear')
        assert self.resolve(ref)==T
        for m in self.resolve(ref): self.delete(m)
        return T
    def remote_ack(self,T,token):
        ref=('blob','remote',token)
        self.targets[ref]=tuple(sorted(T)); self.ack(ref)
    def check(self):
        for c in (0,1):
            visible={m for m in self.b-self.d if self.reg[m][0]==c}
            assert self.v[c]==visible
            assert self.inc[c]=={m for m in visible if self.reg[m][1]}
            if self.active==c: assert self.inc[c] <= self.h
        if self.optimized:
            assert all(set(self.resolve(ref))<=self.h for ref in self.covered)
            for (c,k),gen in self.gens.items():
                if gen==self.versions[c,k]:
                    assert set(self.resolve(self.last[c,k]))==(self.inc[c] if k=='open' else self.v[c])
    def observation(self):
        return (self.b,self.d,self.h,self.active,self.v,self.inc)

def tests():
    reg={m:(m%2,m%3!=0) for m in range(96)}
    count=0
    for seed in range(12):
        rng=random.Random(4100+seed); pair=[Replica(False,reg),Replica(True,reg)]
        for step in range(2000):
            op=rng.choice(['admit','open','close','delete','clear','ack','replay'])
            m=rng.randrange(96); c=rng.randrange(2)
            T={i for i in pair[0].b if reg[i][1] and rng.randrange(5)==0}
            results=[]
            for p in pair:
                result=None
                if op in ('admit','replay'): p.admit(m)
                elif op=='open': result=p.open(c)
                elif op=='close': p.active=None
                elif op=='delete' and m in p.v[reg[m][0]]: p.delete(m)
                elif op=='clear': result=p.clear(c)
                elif op=='ack': p.remote_ack(T,step)
                p.check(); results.append(result)
            assert pair[0].observation()==pair[1].observation() and results[0]==results[1]
            count+=1
    # Deliberately stale local generation must be caught by the independent snapshot oracle.
    broken=Replica(True,{1:(0,True)})
    broken.admit(1); broken.versions[0,'open']=0
    try: broken.open(0)
    except AssertionError: detected=True
    else: raise AssertionError('stale-generation negative control was not detected')
    return dict(seed_start=4100,seeds=12,steps_per_seed=2000,compared_transitions=count,
                stale_generation_control_detected=detected)

def benchmark():
    rows=[]
    for n in (128,1024,4096):
        reg={m:(0,True) for m in range(n)}
        for q in (1,16,128):
            samples={False:[],True:[]}; details={}
            for repeat in range(5):
                for opt in (False,True):
                    p=Replica(opt,reg)
                    for m in reg: p.admit(m)
                    start=time.perf_counter_ns()
                    # Timing excludes setup and oracle/assertion traversal; same component primitives.
                    for _ in range(q):
                        ref=p.capture(0,'open'); p.ack(ref)
                    samples[opt].append(time.perf_counter_ns()-start)
                    p.check()
                    details[opt]=dict(capture_member_visits=p.capture_visits,
                                      ack_member_visits=p.ack_visits,
                                      target_blobs=len(p.targets),covered_entries=len(p.covered))
            rows.append(dict(messages=n,opens=q,baseline_ns=samples[False],optimized_ns=samples[True],
                             baseline_median_ns=statistics.median(samples[False]),
                             optimized_median_ns=statistics.median(samples[True]),
                             baseline=details[False],optimized=details[True]))
    return rows

def accounting():
    # Explicit illustrative binary profile; counts, not observed network throughput.
    rows=[]
    for m in (128,1024,4096):
        N=3; q=128; payload_size=1024; ident=16; event=64+8*N; frame=48; chunk=4096
        # One initial dissemination, then q repeated OPENs; one initial target blob.
        record_bytes=(N-1)*m*payload_size
        metadata=(N-1)*((m+q)*event + m*ident)
        # One snapshot after initial admissions and after every subsequent open.
        fixed=2*2*N*8+N*8
        snapshot_initial=m*(payload_size+ident)+fixed
        snapshot_read=m*(payload_size+2*ident)+fixed
        snapshots=(N-1)*(snapshot_initial+q*snapshot_read)
        # Per-object framing approximation: one chunk per message/header; split one target blob.
        chunks=(N-1)*(m+(m+q)+(m*ident+chunk-1)//chunk)
        controls=(N-1)*((m+q)+m+1) # APPLIED per event; NEED per absent record/target
        protocol=(2*chunks+controls)*frame # data header plus chunk ACK, then controls
        rows.append(dict(messages=m,replicas=N,repeated_opens=q,record_bytes=record_bytes,
                         delta_metadata_bytes=metadata,delta_protocol_profile_bytes=protocol,
                         delta_total_useful_profile_bytes=record_bytes+metadata+protocol,
                         snapshot_logical_bytes=snapshots,profile_event_bytes=event,
                         arbitrary_retransmissions='add measured X_b; no finite universal bound'))
    return rows

if __name__=='__main__':
    start=time.monotonic()
    result=dict(environment=dict(python=sys.version,platform=platform.platform(),processor=platform.processor()),
                tests=tests(),microbenchmarks=benchmark(),theoretical_accounting=accounting())
    result['elapsed_seconds']=time.monotonic()-start
    result['source_sha256']=hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest()
    (ROOT/'experiment_results.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps({'tests':result['tests'],'elapsed_seconds':result['elapsed_seconds'],
                      'largest_case':result['microbenchmarks'][-1]},indent=2))
