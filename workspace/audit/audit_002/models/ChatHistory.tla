---------------------------- MODULE ChatHistory ----------------------------
EXTENDS Naturals, FiniteSets, Sequences, TLC

CONSTANTS R, M, Incoming, MaxOps, PacketBound, NewReplica, EnvBound, Fault
C == {1,2}
Conv(m) == IF m \in {1,2} THEN 1 ELSE 2
None == 0
Ids(es) == 1..Len(es)
Max0(s) == IF s = {} THEN 0 ELSE CHOOSE x \in s : \A y \in s : y <= x
Zero == [c \in C |-> [o \in R |-> 0]]
MaxMap(a,b) == [c \in C |-> [o \in R |-> Max0({a[c][o],b[c][o]})]]

VARIABLES ev, seen, kn, ak, dl, sm, cm, active, pins, cache, ready,
          online, report, wire, mail, requested, bodies, logHeld, ops, env, ok
vars == <<ev,seen,kn,ak,dl,sm,cm,active,pins,cache,ready,online,report,
          wire,mail,requested,bodies,logHeld,ops,env,ok>>

Hist(r,c) == {m \in kn[r] \ dl[r] : Conv(m)=c}
Unread(r,c) == (Hist(r,c) \cap Incoming) \ ak[r]
Flag(r,c) == \E o \in R : sm[r][c][o] > cm[r][c][o]
OwnNext(r) == 1 + Cardinality({i \in Ids(ev) : ev[i].origin=r})
Event(r,k,c,a,b,d,ctx) ==
 [origin |-> r, kind |-> k, conv |-> c, add |-> a, ack |-> b,
  del |-> d, context |-> ctx, dot |-> OwnNext(r)]
Field(es,s,f) == UNION {es[i][f] : i \in s}
OS(es,s,c,o) == Max0({es[i].dot : i \in {j \in s : es[j].kind="set"
                                      /\ es[j].conv=c /\ es[j].origin=o}})
OC(es,s,c,o) == Max0({es[j].dot : j \in {k \in s : es[k].kind="set"
  /\ es[k].conv=c /\ es[k].origin=o
  /\ \E i \in s : es[i].kind="remclear" /\ es[i].conv=c
                    /\ k \in es[i].context}})
OFlag(es,s,c) == \E j \in s : es[j].kind="set" /\ es[j].conv=c
  /\ ~\E i \in s : es[i].kind="remclear" /\ es[i].conv=c
                       /\ j \in es[i].context

Init ==
 /\ ev = <<>>
 /\ seen = [r \in R |-> {}]
 /\ kn = [r \in R |-> {}] /\ ak = kn /\ dl = kn
 /\ sm = [r \in R |-> Zero] /\ cm = sm
 /\ active = [r \in R |-> None]
 /\ pins = kn /\ cache = kn
 /\ ready = [r \in R |-> r # NewReplica]
 /\ online = [r \in R |-> TRUE]
 /\ report = [r \in R |-> [q \in R |-> TRUE]]
 /\ wire = {} /\ mail = {} /\ requested = kn /\ bodies = kn
 /\ logHeld = [r \in R |-> FALSE]
 /\ ops = 0 /\ env = 0 /\ ok = TRUE

Local(r,k,c,t) ==
 LET h == Hist(r,c)
     at == IF k="add" /\ t \subseteq Incoming /\ active[r]=c
                  /\ t \subseteq (M \ kn[r]) THEN t
           ELSE IF k="open" THEN h \cap Incoming ELSE {}
     dt == IF k="clear" THEN h ELSE IF k="delete" THEN t ELSE {}
     e == Event(r,k,c,IF k="add" THEN t ELSE {},at,dt,seen[r])
     n == Len(ev)+1
     aa == IF Fault="NoAuto" /\ k="add" THEN {} ELSE at
 IN
 /\ ops < MaxOps
 /\ (k="add" \/ ready[r])
 /\ CASE k="add" -> t \in {{m}:m \in M} /\ \A m \in t : Conv(m)=c
      [] k="open" -> TRUE
      [] k="close" -> active[r]=c
      [] k="clear" -> TRUE
      [] k="delete" -> active[r]=c /\ t \in {{m}:m \in h \cap (pins[r]\cup cache[r])}
      [] k="set" -> ~Flag(r,c)
      [] k="remclear" -> Flag(r,c)
 /\ ev' = Append(ev,e)
 /\ seen' = [seen EXCEPT ![r] = @ \cup {n}]
 /\ kn' = [kn EXCEPT ![r] = @ \cup e.add]
 /\ ak' = [ak EXCEPT ![r] = @ \cup aa]
 /\ dl' = [dl EXCEPT ![r] = @ \cup dt]
 /\ sm' = IF k="set" THEN [sm EXCEPT ![r][c][r] = e.dot] ELSE sm
 /\ cm' = IF k="remclear" THEN [cm EXCEPT ![r][c] = sm[r][c]] ELSE cm
 /\ active' = [active EXCEPT ![r] = IF k="open" THEN c
                                        ELSE IF k="close" THEN None ELSE @]
 /\ pins' = [pins EXCEPT ![r] = @ \cup e.add]
 /\ logHeld' = [logHeld EXCEPT ![r] = TRUE]
 /\ ops' = ops+1
 /\ UNCHANGED <<cache,ready,online,report,wire,mail,requested,bodies,env,ok>>

Snapshot(s,d) == [src |-> s, dst |-> d, ids |-> seen[s], known |-> kn[s],
                  ack |-> ak[s], deleted |-> dl[s], sets |-> sm[s], cancels |-> cm[s]]
Send(s,d) ==
 /\ s # d /\ ready[s] /\ online[s] /\ report[s][d]
 /\ Cardinality(wire)<PacketBound
 /\ wire' = wire \cup {Snapshot(s,d)}
 /\ UNCHANGED <<ev,seen,kn,ak,dl,sm,cm,active,pins,cache,ready,online,
                 report,mail,requested,bodies,logHeld,ops,env,ok>>
Deliver(p) ==
 /\ p \in wire /\ online[p.dst] /\ Cardinality(mail)<PacketBound
 /\ mail' = mail \cup {p}
 /\ UNCHANGED <<ev,seen,kn,ak,dl,sm,cm,active,pins,cache,ready,online,
                 report,wire,requested,bodies,logHeld,ops,env,ok>>
Drop(p) ==
 /\ p \in wire /\ wire' = wire \ {p}
 /\ UNCHANGED <<ev,seen,kn,ak,dl,sm,cm,active,pins,cache,ready,online,
                 report,mail,requested,bodies,logHeld,ops,env,ok>>

ApplySnapshot(p) ==
 LET r == p.dst
     ns == seen[r] \cup p.ids
     nk == kn[r] \cup p.known
     nd == dl[r] \cup p.deleted
     na == ak[r] \cup p.ack
     need == {m \in (nk \ nd) \ (kn[r] \ dl[r]) :
                     m \in Incoming /\ Conv(m)=active[r]} \ na
     extra == IF Fault="Retarget" THEN
          UNION {Hist(r,ev[i].conv) : i \in {j \in p.ids \ seen[r] : ev[j].kind="clear"}}
          ELSE {}
     n == Len(ev)+1
     e == Event(r,"auto",active[r],{},need,{},ns)
     ss == MaxMap(sm[r],p.sets)
     cc == MaxMap(cm[r],p.cancels)
     badcc == [c \in C |-> IF Fault="ClearWins" /\
          (\E i \in ns : ev[i].kind="remclear" /\ ev[i].conv=c)
          THEN ss[c] ELSE cc[c]]
 IN
 /\ online[r]
 /\ ev' = IF need={} THEN ev ELSE Append(ev,e)
 /\ seen' = [seen EXCEPT ![r] = ns \cup (IF need={} THEN {} ELSE {n})]
 /\ kn' = [kn EXCEPT ![r] = nk]
 /\ ak' = [ak EXCEPT ![r] = na \cup (IF Fault="NoAuto" THEN {} ELSE need)]
 /\ dl' = [dl EXCEPT ![r] = nd \cup extra]
 /\ sm' = [sm EXCEPT ![r] = ss]
 /\ cm' = [cm EXCEPT ![r] = badcc]
 /\ ready' = [ready EXCEPT ![r] = TRUE]
 /\ mail' = mail \ {p}
 /\ logHeld' = [logHeld EXCEPT ![r] = TRUE]
 /\ UNCHANGED <<active,pins,cache,online,report,wire,requested,bodies,ops,env,ok>>
Incorporate(p) == p \in mail /\ ApplySnapshot(p)
Direct(s,d) == s#d /\ ready[s] /\ online[s] /\ ApplySnapshot(Snapshot(s,d))

FetchStart(r,ids) ==
 /\ ready[r] /\ requested[r]={} /\ ids # {}
 /\ ids \subseteq ((kn[r] \ dl[r]) \ (pins[r]\cup cache[r]))
 /\ requested' = [requested EXCEPT ![r]=ids]
 /\ UNCHANGED <<ev,seen,kn,ak,dl,sm,cm,active,pins,cache,ready,online,
                 report,wire,mail,bodies,logHeld,ops,env,ok>>
FetchReply(s,r) ==
 /\ s # r /\ online[s] /\ online[r] /\ report[r][s]
 /\ requested[r] \cap ((pins[s]\cup cache[s])\dl[s]) # {}
 /\ bodies' = [bodies EXCEPT ![r]=@ \cup (requested[r]\cap((pins[s]\cup cache[s])\dl[s]))]
 /\ UNCHANGED <<ev,seen,kn,ak,dl,sm,cm,active,pins,cache,ready,online,
                 report,wire,mail,requested,logHeld,ops,env,ok>>
FetchFinish(r) ==
 LET got == bodies[r] \cap requested[r]
     returned == IF Fault="LateBody" THEN got ELSE got \ dl[r]
 IN
 /\ online[r] /\ requested[r] # {}
 /\ requested[r] \subseteq (got \cup dl[r])
 /\ cache' = [cache EXCEPT ![r]=@ \cup returned]
 /\ requested' = [requested EXCEPT ![r]={}]
 /\ bodies' = [bodies EXCEPT ![r]={}]
 /\ ok' = (ok /\ returned \subseteq (kn[r] \ dl[r]))
 /\ UNCHANGED <<ev,seen,kn,ak,dl,sm,cm,active,pins,ready,online,
                 report,wire,mail,logHeld,ops,env>>
Evict(r,m) ==
 /\ m \in cache[r] /\ cache'=[cache EXCEPT ![r]=@\{m}]
 /\ UNCHANGED <<ev,seen,kn,ak,dl,sm,cm,active,pins,ready,online,report,
                 wire,mail,requested,bodies,logHeld,ops,env,ok>>
Cleanup(r) ==
 /\ logHeld[r] \/ (pins[r]\cap dl[r] # {})
 /\ logHeld' = [logHeld EXCEPT ![r]=FALSE]
 /\ pins' = [pins EXCEPT ![r]= IF Fault="EvictPin" THEN {} ELSE @\dl[r]]
 /\ dl' = IF Fault="ForgetDeletion" THEN [dl EXCEPT ![r]={}] ELSE dl
 /\ UNCHANGED <<ev,seen,kn,ak,sm,cm,active,cache,ready,online,report,
                 wire,mail,requested,bodies,ops,env,ok>>
Availability(r) ==
 /\ env<EnvBound /\ online'=[online EXCEPT ![r]=~@] /\ env'=env+1
 /\ UNCHANGED <<ev,seen,kn,ak,dl,sm,cm,active,pins,cache,ready,report,
                 wire,mail,requested,bodies,logHeld,ops,ok>>
Service(r,q) ==
 /\ env<EnvBound /\ report'=[report EXCEPT ![r][q]=~@] /\ env'=env+1
 /\ UNCHANGED <<ev,seen,kn,ak,dl,sm,cm,active,pins,cache,ready,online,
                 wire,mail,requested,bodies,logHeld,ops,ok>>

Next ==
 \/ \E r \in R, m \in M : Local(r,"add",Conv(m),{m})
 \/ \E r \in R, c \in C, k \in {"open","close","clear","set","remclear"} : Local(r,k,c,{})
 \/ \E r \in R, m \in M : Local(r,"delete",Conv(m),{m})
 \/ \E s,d \in R : Send(s,d)
 \/ \E p \in wire : Deliver(p) \/ Drop(p)
 \/ \E p \in mail : Incorporate(p)
 \/ \E r \in R, ids \in SUBSET M : FetchStart(r,ids)
 \/ \E s,r \in R : FetchReply(s,r)
 \/ \E r \in R : FetchFinish(r) \/ Cleanup(r) \/ Availability(r)
 \/ \E r \in R, m \in M : Evict(r,m)
 \/ \E r,q \in R : Service(r,q)
Spec == Init /\ [][Next]_vars
DirectNext ==
 \/ \E r \in R, m \in M : Local(r,"add",Conv(m),{m})
 \/ \E r \in R, c \in C, k \in {"open","close","clear","set","remclear"} : Local(r,k,c,{})
 \/ \E r \in R, m \in M : Local(r,"delete",Conv(m),{m})
 \/ \E s,d \in R : Direct(s,d)
 \/ \E r \in R : Cleanup(r)
DirectSpec == Init /\ [][DirectNext]_vars
OncePerOrigin == \A r \in R : Cardinality({i \in Ids(ev):ev[i].origin=r /\ ev[i].kind#"auto"})<=1
CoreView == <<ev,seen,kn,ak,dl,sm,cm,active,pins,cache,ready,online,report,
              wire,mail,requested,bodies,ops,env,ok>>
ReplicaSymmetry == Permutations(R)

TypeOK == /\ kn \in [R -> SUBSET M] /\ ak \in [R -> SUBSET Incoming]
          /\ dl \in [R -> SUBSET M] /\ active \in [R -> C\cup{None}]
          /\ seen \in [R -> SUBSET Ids(ev)]
          /\ pins \in [R -> SUBSET M] /\ cache \in [R -> SUBSET M]
          /\ \A r \in R : dl[r] \subseteq kn[r] /\ ak[r] \subseteq kn[r]
Projection == \A r \in R :
 /\ kn[r] = Field(ev,seen[r],"add")
 /\ ak[r] = Field(ev,seen[r],"ack")
 /\ dl[r] = Field(ev,seen[r],"del")
 /\ \A c \in C, o \in R : sm[r][c][o]=OS(ev,seen[r],c,o)
                              /\ cm[r][c][o]=OC(ev,seen[r],c,o)
 /\ \A c \in C : Flag(r,c)=OFlag(ev,seen[r],c)
CausalClosed == \A r \in R : \A i \in seen[r] : ev[i].context \subseteq seen[r]
ActiveZero == \A r \in R : active[r] # None => Unread(r,active[r])={}
ContentPreserved == (Field(ev,Ids(ev),"add") \ Field(ev,Ids(ev),"del"))
                         \subseteq UNION {pins[r]:r \in R}
Convergence == \A r,q \in R : seen[r]=seen[q] =>
              <<kn[r],ak[r],dl[r],sm[r],cm[r]>> = <<kn[q],ak[q],dl[q],sm[q],cm[q]>>
NoResurrection == \A r \in R : (UNION {Hist(r,c):c \in C})
                                      \cap Field(ev,seen[r],"del") = {}
StateOK == TypeOK /\ Projection /\ CausalClosed /\ ActiveZero
           /\ ContentPreserved /\ Convergence /\ NoResurrection /\ ok
=============================================================================
