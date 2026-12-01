"""Supplementary executable checks of D-04's immutable AVL primitives.

This is not a replacement for the TLA+ models or an application implementation.
Each DFS branch is a separate execution; old roots remain immutable within it.
"""
from pathlib import Path
import hashlib,itertools,json,random,time
HERE=Path(__file__).resolve().parent

class Tree:
    def __init__(self,other=None,bad=False):
        self.nodes={} if other is None else other.nodes.copy()
        self.seq=0 if other is None else other.seq
        self.bad=bad if other is None else other.bad
    def h(self,t): return 0 if t is None else self.nodes[t][3]
    def make(self,m,left,right):
        if left is None and right is None: key=("leaf",m)
        else:
            self.seq+=1
            key=("node",self.seq)
        value=(m,left,right,1+max(self.h(left),self.h(right)))
        if key in self.nodes: assert self.nodes[key]==value
        else: self.nodes[key]=value
        return key
    def balance(self,m,left,right):
        if self.h(left)>self.h(right)+1:
            x=self.nodes[left]
            if self.h(x[1])>=self.h(x[2]):
                if self.bad: return self.make(x[0],x[1],None)
                return self.make(x[0],x[1],self.make(m,x[2],right))
            z=self.nodes[x[2]]
            return self.make(z[0],self.make(x[0],x[1],z[1]),self.make(m,z[2],right))
        if self.h(right)>self.h(left)+1:
            x=self.nodes[right]
            if self.h(x[2])>=self.h(x[1]):
                return self.make(x[0],self.make(m,left,x[1]),x[2])
            z=self.nodes[x[1]]
            return self.make(z[0],self.make(m,left,z[1]),self.make(x[0],z[2],x[2]))
        return self.make(m,left,right)
    def insert(self,t,m):
        if t is None: return self.make(m,None,None)
        x=self.nodes[t]
        if m==x[0]: return t
        if m<x[0]:
            child=self.insert(x[1],m)
            return t if child==x[1] else self.balance(x[0],child,x[2])
        child=self.insert(x[2],m)
        return t if child==x[2] else self.balance(x[0],x[1],child)
    def minimum(self,t):
        while self.nodes[t][1] is not None: t=self.nodes[t][1]
        return self.nodes[t][0]
    def erase(self,t,m):
        if t is None: return None
        x=self.nodes[t]
        if m<x[0]:
            child=self.erase(x[1],m)
            return t if child==x[1] else self.balance(x[0],child,x[2])
        if m>x[0]:
            child=self.erase(x[2],m)
            return t if child==x[2] else self.balance(x[0],x[1],child)
        if x[1] is None: return x[2]
        if x[2] is None: return x[1]
        successor=self.minimum(x[2])
        return self.balance(successor,x[1],self.erase(x[2],successor))
    def inspect(self,t):
        if t is None: return (),0
        m,left,right,height=self.nodes[t]
        lv,lh=self.inspect(left)
        rv,rh=self.inspect(right)
        assert not lv or lv[-1]<m
        assert not rv or m<rv[0]
        assert abs(lh-rh)<=1
        assert height==1+max(lh,rh)
        return lv+(m,)+rv,height

def exhaustive(depth=6):
    transitions=0
    states=0
    def walk(tree,root,expected,snapshots,remaining):
        nonlocal transitions,states
        states+=1
        assert tree.inspect(root)[0]==tuple(sorted(expected))
        for old,values in snapshots: assert tree.inspect(old)[0]==values
        if remaining==0:return
        snapshots=snapshots+[(root,tuple(sorted(expected)))]
        for op,m in itertools.product(("insert","erase"),range(1,5)):
            child=Tree(tree)
            newroot=getattr(child,op)(root,m)
            target=expected|{m} if op=="insert" else expected-{m}
            if target==expected: assert newroot==root
            for key,value in tree.nodes.items(): assert child.nodes[key]==value
            transitions+=1
            walk(child,newroot,target,snapshots,remaining-1)
    walk(Tree(),None,set(),[],depth)
    return {"keys":[1,2,3,4],"depth":depth,"execution_prefixes":states,"transitions":transitions,
            "method":"exhaustive enumeration of all insertion/erasure words to the stated length"}

def randomized():
    transitions=0
    for seed in range(20261201,20261265):
        rng=random.Random(seed)
        tree,root,expected,snapshots=Tree(),None,set(),[]
        for step in range(300):
            m=rng.randrange(1,65)
            op=rng.choice(("insert","erase"))
            root=getattr(tree,op)(root,m)
            expected=expected|{m} if op=="insert" else expected-{m}
            assert tree.inspect(root)[0]==tuple(sorted(expected))
            for old,values in snapshots: assert tree.inspect(old)[0]==values
            if step%25==0:snapshots.append((root,tuple(sorted(expected))))
            transitions+=1
    return {"seeds":[20261201,20261264],"traces":64,"steps_per_trace":300,
            "key_universe":64,"transitions":transitions,"method":"seeded random testing"}

def negative():
    tree,root=Tree(bad=True),None
    try:
        for m in [3,2,1]: root=tree.insert(root,m)
        assert tree.inspect(root)[0]==(1,2,3)
    except AssertionError:
        return {"detected":True,"history":["insert 3","insert 2","insert 1"],
                "fault":"drop the old root's right result during a single right rotation"}
    raise AssertionError("AVL negative control escaped detection")

if __name__=="__main__":
    started=time.monotonic()
    result={"exhaustive":exhaustive(),"randomized":randomized(),"negative_control":negative()}
    result["seconds"]=round(time.monotonic()-started,3)
    result["sha256"]={str(path):hashlib.sha256(path.read_bytes()).hexdigest() for path in
       [Path(__file__).resolve(),HERE.parent/"stage_2"/"pseudocode.md"]}
    result["result"]="pass"
    (HERE/"raw"/"avl_checks.result.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    print(json.dumps(result,indent=2))
