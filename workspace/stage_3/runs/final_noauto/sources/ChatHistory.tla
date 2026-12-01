--------------------------- MODULE ChatHistory ---------------------------
EXTENDS Naturals, FiniteSets, Sequences, TLC
CONSTANTS NR, NM, Budget, Fault, Track
R == 1..NR
C == 1..2
M == 1..NM
Conv(m) == IF m = 3 THEN 2 ELSE 1
Incoming(m) == m # 2
Kinds == {"admit", "open", "auto", "close", "delete", "clear", "set", "reset"}
VARIABLES log, seen, state, active, pending, payload, online, stable, used, flags
vars == <<log, seen, state, active, pending, payload, online, stable, used, flags>>
Ids == 1..Len(log)
Max(a,b) == IF a > b THEN a ELSE b
MaxSet(S) == CHOOSE x \in S : \A y \in S : x >= y
Prefix(S,o) == Cardinality({i \in S : log[i].o=o})
Zero == [c \in C |-> [o \in R |-> 0]]
EmptyState == [b |-> {}, d |-> {}, h |-> {}, v |-> {}, n |-> [c \in C |-> 0],
               s |-> Zero, k |-> Zero]
Vis(x,c) == {m \in x.v : Conv(m)=c}
Inc(S) == {m \in S : Incoming(m)}
Rem(x,c) == \E o \in R : x.s[c][o] > x.k[c][o]
Event(r,k,c,T,S) == [o |-> r, num |-> Prefix(S,r)+1, kind |-> k,
                     c |-> c, T |-> T, ctx |-> S,
                     vc |-> [o \in R |-> Prefix(S,o)]]
Base(x,u) ==
 LET b == IF u.kind="admit" THEN x.b \cup u.T ELSE x.b
     d == IF u.kind \in {"delete","clear"} THEN x.d \cup u.T
          ELSE IF Fault="Resurrect" /\ u.kind="admit" THEN x.d \ u.T ELSE x.d
     h == IF u.kind \in {"open","auto"} THEN x.h \cup u.T ELSE x.h
     v == IF u.kind="admit" THEN x.v \cup (u.T \ d)
          ELSE IF u.kind \in {"delete","clear"} THEN x.v \ u.T ELSE x.v
     add == IF u.kind="admit" THEN Cardinality(Inc((u.T \ x.b) \ (d \cup h))) ELSE 0
     sub == IF u.kind \in {"delete","clear","open","auto"}
            THEN Cardinality(Inc(u.T \cap x.v) \ x.h) ELSE 0
     s == IF u.kind="set" THEN [x.s EXCEPT ![u.c][u.o]=Max(@,u.num)] ELSE x.s
     k == IF u.kind="reset" THEN
              [x.k EXCEPT ![u.c]=[o \in R |-> Max(x.k[u.c][o],
                 IF Fault="ResetAll" THEN Max(u.vc[o],x.s[u.c][o]) ELSE u.vc[o])]]
          ELSE x.k
 IN [b |-> b, d |-> d, h |-> h, v |-> v,
     n |-> [x.n EXCEPT ![u.c]=@+add-sub], s |-> s, k |-> k]
Mark(S) == IF Track THEN flags \cup S ELSE flags
Init == /\ log = << >> /\ seen=[r \in R |-> {}]
        /\ state=[r \in R |-> EmptyState] /\ active=[r \in R |-> 0]
        /\ pending=[r \in R |-> {}] /\ payload=[r \in R |-> {}]
        /\ online=R /\ stable=FALSE /\ used=0 /\ flags={}

Commit(r,u,L,S,a,tag) ==
 LET x == Base(state[r],u)
     need == IF a=u.c THEN Inc(x.v \ state[r].v) \ x.h ELSE {}
     auto == need # {} /\ Fault # "NoAuto"
     av == [o |-> r, num |-> Cardinality({i \in S : L[i].o=r})+1,
            kind |-> "auto", c |-> u.c, T |-> need, ctx |-> S,
            vc |-> [o \in R |-> Cardinality({i \in S : L[i].o=o})]]
     fin == IF auto THEN Base(x,av) ELSE x
 IN /\ log'=IF auto THEN Append(L,av) ELSE L
    /\ seen'=[seen EXCEPT ![r]=IF auto THEN S \cup {Len(L)+1} ELSE S]
    /\ state'=[state EXCEPT ![r]=fin]
    /\ active'=[active EXCEPT ![r]=a]
    /\ flags'=Mark((IF auto THEN {tag} ELSE {}) \cup
                    (IF u.kind="open" /\ active[r] # 0 /\ active[r] # a
                     THEN {"switch"} ELSE {}))

Local(r,k,c,T) ==
 /\ used < Budget
 /\ LET u == Event(r,k,c,T,seen[r])
        L == Append(log,u)
        a == IF k="open" THEN c ELSE IF k="close" THEN 0 ELSE active[r]
    IN Commit(r,u,L,seen[r] \cup {Len(L)},a,"externalAuto")
 /\ used'=used+1
 /\ payload'=[payload EXCEPT ![r]=IF k="admit" THEN @ \cup T ELSE @]
 /\ UNCHANGED <<pending,online,stable>>
User == \E r \in R :
  \/ \E m \in M : Local(r,"admit",Conv(m),{m})
  \/ \E c \in C :
      \/ Local(r,"open",c,Inc(Vis(state[r],c)))
      \/ (active[r]=c /\ Local(r,"close",c,{}))
      \/ Local(r,"clear",c,Vis(state[r],c))
      \/ (Rem(state[r],c) /\ Local(r,"reset",c,{}))
      \/ (~Rem(state[r],c) /\ Local(r,"set",c,{}))
      \/ \E m \in Vis(state[r],c) : Local(r,"delete",c,{m})
Deliver(r,i) ==
 /\ i \in Ids /\ r # log[i].o /\ r \in online /\ log[i].o \in online
 /\ pending'=[pending EXCEPT ![r]=@ \cup {i}]
 /\ flags'=Mark((IF i \in pending[r] \/ i \in seen[r] THEN {"duplicate"} ELSE {})
                 \cup (IF ~(log[i].ctx \subseteq seen[r]) THEN {"reorder"} ELSE {}))
 /\ UNCHANGED <<log,seen,state,active,payload,online,stable,used>>
Fetch(r,m) ==
 /\ r \in online /\ m \notin payload[r]
 /\ \E i \in Ids : log[i].kind="admit" /\ m \in log[i].T /\ log[i].o \in online
 /\ payload'=[payload EXCEPT ![r]=@ \cup {m}]
 /\ UNCHANGED <<log,seen,state,active,pending,online,stable,used,flags>>
Incorporate(r,i) ==
 /\ i \in Ids /\ i \in pending[r] \ seen[r]
 /\ log[i].ctx \subseteq seen[r]
 /\ log[i].num=Prefix(seen[r],log[i].o)+1
 /\ (log[i].kind # "admit" \/ log[i].T \subseteq payload[r])
 /\ Commit(r,log[i],log,seen[r] \cup {i},active[r],"syncAuto")
 /\ UNCHANGED <<pending,payload,online,stable,used>>
Toggle(r) == /\ ~stable
             /\ online'=IF r \in online THEN online \ {r} ELSE online \cup {r}
             /\ flags'=Mark(IF r \notin online THEN {"reconnect"} ELSE {})
             /\ UNCHANGED <<log,seen,state,active,pending,payload,stable,used>>
Heal == /\ ~stable /\ stable'=TRUE /\ online'=R
        /\ UNCHANGED <<log,seen,state,active,pending,payload,used,flags>>
Replay(r,i) == /\ i \in seen[r]
               /\ flags'=Mark({"duplicate"})
               /\ UNCHANGED <<log,seen,state,active,pending,payload,online,stable,used>>
Next == \/ User \/ Heal \/ \E r \in R :
          \/ Toggle(r) \/ \E m \in M : Fetch(r,m)
          \/ \E i \in Ids : Deliver(r,i) \/ Incorporate(r,i) \/ Replay(r,i)
Limit == Budget + NR*NM
Fairness == /\ WF_vars(Heal)
            /\ \A r \in R, i \in 1..Limit :
                 /\ WF_vars(Deliver(r,i)) /\ WF_vars(Incorporate(r,i))
            /\ \A r \in R, m \in M : WF_vars(Fetch(r,m))
Spec == Init /\ [][Next]_vars /\ Fairness
SafetySpec == Init /\ [][Next]_vars

Targets(r,K) == UNION {log[i].T : i \in {j \in seen[r] : log[j].kind \in K}}
OracleRem(r,c) == \E s \in seen[r] :
 log[s].kind="set" /\ log[s].c=c /\
 ~\E d \in seen[r] : log[d].kind="reset" /\ log[d].c=c /\ s \in log[d].ctx
Oracle == \A r \in R :
 /\ state[r].b=Targets(r,{"admit"})
 /\ state[r].d=Targets(r,{"delete","clear"})
 /\ state[r].h=Targets(r,{"open","auto"})
 /\ state[r].v=state[r].b \ state[r].d
 /\ \A c \in C :
       /\ state[r].n[c]=Cardinality(Inc(Vis(state[r],c)) \ state[r].h)
       /\ Rem(state[r],c)=OracleRem(r,c)
ActiveZero == \A r \in R : active[r] # 0 => state[r].n[active[r]]=0
Complete == \A r \in R : state[r].b \subseteq payload[r]
CausalClosed == \A r \in R : \A i \in seen[r] : log[i].ctx \subseteq seen[r]
Convergence == \A r,q \in R : seen[r]=seen[q] => state[r]=state[q]
Typing == /\ Len(log) <= Limit /\ used \in 0..Budget
          /\ \A r \in R : /\ seen[r] \subseteq Ids /\ pending[r] \subseteq Ids
                          /\ payload[r] \subseteq M /\ active[r] \in C \cup {0}
Safety == Typing /\ Oracle /\ ActiveZero /\ Complete /\ CausalClosed /\ Convergence
EventuallyIncorporated == \A r \in R, i \in 1..Limit : (i \in Ids) ~> (i \in seen[r])
QuiescentConvergence == <>[](\A r,q \in R : state[r]=state[q])
NoWitness == flags # {"externalAuto","syncAuto","switch","duplicate","reorder","reconnect"}
=============================================================================
