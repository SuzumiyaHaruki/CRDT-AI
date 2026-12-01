--------------------------- MODULE TargetCache ---------------------------
EXTENDS Naturals, FiniteSets
CONSTANTS Bound, Fault
C == {1,2}
M == {1,2,3}
K == {"open","clear"}
Conv(m) == IF m=3 THEN 2 ELSE 1
Incoming == {1,3}
VARIABLES v,d,h,iv,vv,last,gens,covered,steps,ok
vars == <<v,d,h,iv,vv,last,gens,covered,steps,ok>>
Target(c,k) == {m \in v : Conv(m)=c /\ (k="clear" \/ m \in Incoming)}
Gen(c,k) == IF k="open" THEN iv[c] ELSE vv[c]
Capture(c,k) == IF gens[c][k]=Gen(c,k) THEN last[c][k] ELSE Target(c,k)
Bump(g,T) == [c \in C |-> g[c]+Cardinality({m \in T : Conv(m)=c})]
Init == /\ v={} /\ d={} /\ h={} /\ covered={{}}
        /\ iv=[c \in C |-> 0] /\ vv=[c \in C |-> 0]
        /\ last=[c \in C |-> [k \in K |-> {}]]
        /\ gens=[c \in C |-> [k \in K |-> 0]] /\ steps=0 /\ ok=TRUE
Admit(m) ==
 LET T == {m} \ (v \cup d) IN
 /\ v'=v \cup T /\ vv'=Bump(vv,T)
 /\ iv'=IF Fault="StaleVersion" THEN iv ELSE Bump(iv,T \cap Incoming)
 /\ steps'=steps+1 /\ UNCHANGED <<d,h,last,gens,covered,ok>>
Delete(m) ==
 /\ m \in v /\ v'=v \ {m} /\ d'=d \cup {m}
 /\ vv'=Bump(vv,{m}) /\ iv'=Bump(iv,{m} \cap Incoming)
 /\ steps'=steps+1 /\ UNCHANGED <<h,last,gens,covered,ok>>
Op(c,k) ==
 LET T == Capture(c,k)
     H == IF k="open" /\ T \notin covered /\ Fault # "SkipUncovered" THEN h \cup T ELSE h
 IN /\ last'=[last EXCEPT ![c][k]=T]
    /\ gens'=[gens EXCEPT ![c][k]=Gen(c,k)]
    /\ h'=H /\ covered'=IF k="open" THEN covered \cup {T} ELSE covered
    /\ v'=IF k="clear" THEN v \ T ELSE v
    /\ d'=IF k="clear" THEN d \cup T ELSE d
    /\ iv'=IF k="clear" THEN Bump(iv,T \cap Incoming) ELSE iv
    /\ vv'=IF k="clear" THEN Bump(vv,T) ELSE vv
    /\ ok'=(ok /\ T=Target(c,k) /\ (k="open" => H=h \cup Target(c,k)))
    /\ steps'=steps+1
Remote(T) == /\ h'=h \cup T /\ covered'=covered \cup {T}
             /\ steps'=steps+1 /\ UNCHANGED <<v,d,iv,vv,last,gens,ok>>
Next == /\ steps < Bound
        /\ \/ \E m \in M : Admit(m) \/ Delete(m)
           \/ \E c \in C, k \in K : Op(c,k)
           \/ \E T \in SUBSET Incoming : Remote(T)
Spec == Init /\ [][Next]_vars
CacheCorrect == \A c \in C, k \in K : gens[c][k]=Gen(c,k) => last[c][k]=Target(c,k)
Certified == \A T \in covered : T \subseteq h
Refinement == ok /\ CacheCorrect /\ Certified
=============================================================================
