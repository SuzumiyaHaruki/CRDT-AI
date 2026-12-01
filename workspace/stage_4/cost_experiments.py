"""Reproducible serialized-cost experiments and reminder microbenchmarks.

This is a finite reference/cost simulator, not a production transport benchmark.
All candidates consume the same valid source history; peers remain closed.
"""
from pathlib import Path
import argparse, hashlib, importlib.util, json, math, os, platform, statistics, sys, time
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('avl',HERE.parent/'stage_3'/'avl_checks.py')
avl=importlib.util.module_from_spec(spec);spec.loader.exec_module(avl)

def uint(n):
    assert n>=0
    out=bytearray()
    while n>=128:out.append((n&127)|128);n>>=7
    out.append(n);return bytes(out)

def enc(value):
    """Injective tagged/length-delimited encoding; unsigned base-128 integers."""
    if value is None:return b'0'
    if isinstance(value,bool):return b'T' if value else b'F'
    if isinstance(value,int):return b'I'+uint(value)
    if isinstance(value,str):
        value=value.encode('utf-8');return b'S'+uint(len(value))+value
    if isinstance(value,bytes):return b'B'+uint(len(value))+value
    if isinstance(value,(tuple,list)):
        return b'L'+uint(len(value))+b''.join(enc(x) for x in value)
    raise TypeError(type(value))

class Traffic:
    def __init__(self,loss=False):
        self.wire=0;self.record=0;self.packets=0;self.objects=0;self.loss=loss
    def packet(self,value,record=0):
        self.wire+=24+len(enc(value));self.record+=record;self.packets+=1
    def transfer(self,ticket,objects):
        self.packet(('OFFER',ticket))
        for key,content,payload in objects:
            blob=enc((key,content));total=max(1,math.ceil(len(blob)/4096))
            self.objects+=1
            remaining=payload
            for index in range(total):
                body=blob[index*4096:(index+1)*4096]
                # Record bytes are charged once per object, then once again when
                # all first DATA attempts are intentionally lost in loss mode.
                part=min(remaining,len(body));remaining-=part
                for attempt in range(2 if self.loss else 1):
                    self.packet(('GET',ticket,key,index))
                    self.packet(('DATA',ticket,key,index,total,body),part)
            assert remaining==0
        self.packet(('APPLIED',ticket))
        if self.loss: # first receipt lost; duplicate offer regenerates it
            self.packet(('OFFER',ticket));self.packet(('APPLIED',ticket))
    def summary(self):
        return {'wire_bytes':self.wire,'record_bytes':self.record,
                'metadata_and_protocol_bytes':self.wire-self.record,
                'packets':self.packets,'objects':self.objects}

class Source:
    def __init__(self,n=3,k=2,bulk_reset=False):
        self.n=n;self.k=k;self.records={};self.ack=set();self.deleted=set()
        self.active=None;self.sets=[0]*k;self.cancels=[0]*k
        self.tree=avl.Tree();self.vis=[None]*k;self.inc=[None]*k;self.events=[]
        self.node_bytes={};self.leaves=frozenset()
        self.bulk_reset=bulk_reset;self.clear_allocations=0
    def nodes(self,roots):
        seen=set();todo=list(roots)
        while todo:
            t=todo.pop()
            if t is None or t in seen:continue
            seen.add(t);x=self.tree.nodes[t];todo.extend(x[1:3])
        return seen
    def refresh_leaves(self):
        self.leaves=frozenset(t for t in self.nodes(self.vis+self.inc) if t[0]=='leaf')
    def ids(self,c,incoming=False):
        return tuple(sorted(m for m,r in self.records.items()
                            if r[1]==c and m not in self.deleted and (not incoming or r[2]==1)))
    def emit(self,kind,c,m=None,root=None,target=()):
        n=len(self.events)+1
        e={'n':n,'kind':kind,'c':c,'m':m,'root':root,'target':tuple(target),
           'ctx':(n-1,)+(0,)*(self.n-1),'leaves':self.leaves}
        self.events.append(e);return e
    def admit(self,m,c=0,size=1024,incoming=True):
        if m not in self.records:
            self.records[m]=(m,c,1 if incoming else 0,10_000_000-m,b'x'*size)
            self.vis[c]=self.tree.insert(self.vis[c],m)
            if incoming:self.inc[c]=self.tree.insert(self.inc[c],m)
            self.refresh_leaves();new=True
        else:new=False;c=self.records[m][1]
        self.emit('ADMIT',c,m=m)
        if new and incoming and self.active==c:
            self.ack.add(m);self.emit('ACK_AUTO',c,root=self.tree.make(m,None,None),target=(m,))
    def open(self,c=0):
        target=self.ids(c,True);self.active=c;self.ack.update(target)
        self.emit('ACK_OPEN',c,root=self.inc[c],target=target)
    def close(self,c=0):
        assert self.active==c;self.active=None;self.emit('CLOSE',c)
    def clear(self,c=0):
        target=self.ids(c);root=self.vis[c]
        before=len(self.tree.nodes)
        for m in target:
            self.deleted.add(m)
            if not self.bulk_reset:
                self.vis[c]=self.tree.erase(self.vis[c],m)
                if self.records[m][2]:self.inc[c]=self.tree.erase(self.inc[c],m)
        if self.bulk_reset:self.vis[c]=self.inc[c]=None
        self.clear_allocations+=len(self.tree.nodes)-before
        self.refresh_leaves();self.emit('DELETE_ALL',c,root=root,target=target)
    def toggle(self,c=1):
        if self.sets[c]>self.cancels[c]:
            self.cancels[c]=len(self.events);self.emit('CLEAR_REMINDER',c)
        else:
            self.sets[c]=len(self.events)+1;self.emit('SET_REMINDER',c)
    def state(self):
        return (frozenset(self.records),frozenset(self.ack),frozenset(self.deleted),
                tuple(s>c for s,c in zip(self.sets,self.cancels)))
    def snapshot(self):
        headers=tuple((r[:4],m in self.ack,m in self.deleted) for m,r in sorted(self.records.items()))
        records=tuple(r for m,r in sorted(self.records.items()) if m not in self.deleted)
        sm=tuple((s,)+(0,)*(self.n-1) for s in self.sets)
        cm=tuple((s,)+(0,)*(self.n-1) for s in self.cancels)
        return (headers,records,(len(self.events),)+(0,)*(self.n-1),sm,cm),sum(len(enc(r)) for r in records)
    def node(self,t):return self.tree.nodes[t]
    def wire_key(self,t):
        if t is None:return None
        return ('LEAF',t[1]) if t[0]=='leaf' else ('NODE',0,t[1])
    def wire_node(self,t):
        m,left,right,height=self.node(t)
        return (m,self.wire_key(left),self.wire_key(right),height)
    def node_size(self,t):
        if t not in self.node_bytes:self.node_bytes[t]=len(enc((self.wire_key(t),self.wire_node(t))))
        return self.node_bytes[t]

class Candidate:
    def __init__(self,source,mode,loss=False):
        self.s=source;self.mode=mode;self.traffic=Traffic(loss)
        self.peers=[{'seq':0,'a':set(),'h':set(),'d':set(),'rem':[False]*source.k,
                     'cache':set(),'covered':set(),'keep':{},'local':set()} for _ in range(source.n-1)]
        self.stable=0;self.certs=0;self.gc=set();self.all_admitted=set();self.target_visits=0
        self.snapshot_inspected=0;self.cert_headers=0;self.validations=0
    def header(self,e):
        if e['kind']=='ADMIT':arg=(e['m'],self.s.records[e['m']][:4])
        elif e['kind'] in ('ACK_OPEN','ACK_AUTO','DELETE_ALL'):
            arg=e['target'] if self.mode=='B' else self.s.wire_key(e['root'])
        else:arg=None
        return ((0,e['n']),e['ctx'],e['kind'],e['c'],arg)
    def fetch_tree(self,p,root,objs):
        if root is None or root in p['cache']:return
        if root not in p['local']:objs.append((self.s.wire_key(root),self.s.wire_node(root),0))
        p['cache'].add(root)
        self.fetch_tree(p,self.s.node(root)[1],objs);self.fetch_tree(p,self.s.node(root)[2],objs)
    def visit(self,p,root,kind):
        if root is None or (kind,root) in p['covered']:return
        self.target_visits+=1;x=self.s.node(root)
        self.visit(p,x[1],kind);self.visit(p,x[2],kind);p['covered'].add((kind,root))
    def collect(self,p):
        retained=self.s.nodes(p['keep'].values()) | p['local']
        p['cache'].intersection_update(retained)
        p['covered']={x for x in p['covered'] if x[1] in retained}
    def sync(self,which=None):
        which=range(len(self.peers)) if which is None else which
        if self.mode=='A':
            snap,payload=self.s.snapshot()
            for i in which:
                p=self.peers[i]
                if p['seq']==len(self.s.events):continue
                self.traffic.transfer(('SNAP',0,i,len(self.s.events)),[(('SNAPSHOT',len(self.s.events)),snap,payload)])
                p['a']=set(self.s.records);p['h']=set(self.s.ack);p['d']=set(self.s.deleted)
                p['rem']=[s>c for s,c in zip(self.s.sets,self.s.cancels)];p['seq']=len(self.s.events)
                self.snapshot_inspected+=len(self.s.records)+2*self.s.k*self.s.n
        else:
            for i in which:
                p=self.peers[i]
                for e in self.s.events[p['seq']:]:
                    assert e['n']==p['seq']+1
                    objs=[(('EVENT',0,e['n']),self.header(e),0)]
                    kind=e['kind'];m=e['m'];target=e['target']
                    if kind=='ADMIT' and m not in p['a'] and m not in p['d']:
                        r=self.s.records[m];objs.append((('MESSAGE',m),r,len(enc(r))))
                    if kind in ('ACK_OPEN','ACK_AUTO','DELETE_ALL'):
                        if self.mode.startswith('C'):
                            self.fetch_tree(p,e['root'],objs);self.visit(p,e['root'],'ACK' if kind.startswith('ACK') else 'DELETE')
                            p['keep'][(kind,e['c'])]=e['root']
                        else:self.target_visits+=len(target)
                    self.traffic.transfer(('UPDATE',0,i,e['n']),objs)
                    if kind=='ADMIT':p['a'].add(m)
                    if kind.startswith('ACK'):p['h'].update(target)
                    if kind=='DELETE_ALL':p['d'].update(target)
                    if kind=='SET_REMINDER':p['rem'][e['c']]=True
                    if kind=='CLEAR_REMINDER':p['rem'][e['c']]=False
                    p['seq']=e['n'];p['local']=set(e['leaves'])
                    if self.mode.startswith('C'):self.collect(p)
            stable=min(p['seq'] for p in self.peers)
            for e in self.s.events[self.stable:stable]:
                if e['kind']=='ADMIT':self.all_admitted.add(e['m'])
                if e['kind']!='DELETE_ALL':continue
                if self.mode in ('C1','C2','C3') and not e['target']:continue
                self.certs+=1;self.cert_headers+=1
                for i,p in enumerate(self.peers):
                    arg=e['target'] if self.mode=='B' else self.s.wire_key(e['root'])
                    q=(0,self.certs,e['n'],e['c'],arg)
                    objs=[(('CERT',0,self.certs),q,0)]
                    if self.mode.startswith('C'):
                        self.fetch_tree(p,e['root'],objs);self.visit(p,e['root'],'GC')
                        if self.mode=='C0':p['keep'][('GC',e['c'])]=e['root']
                    self.traffic.transfer(('GC',0,i,self.certs),objs)
                    if self.mode.startswith('C'):self.collect(p)
                self.gc.update(e['target'])
            self.stable=stable
        for i in which:
            p=self.peers[i]
            assert (frozenset(p['a']),frozenset(p['h']),frozenset(p['d']),tuple(p['rem']))==self.s.state()
            assert all(m in p['a'] for m in p['h']|p['d'])
            self.validations+=1
    def storage(self):
        pending=self.s.events[min(p['seq'] for p in self.peers):]
        if self.mode=='A':
            snap,_=self.s.snapshot();return {'source_semantic_snapshot_bytes':len(enc(snap)),
                'pending_header_bytes':0,'retained_deleted_record_bytes':0,'source_target_bytes':0,'peer_target_bytes':0}
        roots=self.s.vis+self.s.inc+[e['root'] for e in pending]
        keep={}
        for e in self.s.events:
            if e['kind'] in ('ACK_OPEN','ACK_AUTO','DELETE_ALL'):keep[(e['kind'],e['c'])]=e['root']
        roots+=list(keep.values())
        if self.mode=='C0':
            gcroots={}
            for e in self.s.events[:self.stable]:
                if e['kind']=='DELETE_ALL':gcroots[e['c']]=e['root']
            roots+=list(gcroots.values())
        return {'pending_header_bytes':sum(len(enc((('EVENT',0,e['n']),self.header(e)))) for e in pending),
                'retained_deleted_record_bytes':sum(len(enc(r)) for m,r in self.s.records.items()
                    if m in self.s.deleted-self.gc and not (self.mode in ('C2','C3') and m in self.all_admitted)),
                'source_target_bytes':sum(self.s.node_size(t) for t in self.s.nodes(roots)) if self.mode.startswith('C') else 0,
                'peer_target_bytes':sum(sum(self.s.node_size(t) for t in p['cache']) for p in self.peers) if self.mode.startswith('C') else 0}
    def result(self):
        return {**self.traffic.summary(),**self.storage(),'target_node_or_id_visits':self.target_visits,
                'snapshot_components_inspected':self.snapshot_inspected,'certificates_emitted':self.cert_headers,
                'oracle_comparisons':self.validations,
                'source_clear_target_nodes_allocated':self.s.clear_allocations,
                'source_lifetime_target_nodes_allocated':len(self.s.tree.nodes)}

def experiment(name,m=128,q=0,size=1024,batch=1,n=3,loss=False,bulk_reset=False):
    s=Source(n,bulk_reset=bulk_reset)
    candidates=[Candidate(s,x,loss) for x in (('C3',) if bulk_reset else ('A','B','C0','C1','C2'))]
    def sync(which=None):
        for c in candidates:c.sync(which)
    def record(tag):return {c.mode:{**c.result(),'phase':tag} for c in candidates}
    for j in range(1,m+1):
        conv=0 if name in ('open','clear','clear_offline','delete_offline','clear_regrow','duplicates','offline','loss') else (j%2)
        s.admit(j,conv,size,incoming=(j%3!=0))
        if name=='growth' and j%batch==0:sync()
    sync()
    if name=='clear_offline':s.clear(0);sync()
    initial=record('initial');before=None
    for j in range(q):
        if name in ('open','loss'):s.open(0)
        elif name in ('clear','clear_offline'):s.clear(0)
        elif name=='clear_regrow':
            s.clear(0)
            for k in range(16):s.admit(m+j*16+k+1,0,size,incoming=(k%3!=0))
            s.open(0)
        elif name=='delete_offline':
            if j==0:s.clear(0)
            else:s.admit(1)
        elif name=='duplicates':s.admit(1)
        elif name=='offline':
            if j%3==0:s.open(0)
            elif j%3==1:s.toggle(1)
            else:s.admit(1)
        else:raise ValueError(name)
        if name in ('offline','clear_offline','delete_offline'):sync([0]) # peer 1 online, peer 2 disconnected
        else:sync()
    if name in ('offline','clear_offline','delete_offline'):before=record('before_reconnect');sync()
    final=record('final')
    for c in candidates:
        assert all(p['seq']==len(s.events) for p in c.peers)
    return {'workload':name,'messages':m,'extra_calls':q,'record_content_bytes':size,
            'batch':batch,'replicas':n,'conversations':2,'loss_first_data_and_receipt':loss,
            'logical_updates':len(s.events),'source_avl_nodes_allocated':len(s.tree.nodes),
            'semantic_history_sha256':hashlib.sha256(enc(tuple(
                (e['n'],e['kind'],e['c'],e['m'],e['target'],e['ctx']) for e in s.events))).hexdigest(),
            'initial':initial,'before_reconnect':before,'final':final}

def timed(fn,repeats=5):
    values=[];expected=fn()
    for _ in range(repeats):
        start=time.perf_counter_ns();value=fn();values.append(time.perf_counter_ns()-start)
        assert value==expected
    return {'median_ns':statistics.median(values),'samples_ns':values}

def query_benchmarks():
    rows=[]
    for n,k in [(2,100),(8,1000),(32,1000),(128,1000),(128,10000)]:
        for mode in ('inactive','early','last'):
            sm=[[0]*n for _ in range(k)];cm=[[0]*n for _ in range(k)]
            for c in range(k):
                if mode!='inactive':sm[c][0 if mode=='early' else n-1]=1
            live=[sum(a>b for a,b in zip(s,t)) for s,t in zip(sm,cm)]
            def baseline():return [(c,0,any(sm[c][i]>cm[c][i] for i in range(n))) for c in range(k)]
            def optimized():return [(c,0,live[c]>0) for c in range(k)]
            assert baseline()==optimized()
            b=timed(baseline);o=timed(optimized)
            rows.append({'N':n,'K':k,'state':mode,'baseline':b,'optimized':o,
                         'median_ratio':b['median_ns']/max(1,o['median_ns'])})
    return rows

def encoding_alternatives():
    rows=[]
    for n in (2,3,8,32,128):
        for pattern in ('own_only','two_known','dense'):
            ctx=[1000 if i==0 or pattern=='dense' or (pattern=='two_known' and i==1) else 0 for i in range(n)]
            sparse=tuple((i,x) for i,x in enumerate(ctx) if i!=0 and x)
            rows.append({'N':n,'pattern':pattern,'dense_bytes':len(enc(tuple(ctx))),
                         'sparse_bytes_with_implicit_own':len(enc(sparse)),
                         'adaptive_tag_plus_min_bytes':1+min(len(enc(tuple(ctx))),len(enc(sparse)))})
    return rows

def main():
    p=argparse.ArgumentParser();p.add_argument('--name',default='costs_v1');p.add_argument('--queries-only',action='store_true')
    args=p.parse_args();raw=HERE/'raw';raw.mkdir(exist_ok=True)
    output=raw/(args.name+'.json');assert not output.exists(),'Use a fresh experiment name.'
    started=time.monotonic()
    cases=[] if args.queries_only else [
        ('growth',128,0,256,1),('growth',512,0,1024,1),('growth',512,0,1024,32),
        ('growth',2048,0,1024,64),('open',256,100,256,1),('open',4096,100,256,1),
        ('clear',2048,500,256,1),('clear_offline',2048,100,256,1),('delete_offline',2048,2,16384,1),('duplicates',1,1000,4096,1),
        ('offline',512,2000,256,1),('loss',128,20,1024,1),('clear_regrow',256,32,64,1)]
    workloads=[]
    for name,m,q,size,batch in cases:
        row=experiment(name,m,q,size,batch,loss=name=='loss')
        revised=experiment(name,m,q,size,batch,loss=name=='loss',bulk_reset=True)
        assert row['semantic_history_sha256']==revised['semantic_history_sha256']
        for phase in ('initial','before_reconnect','final'):
            if row[phase] is not None:row[phase].update(revised[phase])
        row['C2_C3_same_semantic_history']=True
        workloads.append(row)
        print(json.dumps({'completed':name,'M':m,'q':q,'C0_wire':row['final']['C0']['wire_bytes'],
                          'C2_wire':row['final']['C2']['wire_bytes'],'C3_wire':row['final']['C3']['wire_bytes'],
                          'clear_nodes_C2':row['final']['C2']['source_clear_target_nodes_allocated'],
                          'clear_nodes_C3':row['final']['C3']['source_clear_target_nodes_allocated']}),flush=True)
    inputs=[Path(__file__),HERE.parent/'stage_3'/'avl_checks.py']+[HERE.parent/'stage_2'/x for x in ['candidate_designs.md','algorithm_specification.md','pseudocode.md']]
    result={'method':'Executed serialized-cost/reference experiments and Python query microbenchmarks; not production throughput.',
            'environment':{'python':sys.version,'executable':sys.executable,'platform':platform.platform(),
                           'processor':platform.processor(),'cpu_count':os.cpu_count()},
            'command':[sys.executable,str(Path(__file__).resolve()),*sys.argv[1:]],
            'wire_encoding':'injective typed tags, base-128 unsigned integers, lengths, 4096-byte chunks, 24-byte per-packet frame',
            'workloads':workloads,'queries':query_benchmarks(),'context_alternatives':encoding_alternatives(),
            'seconds':round(time.monotonic()-started,3),
            'sha256':{str(x):hashlib.sha256(x.read_bytes()).hexdigest() for x in inputs}}
    output.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps({'saved':str(output),'seconds':result['seconds'],'workloads':len(workloads),'query_cases':len(result['queries'])}),flush=True)

if __name__=='__main__':main()
